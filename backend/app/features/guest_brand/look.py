"""Guest page looks: templates, the palette made from an accent and a page colour, and the fonts.

The colour maths is the quotation designer's (`billing.render.design`): one accent, readable text
worked out from it, every text pair checked at 4.5:1. `frontend/src/features/guest-brand/look.ts`
mirrors `palette()` for the live preview; both are tested against the same examples.
"""

from __future__ import annotations

from app.features.billing.render import FONTS_DIR
from app.features.billing.render.design import FONTS, NEAR_BLACK, WHITE, contrast, mix, readable
from app.features.billing.schemas import WebFont
from app.features.guest_brand import schemas

LIGHT_PAGE = {"neutral": "#fcfcfb", "warm": "#fbf6ee"}
DARK_PAGE = {"neutral": "#141416", "warm": "#1b1512"}
DARK_BASE = "#121012"
LIGHT_INK = "#f7f3ee"
# Fonts the app itself already loads (next/font): the guest page uses those, no second download.
APP_FONTS = {"inter", "cormorant"}


def luminance(hex_colour: str) -> float:
    # contrast(c, black) = (L + 0.05) / 0.05
    return contrast(hex_colour, "#000000") * 0.05 - 0.05


def page_colour(look: schemas.GuestLook) -> str:
    accent = look.accent.lower()
    if look.tone == "custom" and look.background:
        return look.background.lower()
    if look.mode == "dark":
        return (
            mix(DARK_BASE, accent, 0.16)
            if look.tone == "tinted"
            else DARK_PAGE.get(look.tone, DARK_PAGE["neutral"])
        )
    return (
        mix(WHITE, accent, 0.06)
        if look.tone == "tinted"
        else LIGHT_PAGE.get(look.tone, LIGHT_PAGE["neutral"])
    )


def is_dark(bg: str) -> bool:
    return luminance(bg) <= 0.18


def on_colour(fill: str) -> str:
    """Text on a filled button: ivory on dark fills, near-black on light ones, then checked."""
    best = "#fffaf5" if contrast("#fffaf5", fill) >= contrast(NEAR_BLACK, fill) else NEAR_BLACK
    return readable(best, fill)


def palette(look: schemas.GuestLook) -> schemas.GuestPalette:
    accent = look.accent.lower()
    bg = page_colour(look)
    dark = is_dark(bg)
    surface = mix(bg, WHITE, 0.06 if dark else 0.7)
    tint = mix(bg, accent, 0.16 if dark else 0.09)
    line = mix(bg, WHITE, 0.16) if dark else mix(bg, accent, 0.22)
    ink = readable(mix(LIGHT_INK, accent, 0.06) if dark else mix(NEAR_BLACK, accent, 0.1), bg, surface, tint)
    soft = readable(mix(ink, bg, 0.32), bg, surface, tint)
    fill = readable(accent, bg, ratio=3.0)  # a button must stand out from the page (WCAG 1.4.11)
    return schemas.GuestPalette(
        bg=bg,
        surface=surface,
        ink=ink,
        soft=soft,
        accent=fill,
        accent_text=readable(accent, bg, surface, tint),
        on_accent=on_colour(fill),
        tint=tint,
        line=line,
        scrim=bg if dark else mix(NEAR_BLACK, accent, 0.15),
    )


def contrast_notes(look: schemas.GuestLook, p: schemas.GuestPalette) -> list[str]:
    """In plain words, what was changed so every text stays readable."""
    accent = look.accent.lower()
    notes: list[str] = []

    def way(new: str) -> str:
        return "darker" if luminance(new) < luminance(accent) else "lighter"

    if p.accent_text != accent:
        notes.append(
            f"Text in your accent colour is shown {way(p.accent_text)} ({p.accent_text}) so it reads at "
            "4.5:1 on the page."
        )
    if p.accent != accent:
        notes.append(f"Buttons use a {way(p.accent)} accent ({p.accent}) so they stand out from the page.")
    if look.tone == "custom" and look.background and is_dark(p.bg) != (look.mode == "dark"):
        notes.append(
            f"Your page colour is {'dark' if is_dark(p.bg) else 'light'}, so the text is "
            f"{'light' if is_dark(p.bg) else 'dark'}."
        )
    return notes


# --- fonts ----------------------------------------------------------------------------------------

HEADING_FONTS = [
    "cormorant",
    "playfair",
    "cinzel",
    "marcellus",
    "dm_serif",
    "great_vibes",
    "jost",
    "manrope",
    "inter",
]
BODY_FONTS = ["inter", "manrope", "jost"]
FONT_URL = "/api/v1/document-fonts/"


