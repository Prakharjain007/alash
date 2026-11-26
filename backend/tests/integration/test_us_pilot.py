"""US pilot: a studio's country sets its currency, time zone, tax style and phone sign-in."""

from app.core.region import format_money
from app.features.billing import gst
from app.features.billing.models import TaxMode
from tests.conftest import Api, ClientFactory
from tests.helpers import (
    PASSWORD,
    booking_payload,
    create_client_record,
    last_message,
    manual_invoicing,
    register,
    token_from,
)


async def _us_owner(make_client: ClientFactory) -> Api:
    owner = await make_client()
    await register(owner, "us-owner@example.com", "Priya Owner")
    res = await owner.post("/api/v1/studios", json={"name": "Garden State Studio", "country": "US"})
    assert res.status_code == 201, res.text
    return owner


def test_decimal_rates_and_us_money() -> None:
    # 8.25% sales tax on $1,999.99: tax $165.00 (164.999… rounds half up).
    excl = gst.line_amounts(1, 1_999_99, 8.25, TaxMode.EXCLUSIVE)
    assert (excl.taxable_paise, excl.tax_paise) == (1_999_99, 165_00)
    incl = gst.line_amounts(1, 108_25, 8.25, TaxMode.INCLUSIVE)
    assert (incl.taxable_paise, incl.tax_paise) == (100_00, 8_25)
    # Whole-number GST rates give the same results as before.
    assert gst.line_amounts(2, 50_000_00, 18, TaxMode.EXCLUSIVE).tax_paise == 18_000_00
    assert format_money(250_000_00, "US") == "$250,000.00"
    assert format_money(250_000_00, "IN") == "Rs. 2,50,000.00"


async def test_us_studio_defaults(make_client: ClientFactory) -> None:
    owner = await _us_owner(make_client)
    studio = (await owner.get("/api/v1/studios/current")).json()
    assert (studio["country"], studio["currency"], studio["timezone"]) == ("US", "USD", "America/New_York")
    me = (await owner.get("/api/v1/auth/me")).json()["active_studio"]
    assert (me["country"], me["currency"], me["timezone"]) == ("US", "USD", "America/New_York")

    res = await owner.patch("/api/v1/studios/current", json={"timezone": "America/Chicago"})
    assert res.status_code == 200 and res.json()["timezone"] == "America/Chicago"
    bad = await owner.patch("/api/v1/studios/current", json={"timezone": "Mars/Olympus"})
    assert bad.status_code == 422


async def test_country_locks_once_money_exists(make_client: ClientFactory) -> None:
    owner = await _us_owner(make_client)
    res = await owner.patch("/api/v1/studios/current", json={"country": "IN"})
    assert res.status_code == 200, res.text
    assert (res.json()["currency"], res.json()["timezone"]) == ("INR", "Asia/Kolkata")
    client_id = await create_client_record(owner)
    assert (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).status_code == 201
    locked = await owner.patch("/api/v1/studios/current", json={"country": "US"})
    assert locked.status_code == 409 and locked.json()["error"]["code"] == "country_locked"


async def test_us_invoice_plain_tax(make_client: ClientFactory) -> None:
    owner = await _us_owner(make_client)
    await manual_invoicing(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "is_default": True,
        "default_tax_mode": "exclusive",
        "default_gst_rate": 6.63,
    }
    saved = await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)
    assert saved.status_code == 200, saved.text  # no state or GSTIN needed outside India
    assert saved.json()["default_gst_rate"] == 6.63

    client_id = await create_client_record(owner)
    inv = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-11-20",
            "lines": [{"description": "Wedding photography", "unit_price_paise": 500_000, "gst_rate": 6.63}],
        },
    )
    assert inv.status_code == 201, inv.text
    invoice = inv.json()
    # One plain tax, never split into CGST/SGST.
    assert (invoice["cgst_paise"], invoice["sgst_paise"], invoice["igst_paise"]) == (0, 0, 33_150)
    assert invoice["total_paise"] == 533_150
    pdf = await owner.get(f"/api/v1/billing/invoices/{invoice['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


async def test_india_keeps_gst_slabs(make_client: ClientFactory) -> None:
    owner = await make_client()
    await register(owner, "in-owner@example.com", "Rohit Owner")
    assert (await owner.post("/api/v1/studios", json={"name": "Lens Studio"})).status_code == 201
    await manual_invoicing(owner)
    client_id = await create_client_record(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "state_code": "23",
        "gstin": "23AAAAA0000A1Z5",
        "is_default": True,
    }
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)).status_code == 200
    res = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-11-20",
            "lines": [{"description": "Photos", "unit_price_paise": 100_000, "gst_rate": 8.25}],
        },
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "invalid_tax_rate"


async def test_phone_sign_in_is_india_only(make_client: ClientFactory) -> None:
    api = await make_client()
    res = await api.post("/api/v1/auth/otp/request", json={"phone": "+14155550123"})
    assert res.status_code == 422, res.text
    assert res.json()["error"]["code"] == "phone_country_unsupported"


async def test_sign_up_keeps_the_country(make_client: ClientFactory) -> None:
    api = await make_client()
    body = {
        "email": "nj-owner@example.com",
        "password": PASSWORD,
        "full_name": "Anita Owner",
        "studio_name": "Edison Frames",
        "country": "US",
    }
    assert (await api.post("/api/v1/auth/register", json=body)).status_code == 202
    token = token_from(last_message("nj-owner@example.com"))
    confirmed = await api.post("/api/v1/auth/register/confirm", json={"token": token})
    assert confirmed.status_code == 200, confirmed.text
    assert (confirmed.json()["studio_name"], confirmed.json()["country"]) == ("Edison Frames", "US")
