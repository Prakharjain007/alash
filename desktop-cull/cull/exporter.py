"""Approve and export: keepers copied into a "Culled" folder (JPEG, RAW or both), XMP sidecars that
Lightroom Classic, Capture One and Photo Mechanic read (stars, colour label, reject, keywords), a
highlights folder in story order, and a CSV of every decision.

Exports are copies checked by checksum; originals are never moved. Undo moves an export into the
project bin instead of deleting it.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import shutil
import tempfile
import time
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

from cull import develop, final_selection, portrait
from cull.catalog import Catalog

LABELS = {"red": "Red", "yellow": "Yellow", "green": "Green", "blue": "Blue", "purple": "Purple"}
RENDER_FORMATS = {"jpeg": ("JPEG", ".jpg"), "tiff": ("TIFF", ".tif"), "webp": ("WEBP", ".webp"),
                  "png": ("PNG", ".png")}


def _digest(path: Path) -> str:
    h = hashlib.blake2b(digest_size=20)
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _new_export_dir(folder: Path, project: Path, default: bool) -> Path:
    project = project.resolve()
    resolved = folder.resolve()
    allowed_inside = default and resolved.parent == project and resolved.name == folder.name
    if resolved == project or (resolved.is_relative_to(project) and not allowed_inside):
        raise ValueError("Choose an export folder outside the event.")
    if default and not allowed_inside:
        raise ValueError("The default export directory must be inside this event.")
    try:
        resolved.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        if not resolved.is_dir():
            raise
        return Path(tempfile.mkdtemp(prefix="Export-", dir=resolved))
    return resolved


def _chapter_folder(name: str) -> str:
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", name).strip(" .")
    if not safe or re.fullmatch(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", safe, re.I):
        return "Story"
    return safe


def _copy(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".partial")
    shutil.copy2(src, tmp)
    if _digest(tmp) != _digest(src):
        tmp.unlink(missing_ok=True)
        raise OSError(f"Copy of {src.name} didn't verify")
    tmp.replace(dest)


def photo_recipes(cat: Catalog, pid: int | None = None) -> dict[int, dict]:
    sql = "SELECT photo_id, exposure, warmth, skin, extra FROM photo_edits"
    return {row["photo_id"]: {"exposure": row["exposure"], "warmth": row["warmth"],
                              "skin": row["skin"], **json.loads(row["extra"])}
            for row in cat.q(sql + " WHERE photo_id=?" if pid is not None else sql,
                             (pid,) if pid is not None else ())}


def recipe_digest(recipe: dict | None) -> str:
    return hashlib.sha256(json.dumps(recipe, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def face_boxes(cat: Catalog, pid: int, size) -> list:
    width, height = size
    boxes = []
    for row in cat.q("SELECT box FROM faces WHERE photo_id=? AND box IS NOT NULL ORDER BY size DESC, id", (pid,)):
        x, y, w, h = json.loads(row["box"])
        left, top = max(0, x), max(0, y)
        right, bottom = min(width, x + w), min(height, y + h)
        if right > left and bottom > top:
            boxes.append([left / width, top / height, (right - left) / width, (bottom - top) / height])
    return boxes


def recipe_faces(cat: Catalog, pid: int, recipe: dict) -> list:
    needs_crop = recipe.get("crop", "original") != "original" and recipe.get("face_crop")
    if not needs_crop and recipe.get("portrait_settings") is None:
        return []
    try:
        with Image.open(cat.cache_path(pid, "preview")) as preview:
            return face_boxes(cat, pid, preview.size)
    except OSError:
        return []


def style_data(cat: Catalog) -> dict:
    return cat.get("edit_styles", {"presets": {}, "examples": {}})


def resolved_tone(cat: Catalog, image, look: str, camera, auto=True, *, styles=None) -> dict:
    styles = style_data(cat) if styles is None else styles
    if look == "learned":
        return develop.tone(image, examples=styles["examples"].values(), camera=camera, auto=auto)
    if look in styles["presets"]:
        return develop.tone(image, styles["presets"][look], auto=auto)
    return develop.tone(image, look, auto=auto)


def xmp(rating: int, label: str | None, keywords: list[str], recipe: dict | None = None,
        crop=None) -> str:
    """A minimal XMP sidecar. Rating -1 is a reject in Lightroom; 0-5 are stars."""
    subjects = "".join(f"<rdf:li>{escape(k)}</rdf:li>" for k in keywords)
    label_attr = f' xmp:Label="{LABELS[label]}"' if label in LABELS else ""
    tone = ""
    if recipe:
        tone = ' xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/" crs:ProcessVersion="11.0"'
        for key, field in (("exposure", "Exposure2012"), ("contrast", "Contrast2012"),
                           ("highlights", "Highlights2012"), ("shadows", "Shadows2012"),
                           ("saturation", "Saturation")):
            tone += f' crs:{field}="{float(recipe.get(key, 0)):.2f}"'
        if crop:
            tone += ' crs:HasCrop="True" crs:CropAngle="0"'
            for value, edge in zip(crop, ("Left", "Top", "Right", "Bottom")):
                tone += f' crs:Crop{edge}="{value:.6f}"'
    return f"""<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/"
   xmp:Rating="{rating}"{label_attr}{tone}>
   <dc:subject><rdf:Bag>{subjects}</rdf:Bag></dc:subject>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>