def family(font_id: str) -> str:
    return f"gb-{font_id}"


def _face(font_id: str, weight: int) -> WebFont | None:
    name = f"{FONTS[font_id].family}-latin-{weight}-normal.woff2"
    if not (FONTS_DIR / name).is_file():
        return None
    return WebFont(family=family(font_id), weight=weight, style="normal", url=FONT_URL + name)


def faces(font_id: str, *, heading: bool, body: bool) -> list[WebFont]:
    f = FONTS[font_id]
    weights: set[int] = set()
    if heading:
        weights.add(f.heading_weight)
    if body:
        weights.update({f.regular, f.bold})
    return [x for w in sorted(weights) if (x := _face(font_id, w))]


def page_fonts(look: schemas.GuestLook) -> list[WebFont]:
    """Only the files this look uses, in latin (the guest pages are English)."""
    out: list[WebFont] = []
    if look.heading_font not in APP_FONTS:
        out += faces(look.heading_font, heading=True, body=look.heading_font == look.body_font)
    if look.body_font not in APP_FONTS and look.body_font != look.heading_font:
        out += faces(look.body_font, heading=False, body=True)
    return out


def font_options() -> list[schemas.FontOption]:
    return [
        schemas.FontOption(
            id=fid,
            label=FONTS[fid].label,
            kind=FONTS[fid].kind,
            heading=fid in HEADING_FONTS,
            body=fid in BODY_FONTS,
            faces=[]
            if fid in APP_FONTS
            else faces(fid, heading=fid in HEADING_FONTS, body=fid in BODY_FONTS),
        )
        for fid in dict.fromkeys([*HEADING_FONTS, *BODY_FONTS])
    ]


# --- templates ------------------------------------------------------------------------------------

_TEMPLATES: list[tuple[str, str, str, dict[str, object]]] = [
    (
        "classic_ivory",
        "Classic Ivory",
        "Warm ivory, antique gold and a Garamond title over the cover photo",
        dict(
            mode="light",
            tone="warm",
            accent="#7a5a2f",
            heading_font="cormorant",
            body_font="inter",
            corners="soft",
            grid="editorial",
            buttons="filled",
            hero="cover",
            overlay=45,
        ),
    ),
    (
        "midnight_gold",
        "Midnight Gold",
        "A dark page for evening functions, gold buttons and a flowing photo wall",
        dict(
            mode="dark",
            tone="neutral",
            accent="#d4a64a",
            heading_font="playfair",
            body_font="manrope",
            corners="soft",
            grid="masonry",
            buttons="filled",
            hero="cover",
            overlay=55,
        ),
    ),
    (
        "floral_blush",
        "Floral Blush",
        "Rose-tinted paper, a script title in an arched frame and soft round buttons",
        dict(
            mode="light",
            tone="tinted",
            accent="#b0456c",
            heading_font="great_vibes",
            body_font="jost",
            corners="round",
            grid="masonry",
            buttons="pill",
            hero="framed",
            overlay=35,
        ),
    ),
    (
        "minimal_mono",
        "Minimal Mono",
        "Black on white, square photos, outline buttons; the pictures do the talking",
        dict(
            mode="light",
            tone="neutral",
            accent="#1f1f1f",
            heading_font="jost",
            body_font="inter",
            corners="square",
            grid="square",
            buttons="outline",
            hero="minimal",
            overlay=30,
        ),
    ),
    (
        "royal_heritage",
        "Royal Heritage",
        "Deep maroon with gold, carved capitals and the cover in a palace arch",
        dict(
            mode="dark",
            tone="custom",
            background="#2a0e14",
            accent="#d4a24c",
            heading_font="cinzel",
            body_font="manrope",
            corners="soft",
            grid="editorial",
            buttons="filled",
            hero="framed",
            overlay=50,
        ),
    ),
    (
        "mehendi_garden",
        "Mehendi Garden",
        "Leaf-green on a fresh tint, Marcellus titles and pill buttons for day functions",
        dict(
            mode="light",
            tone="tinted",
            accent="#3f6b2a",
            heading_font="marcellus",
            body_font="jost",
            corners="round",
            grid="editorial",
            buttons="pill",
            hero="cover",
            overlay=40,
        ),
    ),
]


def templates() -> list[schemas.GuestTemplate]:
    out = []
    for tid, name, description, values in _TEMPLATES:
        look = schemas.GuestLook.model_validate({"template": tid, **values})
        out.append(
            schemas.GuestTemplate(
                id=look.template, name=name, description=description, look=look, palette=palette(look)
            )
        )
    return out
