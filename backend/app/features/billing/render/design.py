"""Document designs: palettes made from one brand colour, readable text, fonts and the template presets.

A template is data (schemas.DocumentDesign). The renderer turns a design into CSS custom properties;
nothing here draws anything. All names, layouts and colours are Studio Slate's own.
"""

from __future__ import annotations

import colorsys
from dataclasses import dataclass

from app.features.billing import schemas

Rgb = tuple[float, float, float]

WHITE = "#ffffff"
NEAR_BLACK = "#1d1a18"
MIN_CONTRAST = 4.5


# --- colour maths ---------------------------------------------------------------------------------


def _rgb(hex_colour: str) -> Rgb:
    h = hex_colour.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255)


def _hex(rgb: Rgb) -> str:
    return "#" + "".join(f"{round(max(0.0, min(1.0, c)) * 255):02x}" for c in rgb)


def mix(a: str, b: str, t: float) -> str:
    """a moved t of the way to b (0 = a, 1 = b)."""
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(x + (y - x) * t for x, y in zip(ra, rb, strict=True)))  # type: ignore[arg-type]


def _luminance(hex_colour: str) -> float:
    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in _rgb(hex_colour))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _with_lightness(hex_colour: str, lightness: float) -> str:
    h, _, s = colorsys.rgb_to_hls(*_rgb(hex_colour))
    return _hex(colorsys.hls_to_rgb(h, max(0.0, min(1.0, lightness)), s))


def readable(fg: str, *backgrounds: str, ratio: float = MIN_CONTRAST) -> str:
    """fg, made darker or lighter (keeping its hue) until it reads on every background at `ratio`."""
    if all(contrast(fg, bg) >= ratio for bg in backgrounds):
        return fg
    darker = all(_luminance(bg) > 0.18 for bg in backgrounds)
    h, light, s = colorsys.rgb_to_hls(*_rgb(fg))
    step = -0.02 if darker else 0.02
    while 0.0 <= light <= 1.0:
        light += step
        candidate = _hex(colorsys.hls_to_rgb(h, max(0.0, min(1.0, light)), s))
        if all(contrast(candidate, bg) >= ratio for bg in backgrounds):
            return candidate
    return NEAR_BLACK if darker else WHITE


def _on(fill: str) -> str:
    """The text colour for a filled area: ivory on dark fills, near-black on light ones."""
    return "#fffaf5" if contrast("#fffaf5", fill) >= contrast(NEAR_BLACK, fill) else NEAR_BLACK


def _deep(brand: str) -> str:
    _, light, _ = colorsys.rgb_to_hls(*_rgb(brand))
    return _with_lightness(brand, min(light, 0.2))


# --- palettes -------------------------------------------------------------------------------------

SCHEME_LABELS: dict[str, str] = {
    "light": "Light",
    "tinted": "Tinted",
    "deep": "Deep header",
    "ivory": "Ivory",
    "contrast": "High contrast",
}


def palette(brand: str, scheme: str) -> dict[str, str]:
    """Every colour token for a scheme, made from one brand colour, with readable text."""
    paper = {"tinted": mix(WHITE, brand, 0.035), "ivory": "#fbf7f0"}.get(scheme, WHITE)
    ink = mix(NEAR_BLACK, brand, 0.12) if scheme != "contrast" else "#111111"
    tint = mix(paper, brand, {"tinted": 0.1, "contrast": 0.06}.get(scheme, 0.07))
    if scheme == "deep":
        head = _deep(brand)
    elif scheme == "tinted":
        head = mix(WHITE, brand, 0.13)
    elif scheme == "contrast":
        head = "#111111"
    else:
        head = paper
    accent = readable(brand, paper, tint, ratio=7.0 if scheme == "contrast" else MIN_CONTRAST)
    tokens = {
        "paper": paper,
        "ink": ink,
        "ink_soft": mix(ink, paper, 0.3),
        "accent": accent,
        "accent_ink": _on(accent),
        "head": head,
        "head_ink": _on(head) if head != paper else ink,
        "tint": tint,
        "line": mix(paper, brand, 0.5 if scheme == "contrast" else 0.24),
    }
    return checked(tokens)


