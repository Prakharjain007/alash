"""The studio's social accounts print readably on every PDF letterhead, not just as link words."""

from reportlab.platypus import Paragraph

from app.features.billing import pdf


def test_links_print_the_address_a_reader_can_type() -> None:
    assert pdf._readable("https://www.instagram.com/yourstudio/") == "instagram.com/yourstudio"
    assert pdf._readable("https://wa.me/919812345678") == "+91 9812345678"
    assert pdf._readable("https://example.com/" + "x" * 60).endswith("…")

    letterhead = pdf.Letterhead(
        name="Studio",
        address=None,
        phone=None,
        email=None,
        gstin=None,
        state_code=None,
        bank_details=None,
        links=[("Instagram", "https://instagram.com/yourstudio"), ("WhatsApp", "https://wa.me/919812345678")],
    )
    table = pdf._header(letterhead, "QUOTATION", [])[0]
    left = table._cellvalues[0][0]  # type: ignore[attr-defined]
    texts = [p.text for p in left if isinstance(p, Paragraph)]
    assert any("Instagram" in t and "instagram.com/yourstudio" in t for t in texts)
    assert any("WhatsApp" in t and "+91 9812345678" in t for t in texts)