"""


def _keywords(cat: Catalog) -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for r in cat.q("""SELECT f.photo_id, pe.name, pe.vip FROM faces f JOIN people pe ON pe.id = f.person_id
                      WHERE pe.name IS NOT NULL"""):
        out.setdefault(r["photo_id"], []).append(r["name"])
    for r in cat.q("SELECT p.id, c.name FROM photos p JOIN chapters c ON c.id = p.chapter"):
        out.setdefault(r["id"], []).append(r["name"])
    return {k: sorted(set(v)) for k, v in out.items()}


def keepers(cat: Catalog, use_ai: bool = True) -> list[dict]:
    """Use the capped final list when configured, with legacy picks for older catalogs."""
    with cat.lock:
        if final_selection.limit(cat) is not None:
            return [dict(row) for row in final_selection.selected_rows(cat)]
    rows = [dict(r) for r in cat.q("SELECT * FROM photos WHERE error IS NULL AND analysed > 0 ORDER BY captured")]
    return [r for r in rows if r["label"] == "pick" or (use_ai and r["label"] is None and r["ai_label"] == "pick")]


def export(cat: Catalog, dest: Path | None = None, files: str = "both", use_ai: bool = True,
           sidecars: bool = True, progress=None, editor: str = "lightroom") -> dict:
    """Copies the keepers. `files`: 'both' (RAW and JPEG), 'raw' (RAW, or the JPEG when there's no
    RAW) or 'jpeg'."""
    dest = _new_export_dir(dest or cat.folder / "Culled", cat.folder, dest is None)
    chosen = keepers(cat, use_ai)
    chosen_ids = {row["id"] for row in chosen}
    words = _keywords(cat)
    recipes = photo_recipes(cat) if sidecars else {}
    written: list[str] = []
    failed: list[str] = []
    for i, r in enumerate(chosen):
        sources = []
        if files in ("both", "jpeg") or not r["raw_rel"]:
            sources.append(r["rel"])
        if files in ("both", "raw") and r["raw_rel"]:
            sources.append(r["raw_rel"])
        recipe = recipes.get(r["id"]) if editor == "lightroom" else None
        crop = None
        if recipe and recipe.get("crop", "original") != "original":
            try:
                with Image.open(cat.cache_path(r["id"], "preview")) as preview:
                    width, height = preview.size
                box = develop.crop_box((width, height), recipe["crop"], recipe_faces(cat, r["id"], recipe))
                crop = [value / size for value, size in zip(box, (width, height, width, height))]
            except OSError:
                # Preview loss must not prevent handing off originals and ratings.
                pass
        written_sides = set()
        for rel in sources:
            try:
                target = dest / rel
                _copy(cat.folder / rel, target)
                written.append(str(target))
                if sidecars:
                    side = target.with_suffix(".xmp")
                    if side not in written_sides:
                        side.write_text(xmp(max(1, r["rating"] or 0), r["color"], words.get(r["id"], []),
                                            recipe, crop), encoding="utf-8")
                        written.append(str(side))
                        written_sides.add(side)
            except OSError as exc:
                failed.append(f"{rel}: {exc}")
        if progress:
            progress(i + 1, len(chosen))
    report = dest / "cull-report.csv"
    dest.mkdir(parents=True, exist_ok=True)
    with report.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "raw", "decision", "ai", "stars", "colour", "score", "why", "burst", "chapter"])
        for r in cat.q("SELECT * FROM photos WHERE error IS NULL ORDER BY captured"):
            decision = "selected for export" if r["id"] in chosen_ids else "not selected"
            w.writerow([r["rel"], r["raw_rel"] or "", decision, r["ai_label"], r["rating"], r["color"] or "",
                        f"{r['score'] or 0:.3f}", r["reason"] or "", r["burst"], r["chapter"]])
    written.append(str(report))
    cat.record("export", {"files": written, "dest": str(dest)})
    return {"photos": len(chosen), "files": len(written), "failed": failed, "folder": str(dest)}


def export_edited(cat: Catalog, dest: Path | None = None, *, auto_tone: bool = True,
                  skin: int = 0, sidecars: bool = True, progress=None, group_functions: bool = False,
                  format: str = "jpeg", max_edge: int | None = None, quality: int = 95,
                  look: str = "Neutral", crop: str = "original", face_crop: bool = False,
                  portrait_preset: str | None = None) -> dict:
    """Render the approved selection using one snapshot of saved edits and style examples."""
    if (skin or portrait_preset) and not develop.MASK.is_file():
        raise ValueError("Skin smoothing requires the MediaPipe skin segmentation model.")
    batch_portrait = portrait.PRESETS[portrait_preset] if portrait_preset else None
    chosen = keepers(cat, use_ai=False)
    if not chosen:
        raise ValueError("Add photos to Final Selection before exporting.")
    output = _new_export_dir(dest or cat.folder / "Culled", cat.folder, dest is None)
    root = cat.folder.resolve()
    words = _keywords(cat) if sidecars else {}
    recipes = photo_recipes(cat)
    styles = style_data(cat)
    image_format, extension = RENDER_FORMATS["jpeg" if group_functions else format]
    functions = {}
    folders: dict[str, int] = {}
    if group_functions:
        scenes = dict((row["photo_id"], row["scene"]) for row in cat.q("SELECT photo_id, scene FROM deep"))
        functions = final_selection.wedding_functions(cat, [row | {"scene": scenes.get(row["id"])} for row in chosen])
    written = []
    failed = []
    manifest = []
    rendered = 0
    with develop.SkinRetoucher() as retoucher:
        for index, row in enumerate(chosen, 1):
            relative = Path(row["rel"])
            source = (root / relative).resolve()
            target = output / relative.parent / f"{relative.name}-edited{extension}"
            if group_functions:
                function = functions[row["id"]]
                section = {"jaimala": "Jaimala", "couple": "Couple portraits"}.get(function, function.title() if function else "Other photos")
                target = output / section / f"{row['id']}-{relative.stem}.jpg"

            partial = target.with_suffix(extension + ".partial")
            try:
                if not source.is_relative_to(root):
                    raise ValueError("The photo is outside the event folder.")
                photo = develop.load_original(source)
                profile = photo.info.get("icc_profile")
                if row["id"] in recipes:
                    recipe = recipes[row["id"]].copy()
                    modes = recipe.pop("edit_modes", None)
                    if modes is not None:
                        if "edit" not in modes:
                            recipe.update(resolved_tone(cat, photo, look, row.get("camera"), auto_tone, styles=styles),
                                          crop=crop, face_crop=face_crop)
                        if "retouch" not in modes:
                            recipe["skin"] = skin
                            recipe["portrait_settings"] = batch_portrait
                else:
                    recipe = {**resolved_tone(cat, photo, look, row.get("camera"), auto_tone, styles=styles),
                              "skin": skin, "crop": crop, "face_crop": face_crop, "portrait_settings": batch_portrait}
                if requires_mask(recipe) and not develop.MASK.is_file():
                    raise ValueError("The saved edit needs the segmentation model.")
                result = render_photo(cat, row["id"], photo, recipe, retoucher=retoucher)
                if max_edge and not group_functions:
                    result.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
                target.parent.mkdir(parents=True, exist_ok=True)
                develop.save_render(result, partial, image_format, quality, profile)
                partial.replace(target)
                if group_functions:
                    manifest.append({"id": row["id"], "rel": row["rel"], "path": str(target), "digest": _digest(target),
                                     "recipe_digest": recipe_digest(recipes.get(row["id"]))})
                    folders[section] = folders.get(section, 0) + 1
                written.append(str(target))
                rendered += 1
                if sidecars:
                    side = target.with_suffix(".xmp")
                    side.write_text(xmp(max(1, row["rating"] or 0), row["color"], words.get(row["id"], [])), encoding="utf-8")
                    written.append(str(side))
            except (OSError, RuntimeError, ValueError) as exc:
                failed.append(f"{relative}: {exc}")
                if partial.exists():
                    try:
                        partial.unlink()
                    except OSError:
                        pass
            if progress:
                progress(index, len(chosen))
    cat.record("export", {"files": written, "dest": str(output)})
    return {"photos": rendered, "files": len(written), "failed": failed, "folder": str(output),
            **({"manifest": manifest} if group_functions else {}),
            "function_folders": [{"name": name, "photos": count, "path": str(output / name)}
                                 for name, count in sorted(folders.items())]}


def requires_mask(recipe: dict) -> bool:
    return recipe.get("portrait_settings") is not None or any(
        recipe.get(key) for key in ("skin", "background", "background_colour", "background_asset", "cutout"))


def render_photo(cat, pid, photo, recipe, retoucher=None):
    settings = recipe.copy()
    asset = settings.pop("background_asset", None)
    replacement = None
    if asset:
        rows = cat.q("SELECT image FROM edit_backgrounds WHERE id=?", (asset,))
        if not rows:
            raise ValueError("The saved background is missing.")
        with Image.open(io.BytesIO(rows[0]["image"])) as source:
            replacement = source.convert("RGB")
    return develop.develop(photo, **settings, faces=recipe_faces(cat, pid, settings),
                           retoucher=retoucher, replacement_image=replacement)


def export_highlights(cat: Catalog, ids: list[int], per_chapter: bool = False) -> dict:
    """Copies the story in time order (001-, 002-...), optionally one folder per chapter."""
    dest = _new_export_dir(cat.folder / "Highlights", cat.folder, True)
    names = {r["id"]: r["name"] for r in cat.q("SELECT id, name FROM chapters")}
    rows = {r["id"]: dict(r) for r in cat.q(
        f"SELECT id, rel, chapter FROM photos WHERE id IN ({','.join('?' * len(ids))})", ids)} if ids else {}
    if len(rows) != len(ids):
        raise ValueError("Select distinct photos from this event.")
    written = []
    for n, pid in enumerate(ids, 1):
        r = rows[pid]
        folder = dest / (_chapter_folder(names.get(r["chapter"], "Story")) if per_chapter else "")
        target = folder / f"{n:03d}-{Path(r['rel']).name}"
        _copy(cat.folder / r["rel"], target)
        written.append(str(target))
    cat.record("export", {"files": written, "dest": str(dest)})
    return {"photos": len(written), "folder": str(dest)}


def undo_last_export(cat: Catalog) -> int:
    """Moves the last export's files into the project bin (never deletes)."""
    rows = cat.q("SELECT * FROM history WHERE action='export' ORDER BY id DESC LIMIT 1")
    if not rows:
        return 0
    payload = json.loads(rows[0]["payload"])
    bin_dir = cat.dir / "bin" / time.strftime("%Y%m%d-%H%M%S")
    moved = 0
    for name in payload["files"]:
        path = Path(name)
        if path.exists():
            try:
                target = bin_dir / path.relative_to(payload["dest"])
            except ValueError:
                target = bin_dir / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), str(target))
            moved += 1
    cat.x("DELETE FROM history WHERE id=?", (rows[0]["id"],))
    return moved