def checked(tokens: dict[str, str]) -> dict[str, str]:
    """Nudges every text colour until it reads on the surfaces it sits on (4.5:1)."""
    out = dict(tokens)
    out["ink"] = readable(out["ink"], out["paper"], out["tint"])
    out["ink_soft"] = readable(out["ink_soft"], out["paper"], out["tint"])
    out["accent"] = readable(out["accent"], out["paper"])
    out["accent_ink"] = readable(out["accent_ink"], out["accent"])
    out["head_ink"] = readable(out["head_ink"], out["head"])
    return out


def resolve_colours(design: schemas.DocumentDesign, fallback_brand: str) -> dict[str, str]:
    """The design's final colours: the generated palette, the studio's own colours on top, checked."""
    tokens = palette(design.brand or fallback_brand, design.scheme)
    tokens.update({k: v.lower() for k, v in design.colours.items()})
    return checked(tokens)


def palettes(brand: str) -> list[schemas.DocumentPalette]:
    return [
        schemas.DocumentPalette(scheme=s, label=label, colours=palette(brand, s))
        for s, label in SCHEME_LABELS.items()
    ]


# --- fonts ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FontFace:
    family: str  # the file prefix, e.g. "cormorant-garamond"
    label: str
    heading_weight: int
    regular: int  # body text weight
    bold: int  # strong text weight
    italic: int | None  # the italic weight we ship, if any
    kind: str  # serif | sans | script


FONTS: dict[str, FontFace] = {
    "inter": FontFace("inter", "Inter", 600, 400, 600, None, "sans"),
    "manrope": FontFace("manrope", "Manrope", 700, 400, 700, None, "sans"),
    "jost": FontFace("jost", "Jost", 500, 400, 600, None, "sans"),
    "cormorant": FontFace("cormorant-garamond", "Cormorant Garamond", 600, 500, 700, 500, "serif"),
    "playfair": FontFace("playfair-display", "Playfair Display", 500, 500, 700, 500, "serif"),
    "marcellus": FontFace("marcellus", "Marcellus", 400, 400, 400, None, "serif"),
    "cinzel": FontFace("cinzel", "Cinzel", 500, 500, 700, None, "serif"),
    "dm_serif": FontFace("dm-serif-display", "DM Serif Display", 400, 400, 400, 400, "serif"),
    "great_vibes": FontFace("great-vibes", "Great Vibes", 400, 400, 400, None, "script"),
    "alex_brush": FontFace("alex-brush", "Alex Brush", 400, 400, 400, None, "script"),
}


# --- presets --------------------------------------------------------------------------------------


def _t(
    id: str,
    name: str,
    group: str,
    description: str,
    **design: object,
) -> schemas.DocumentTemplate:
    return schemas.DocumentTemplate(
        id=id,
        name=name,
        group=group,
        description=description,
        design=schemas.DocumentDesign(preset=id, **design),
    )


