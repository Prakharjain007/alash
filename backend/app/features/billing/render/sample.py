"""A made-up quotation for template thumbnails and tests. No real studio, couple or photo."""

from __future__ import annotations

from datetime import date

from app.features.billing import pdf, schemas


def sample_quote(design: schemas.DocumentDesign | None = None) -> pdf.QuoteData:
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
