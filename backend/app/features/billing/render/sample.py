"""A made-up quotation for template thumbnails and tests. No real studio, couple or photo."""

from __future__ import annotations

from datetime import date

from app.features.billing import pdf, schemas


def sample_cover() -> bytes:
    """A made-up cover photo: a warm evening gradient with soft out-of-focus lights. Drawn here, so
    thumbnails and tests never need a real photo."""
    from io import BytesIO
    from random import Random

    from PIL import Image, ImageDraw, ImageFilter

    w, h = 840, 1188
    img = Image.new("RGB", (w, h))
    top, bottom = (58, 36, 52), (196, 120, 70)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / (h - 1)
        draw.line(
            [(0, y), (w, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom, strict=True))
        )
    lights = Image.new("RGB", (w, h))
    glow = ImageDraw.Draw(lights)
    rng = Random(7)  # noqa: S311 - a fixed seed for a drawn picture, not security
    for _ in range(46):
        x, y, r = rng.randrange(w), rng.randrange(h // 5, h), rng.randrange(18, 70)
        warm = rng.choice([(255, 214, 150), (255, 186, 120), (250, 230, 200)])
        glow.ellipse(
            [x - r, y - r, x + r, y + r], fill=tuple(round(c * rng.uniform(0.35, 0.8)) for c in warm)
        )
    img = Image.blend(img, Image.composite(lights, img, lights.convert("L")), 0.55)
    img = img.filter(ImageFilter.GaussianBlur(6))
    out = BytesIO()
    img.save(out, "JPEG", quality=82)
    return out.getvalue()


def sample_quote(design: schemas.DocumentDesign | None = None, *, cover: bool = False) -> pdf.QuoteData:
    d = _sample(design)
    if cover:
        d.layout.cover_image = sample_cover()
    return d


def _sample(design: schemas.DocumentDesign | None) -> pdf.QuoteData:
    return pdf.QuoteData(
        letterhead=pdf.Letterhead(
            name="Lumen & Co. Studio",
            address="14 Lake Road, Udaipur, Rajasthan 313001",
            phone="+91 98765 43210",
            email="hello@lumen.example",
            gstin="08ABCDE1234F1Z5",
            state_code="08",
            bank_details="Lumen & Co. Studio · Account 001234567890 · IFSC HDFC0000123",
            links=[("Instagram", "https://instagram.com/lumen.example")],
        ),
        title="Wedding photography and films",
        number="Q-2027-014",
        client_name="Ananya Mehta",
        client_phone="+91 91234 56780",
        bride_name="Ananya",
        groom_name="Rohan",
        version=1,
        issued_on=date(2026, 12, 6),
        valid_until=date(2027, 1, 5),
        intro=(
            "Thank you for thinking of us for your wedding. Here is everything we would cover, "
            "function by function, with what you receive afterwards."
        ),
        programs=[
            pdf.QuoteProgramData(
                "Haldi",
                "12 Feb 2027, from 10:00",
                "Family home, Udaipur",
                ["1 - Candid photographer", "1 - Traditional photographer"],
                None,
            ),
            pdf.QuoteProgramData(
                "Mehendi & Sangeet",
                "12 Feb 2027, from 18:00",
                "Lake Palace lawns",
                ["2 - Candid photographers", "1 - Cinematographer", "1 - Drone"],
                "Includes a same-day teaser",
            ),
            pdf.QuoteProgramData(
                "Wedding",
                "13 Feb 2027, from 17:00",
                "Lake Palace",
                ["2 - Candid photographers", "1 - Traditional photographer", "2 - Cinematographers"],
                None,
            ),
            pdf.QuoteProgramData(
                "Reception",
                "14 Feb 2027, from 19:30",
                "City Palace courtyard",
                ["1 - Candid photographer", "1 - Cinematographer"],
                None,
            ),
        ],
        deliverables=[
            "1 - Edited photo gallery (about 1,200 photos)",
            "1 - Wedding film (8-10 minutes)",
            "1 - Highlight reel (1 minute)",
            "2 - Premium albums, 40 sheets",
        ],
        complimentary=["1 - Pre-wedding shoot (half day)", "2 - Mini albums for the parents"],
        package_paise=42_500_000,
        discount_paise=2_500_000,
        discount_percent=5.88,
        chosen_add_ons=[("Extra album", None, 1_800_000, 1)],
        optional_add_ons=[("Live photo screen", "per function", 1_500_000, 1)],
        gst_rate=18,
        tax_mode="exclusive",
        gst_paise=7_524_000,
        total_paise=49_324_000,
        notes=["Travel and stay for the team outside Udaipur are billed at cost."],
        payment_terms=["30% to book the dates", "50% on the wedding day", "20% on delivery"],
        terms=["Dates are held only after the booking amount is received.", "Raw files are not shared."],
        layout=pdf.QuoteLayoutData(accent="#713f49", design=design),
        event_dates=[date(2027, 2, 12), date(2027, 2, 13), date(2027, 2, 14)],
    )


def sample_invoice(design: schemas.DocumentDesign | None = None, *, lines: int = 3) -> pdf.InvoiceData:
    """A made-up tax invoice (intra-state, so CGST + SGST), part paid, with `lines` items so long
    invoices and their page breaks can be checked too."""
    from app.features.billing import gst
    from app.features.billing.models import TaxMode

    base = [
        ("Wedding photography and films (4 functions)", 1, 40_000_000, 18.0),
        ("Premium album, 40 sheets", 2, 1_800_000, 12.0),
        ("Same-day edit", 1, 2_500_000, 18.0),
    ]
    specs = [base[i % len(base)] for i in range(lines)]
    specs = [(f"{d} ({i + 1})" if i >= len(base) else d, q, p, r) for i, (d, q, p, r) in enumerate(specs)]
    amounts = [gst.line_amounts(q, p, r, TaxMode.EXCLUSIVE) for _, q, p, r in specs]
    t = gst.totals(amounts, intra_state=True)
    paid = [pdf.InvoicePaymentData(date(2026, 11, 2), "upi", 10_000_000, "RCPT-0007", "UTR 4512")]
    return pdf.InvoiceData(
        letterhead=pdf.Letterhead(
            name="Lumen & Co. Studio",
            address="14 Lake Road, Udaipur, Rajasthan 313001",
            phone="+91 98765 43210",
            email="hello@lumen.example",
            gstin="08ABCDE1234F1Z5",
            state_code="08",
            bank_details="Lumen & Co. Studio · Account 001234567890 · IFSC HDFC0000123",
            upi_id="lumen@okhdfc",
        ),
        number="INV-0042",
        issue_date=date(2026, 12, 6),
        due_date=date(2026, 12, 20),
        client_name="Ananya Mehta",
        client_address="44 MG Road, Jaipur",
        client_phone="+91 91234 56780",
        place_of_supply="08",
        tax_mode="exclusive",
        lines=[
            pdf.InvoiceLineData(d, "998386", q, p, r, a.taxable_paise, a.tax_paise)
            for (d, q, p, r), a in zip(specs, amounts, strict=True)
        ],
        subtotal_paise=t.subtotal_paise,
        cgst_paise=t.cgst_paise,
        sgst_paise=t.sgst_paise,
        igst_paise=t.igst_paise,
        total_paise=t.total_paise,
        paid_paise=sum(p.amount_paise for p in paid),
        notes="Thank you for choosing us.",
        cancelled=False,
        version=1,
        layout=pdf.InvoiceLayoutData(accent="#713f49", design=design),
        booking_title="Ananya and Rohan wedding",
        event_dates=[date(2027, 2, 12), date(2027, 2, 14)],
        payments=paid,
        today=date(2026, 12, 6),
    )