TEMPLATES: list[schemas.DocumentTemplate] = [
    # Wedding: the couple first, serif or script names, ornaments.
    _t(
        "sindoor",
        "Sindoor",
        "wedding",
        "A vermilion crest with the couple's names in script",
        layout="crest",
        scheme="light",
        brand="#8c1c2b",
        heading_font="cormorant",
        body_font="inter",
        script_font="great_vibes",
        ornament="monogram",
        rules="double",
        total="outline",
        spacing="airy",
        corners="square",
    ),
    _t(
        "kesar",
        "Kesar",
        "wedding",
        "A cover page in saffron on ivory, then the quote",
        layout="cover",
        scheme="ivory",
        brand="#a8561a",
        heading_font="playfair",
        body_font="jost",
        ornament="divider",
        total="solid",
        table="open",
        spacing="airy",
    ),
    _t(
        "mehndi",
        "Mehndi",
        "wedding",
        "Henna green tints, a monogram and soft cards",
        layout="crest",
        scheme="tinted",
        brand="#4f6b3a",
        heading_font="marcellus",
        body_font="manrope",
        script_font="alex_brush",
        ornament="monogram",
        table="striped",
        total="solid",
        corners="round",
    ),
    _t(
        "haveli",
        "Haveli",
        "wedding",
        "A deep wine cover with carved capitals",
        layout="cover",
        scheme="deep",
        brand="#5a1a2e",
        heading_font="cinzel",
        body_font="inter",
        heading_case="capitals",
        ornament="divider",
        rules="double",
        total="outline",
    ),
    _t(
        "chandni",
        "Chandni",
        "wedding",
        "A moonlit letter to the family, signed by the studio",
        layout="letter",
        scheme="ivory",
        brand="#565c7a",
        heading_font="cormorant",
        body_font="inter",
        script_font="great_vibes",
        ornament="divider",
        total="bar",
        spacing="airy",
    ),
    _t(
        "banarasi",
        "Banarasi",
        "wedding",
        "A rich crest with boxed details",
        layout="crest",
        scheme="deep",
        brand="#6d1f3c",
        heading_font="cinzel",
        body_font="jost",
        heading_case="capitals",
        ornament="monogram",
        table="boxed",
        total="solid",
    ),
    _t(
        "jharokha",
        "Jharokha",
        "wedding",
        "A warm side column framing the dates and total",
        layout="margin",
        scheme="ivory",
        brand="#7a4a2a",
        heading_font="playfair",
        body_font="inter",
        ornament="divider",
        corners="round",
        total="solid",
    ),
    # Modern: bands, columns and figures.
    _t(
        "monsoon",
        "Monsoon",
        "modern",
        "A deep teal band and striped tables",
        layout="band",
        scheme="deep",
        brand="#1f4e5f",
        heading_font="manrope",
        body_font="manrope",
        table="striped",
        total="solid",
    ),
    _t(
        "indigo_print",
        "Indigo Print",
        "modern",
        "A clean indigo band with round corners",
        layout="band",
        scheme="light",
        brand="#2b3f8c",
        heading_font="jost",
        body_font="inter",
        total="solid",
        corners="round",
    ),
    _t(
        "neem",
        "Neem",
        "modern",
        "A leafy side column with the key details",
        layout="margin",
        scheme="tinted",
        brand="#2f5d46",
        heading_font="manrope",
        body_font="inter",
        table="striped",
        total="solid",
    ),
    _t(
        "rangoli",
        "Rangoli",
        "modern",
        "A bright band in marigold orange",
        layout="band",
        scheme="tinted",
        brand="#c2410c",
        heading_font="dm_serif",
        body_font="inter",
        total="solid",
        corners="round",
    ),
    _t(
        "kohl",
        "Kohl",
        "modern",
        "Black and white with the figures up front",
        layout="summary",
        scheme="contrast",
        brand="#222222",
        heading_font="inter",
        body_font="inter",
        heading_case="capitals",
        total="solid",
        corners="square",
    ),
    _t(
        "peacock",
        "Peacock",
        "modern",
        "A deep blue-green side column",
        layout="margin",
        scheme="deep",
        brand="#0f5c63",
        heading_font="dm_serif",
        body_font="manrope",
        total="solid",
    ),
    _t(
        "gulmohar",
        "Gulmohar",
        "modern",
        "Flame-red figures first, then the detail",
        layout="summary",
        scheme="light",
        brand="#b3261e",
        heading_font="jost",
        body_font="inter",
        total="solid",
    ),
    # Minimal: white space and one quiet colour.
    _t(
        "khadi",
        "Khadi",
        "minimal",
        "Ivory paper, thin rules and lots of air",
        layout="desk",
        scheme="ivory",
        brand="#3f3a34",
        heading_font="cormorant",
        body_font="inter",
        table="open",
        total="bar",
        spacing="airy",
    ),
    _t(
        "sandal",
        "Sandal",
        "minimal",
        "A soft sandalwood accent and an outlined total",
        layout="desk",
        scheme="light",
        brand="#8a6a3d",
        heading_font="playfair",
        body_font="inter",
        total="outline",
    ),
    _t(
        "ink_wash",
        "Ink Wash",
        "minimal",
        "Only black ink, no rules",
        layout="desk",
        scheme="light",
        brand="#2b2b2b",
        heading_font="inter",
        body_font="inter",
        rules="none",
        table="open",
        total="bar",
        spacing="airy",
    ),
    _t(
        "pashmina",
        "Pashmina",
        "minimal",
        "A gentle letter in dusty rose",
        layout="letter",
        scheme="tinted",
        brand="#8b5f72",
        heading_font="cormorant",
        body_font="jost",
        total="bar",
    ),
    # Formal: accounting-style, boxed and compact.
    _t(
        "muneem",
        "Muneem",
        "formal",
        "Dense, boxed and easy to check line by line",
        layout="compact",
        scheme="light",
        brand="#1f3a5f",
        heading_font="inter",
        body_font="inter",
        table="boxed",
        total="solid",
        corners="square",
        spacing="compact",
    ),
    _t(
        "bahi",
        "Bahi",
        "formal",
        "A red-bound account book look",
        layout="compact",
        scheme="ivory",
        brand="#7a1f1f",
        heading_font="dm_serif",
        body_font="inter",
        table="boxed",
        total="outline",
        corners="square",
        spacing="compact",
    ),
    _t(
        "darbar",
        "Darbar",
        "formal",
        "A plum header with double rules",
        layout="desk",
        scheme="deep",
        brand="#3b1f4a",
        heading_font="cinzel",
        body_font="inter",
        rules="double",
        total="outline",
    ),
    _t(
        "mohar",
        "Mohar",
        "formal",
        "A formal letter sealed with the studio's monogram",
        layout="letter",
        scheme="light",
        brand="#7a2e1f",
        heading_font="cormorant",
        body_font="inter",
        ornament="monogram",
        total="outline",
    ),
    _t(
        "jaali",
        "Jaali",
        "formal",
        "Slate blue with boxed tables",
        layout="desk",
        scheme="tinted",
        brand="#4a5b6c",
        heading_font="marcellus",
        body_font="inter",
        table="boxed",
        total="solid",
    ),
    _t(
        "patra",
        "Patra",
        "formal",
        "A forest-green letterhead",
        layout="letter",
        scheme="light",
        brand="#2f4f3a",
        heading_font="playfair",
        body_font="manrope",
        total="bar",
    ),
    # Showpieces (2026-12-08): an editorial folio, full-page photo covers and a wedding-card serif.
    _t(
        "patrika",
        "Patrika",
        "modern",
        "A magazine folio: a masthead, the couple as the headline and numbered sections",
        layout="editorial",
        scheme="light",
        brand="#7b2d26",
        heading_font="cormorant",
        body_font="inter",
        table="open",
        total="bar",
        spacing="airy",
        corners="square",
    ),
    _t(
        "akshar",
        "Akshar",
        "minimal",
        "Big serif type, hairlines and white space on ivory",
        layout="editorial",
        scheme="ivory",
        brand="#1f2a44",
        heading_font="dm_serif",
        body_font="jost",
        table="lines",
        total="outline",
        spacing="airy",
        corners="square",
    ),
    _t(
        "shilp",
        "Shilp",
        "minimal",
        "Black type on a strict grid, the total in a solid block",
        layout="editorial",
        scheme="contrast",
        brand="#111111",
        heading_font="manrope",
        body_font="inter",
        table="lines",
        total="solid",
        corners="square",
    ),
    _t(
        "chitra",
        "Chitra",
        "wedding",
        "Your photo across the whole first page, the couple's names in script over it",
        layout="poster",
        scheme="deep",
        brand="#4a1d2f",
        heading_font="cormorant",
        body_font="inter",
        script_font="great_vibes",
        ornament="divider",
        total="solid",
        spacing="airy",
    ),
    _t(
        "roshni",
        "Roshni",
        "wedding",
        "A bold full-page cover in your colour, then a light, airy quote",
        layout="poster",
        scheme="light",
        brand="#8a5a1c",
        heading_font="playfair",
        body_font="inter",
        ornament="divider",
        table="open",
        total="bar",
        spacing="airy",
    ),
    _t(
        "zari",
        "Zari",
        "wedding",
        "Gold double rules and a monogram, like a wedding card",
        layout="crest",
        scheme="ivory",
        brand="#8a6d2b",
        heading_font="cormorant",
        body_font="jost",
        script_font="alex_brush",
        ornament="monogram",
        rules="double",
        table="open",
        total="outline",
        spacing="airy",
        corners="square",
    ),
]
TEMPLATES_BY_ID = {t.id: t for t in TEMPLATES}


def legacy_design(layout: schemas.QuoteLayout, accent_hex: str) -> schemas.DocumentDesign:
    """The closest design for a quotation saved before templates (accent, sans/serif, classic/compact)."""
    serif = layout.font == "serif"
    return schemas.DocumentDesign(
        layout="desk",
        brand=accent_hex,
        scheme="light",
        heading_font="playfair" if serif else "inter",
        body_font="inter",
        table="lines",
        total="bar",
        corners="square",
        spacing="compact" if layout.style == "compact" else "regular",
        rules="thin",
    )
