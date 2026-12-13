from app.features.billing import gst
from app.features.billing.models import TaxMode
from tests.conftest import Api, ClientFactory
from tests.helpers import (
    add_member,
    booking_payload,
    create_client_record,
    manual_invoicing,
    owner_with_studio,
)


def test_gst_math() -> None:
    excl = gst.line_amounts(2, 50_000_00, 18, TaxMode.EXCLUSIVE)
    assert (excl.taxable_paise, excl.tax_paise) == (100_000_00, 18_000_00)
    incl = gst.line_amounts(1, 118_00, 18, TaxMode.INCLUSIVE)
    assert (incl.taxable_paise, incl.tax_paise) == (100_00, 18_00)
    t = gst.totals([gst.line_amounts(1, 333, 5, TaxMode.EXCLUSIVE)], intra_state=True)
    assert t.cgst_paise + t.sgst_paise == 17 and t.total_paise == 350
    assert gst.valid_gstin("23AAAAA0000A1Z5", "23") and not gst.valid_gstin("23AAAAA0000A1Z5", "27")


async def _setup(owner: Api) -> tuple[str, str]:
    await manual_invoicing(owner)
    profiles = (await owner.get("/api/v1/billing/profiles")).json()
    profile = profiles[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "state_code": "23",
        "gstin": "23AAAAA0000A1Z5",
        "is_default": True,
    }
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)).status_code == 200
    client_id = await create_client_record(owner)
    return profile["id"], client_id


async def test_invoice_payment_receipt_ledger(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    _, client_id = await _setup(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    assert booking["paid_paise"] == 5000000  # the advance became a payment
    inv = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "order_id": booking["id"],
            "issue_date": "2026-11-10",
            "lines": [{"description": "Wedding photography", "unit_price_paise": 20000000, "gst_rate": 18}],
        },
    )
    assert inv.status_code == 201, inv.text
    invoice = inv.json()
    assert invoice["number"] == "INV-0001" and invoice["total_paise"] == 23600000
    assert invoice["cgst_paise"] == invoice["sgst_paise"] == 1800000 and invoice["payment_state"] == "unpaid"
    inter = (
        await owner.post(
            "/api/v1/billing/invoices",
            json={
                "client_id": client_id,
                "issue_date": "2026-11-10",
                "place_of_supply": "27",
                "lines": [{"description": "Album", "unit_price_paise": 1000000}],
            },
        )
    ).json()
    assert inter["number"] == "INV-0002" and inter["igst_paise"] == 180000
    pay = await owner.post(
        "/api/v1/billing/payments",
        json={
            "invoice_id": invoice["id"],
            "amount_paise": 10000000,
            "method": "upi",
            "paid_on": "2026-11-11",
        },
    )
    assert pay.status_code == 201 and pay.json()["receipt_number"] == "RCPT-0002"
    assert (await owner.get(f"/api/v1/billing/invoices/{invoice['id']}")).json()["payment_state"] == "partial"
    revised = await owner.put(
        f"/api/v1/billing/invoices/{invoice['id']}",
        json={
            "client_id": client_id,
            "order_id": booking["id"],
            "issue_date": "2026-11-10",
            "tax_mode": "inclusive",
            "lines": [{"description": "Wedding photography", "unit_price_paise": 23600000, "gst_rate": 18}],
        },
    )
    assert revised.json()["version"] == 2 and revised.json()["total_paise"] == 23600000
    assert len((await owner.get(f"/api/v1/billing/invoices/{invoice['id']}/revisions")).json()) == 1
    ledger = (await owner.get(f"/api/v1/billing/clients/{client_id}/ledger")).json()
    assert ledger["invoiced_paise"] == 23600000 + 1180000
    assert ledger["received_paise"] == 15000000
    for path in (
        f"/api/v1/billing/invoices/{invoice['id']}/pdf",
        f"/api/v1/billing/payments/{pay.json()['id']}/receipt",
        f"/api/v1/billing/orders/{booking['id']}/pdf",
    ):
        pdf = await owner.get(path)
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-"), path
    cancel = await owner.post(f"/api/v1/billing/invoices/{invoice['id']}/cancel")
    assert cancel.json()["error"]["code"] == "invoice_has_payments"
    await owner.post(f"/api/v1/billing/payments/{pay.json()['id']}/void")
    assert (await owner.post(f"/api/v1/billing/invoices/{invoice['id']}/cancel")).json()[
        "status"
    ] == "cancelled"


async def test_expenses_and_summary(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    crew = (await owner.post("/api/v1/crew", json={"name": "Aman", "role": "Drone"})).json()
    exp = await owner.post(
        "/api/v1/billing/expenses",
        json={
            "category": "crew",
            "amount_paise": 800000,
            "spent_on": "2026-11-12",
            "crew_member_id": crew["id"],
        },
    )
    assert exp.status_code == 201 and exp.json()["payee_name"] == "Aman"
    s = (
        await owner.get("/api/v1/billing/summary", params={"start": "2026-11-01", "end": "2026-11-30"})
    ).json()
    assert s["expenses_paise"] == 800000

    # Monthly trends (dashboard/billing charts) put the expense in its month.
    trends = (await owner.get("/api/v1/billing/trends", params={"months": 24})).json()
    assert len(trends) == 24 and trends[-1]["month"] >= "2026-11"
    assert sum(t["expenses_paise"] for t in trends if t["month"] == "2026-11") == 800000

    # Payments filter by date received.
    client = (await owner.post("/api/v1/clients", json={"full_name": "Riya", "phone": "9800000009"})).json()
    for day in ("2026-10-05", "2026-11-05"):
        r = await owner.post(
            "/api/v1/billing/payments",
            json={"client_id": client["id"], "amount_paise": 100000, "method": "upi", "paid_on": day},
        )
        assert r.status_code == 201
    nov = (
        await owner.get("/api/v1/billing/payments", params={"start": "2026-11-01", "end": "2026-11-30"})
    ).json()
    assert [p["paid_on"] for p in nov["items"]] == ["2026-11-05"]


async def test_passcode_lock(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    assert (await owner.put("/api/v1/billing/lock/passcode", json={"passcode": "4321"})).status_code == 200
    assert (await owner.get("/api/v1/billing/invoices")).status_code == 200  # unlocked by setting it
    await owner.post("/api/v1/billing/lock/lock")
    locked = await owner.get("/api/v1/billing/invoices")
    assert locked.status_code == 403 and locked.json()["error"]["code"] == "billing_locked"
    assert (await owner.post("/api/v1/billing/lock/unlock", json={"passcode": "0000"})).status_code == 422
    assert (await owner.post("/api/v1/billing/lock/unlock", json={"passcode": "4321"})).status_code == 200
    assert (await owner.get("/api/v1/billing/invoices")).status_code == 200


async def test_quotation_versions_and_share_link(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)

    async def upload(data: bytes) -> str:
        ticket = (
            await owner.post("/api/v1/billing/quotations/upload", json={"size_bytes": len(data)})
        ).json()
        put = await owner.put(
            ticket["upload_url"].replace("http://testserver", ""),
            content=data,
            headers=ticket["headers"],
        )
        assert put.status_code == 204
        return str(ticket["key"])

    bad = await owner.post(
        "/api/v1/billing/quotations",
        json={
            "client_id": client_id,
            "title": "Gold package",
            "key": await upload(b"not a pdf at all"),
        },
    )
    assert bad.status_code == 422
    q = (
        await owner.post(
            "/api/v1/billing/quotations",
            json={
                "client_id": client_id,
                "title": "Gold package",
                "key": await upload(b"%PDF-1.7 v1"),
            },
        )
    ).json()
    q2 = (
        await owner.post(
            f"/api/v1/billing/quotations/{q['id']}/versions",
            json={"key": await upload(b"%PDF-1.7 v2"), "note": "Added drone"},
        )
    ).json()
    assert q2["current_version"] == 2 and len(q2["versions"]) == 2
    share = (
        await owner.post(
            "/api/v1/billing/shares", json={"document_type": "quotation", "document_id": q["id"]}
        )
    ).json()
    anon = await make_client()
    opened = await anon.get(share["pdf_url"].replace("http://testserver", ""), follow_redirects=True)
    assert opened.status_code == 200 and opened.content == b"%PDF-1.7 v2"
    links = (
        await owner.get(
            "/api/v1/billing/shares", params={"document_type": "quotation", "document_id": q["id"]}
        )
    ).json()
    assert links[0]["open_count"] == 1
    await owner.delete(f"/api/v1/billing/shares/{share['id']}")
    assert (await anon.get(share["pdf_url"].replace("http://testserver", ""))).status_code == 404


async def test_staff_cannot_see_billing(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    assert (await photographer.get("/api/v1/billing/invoices")).status_code == 403
    other = await owner_with_studio(make_client, "b@example.com", "Other")
    client_id = await create_client_record(owner)
    inv = (
        await owner.post(
            "/api/v1/billing/invoices",
            json={
                "client_id": client_id,
                "issue_date": "2026-11-10",
                "tax_mode": "none",
                "lines": [{"description": "Shoot", "unit_price_paise": 100}],
            },
        )
    ).json()
    assert (await other.get(f"/api/v1/billing/invoices/{inv['id']}")).status_code == 404


async def test_invoice_counts_advance_and_links_later_payments(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    _, client_id = await _setup(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()

    # The booking advance is a payment not yet on any invoice.
    unlinked = (
        await owner.get("/api/v1/billing/payments", params={"order_id": booking["id"], "unlinked": True})
    ).json()["items"]
    assert [p["amount_paise"] for p in unlinked] == [5000000]
    advance_id = unlinked[0]["id"]

    inv = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "order_id": booking["id"],
            "issue_date": "2026-11-10",
            "lines": [{"description": "Wedding photography", "unit_price_paise": 20000000, "gst_rate": 18}],
            "apply_payment_ids": [advance_id],
        },
    )
    assert inv.status_code == 201, inv.text
    invoice = inv.json()
    assert invoice["paid_paise"] == 5000000 and invoice["payment_state"] == "partial"
    assert (
        await owner.get("/api/v1/billing/payments", params={"order_id": booking["id"], "unlinked": True})
    ).json()["items"] == []

    # A payment recorded on its own can be linked afterwards…
    loose = (
        await owner.post(
            "/api/v1/billing/payments",
            json={"client_id": client_id, "amount_paise": 18600000, "method": "upi", "paid_on": "2026-11-12"},
        )
    ).json()
    linked = await owner.post(
        f"/api/v1/billing/payments/{loose['id']}/link", json={"invoice_id": invoice["id"]}
    )
    assert linked.status_code == 200 and linked.json()["invoice_number"] == invoice["number"]
    assert (await owner.get(f"/api/v1/billing/invoices/{invoice['id']}")).json()["payment_state"] == "paid"

    # …but never beyond the invoice total, and never onto a second invoice.
    extra = (
        await owner.post(
            "/api/v1/billing/payments",
            json={"client_id": client_id, "amount_paise": 100, "method": "cash", "paid_on": "2026-11-12"},
        )
    ).json()
    over = await owner.post(
        f"/api/v1/billing/payments/{extra['id']}/link", json={"invoice_id": invoice["id"]}
    )
    assert over.status_code == 422 and over.json()["error"]["code"] == "payments_exceed_total"
    again = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-11-10",
            "lines": [{"description": "Album", "unit_price_paise": 1000000}],
            "apply_payment_ids": [loose["id"]],
        },
    )
    assert again.status_code == 409 and again.json()["error"]["code"] == "payment_linked"

    # Unlinking puts it back on the client's account.
    back = await owner.post(f"/api/v1/billing/payments/{loose['id']}/link", json={"invoice_id": None})
    assert back.status_code == 200 and back.json()["invoice_id"] is None


async def test_gst_register_export(make_client: ClientFactory) -> None:
    import io

    from openpyxl import load_workbook

    owner = await owner_with_studio(make_client)
    _, client_id = await _setup(owner)
    lines = [
        {
            "description": "Wedding photography",
            "unit_price_paise": 20000000,
            "gst_rate": 18,
            "sac_code": "998383",
        },
        {"description": "Album", "unit_price_paise": 1000000, "gst_rate": 12},
    ]
    intra = await owner.post(
        "/api/v1/billing/invoices", json={"client_id": client_id, "issue_date": "2026-11-10", "lines": lines}
    )
    assert intra.status_code == 201, intra.text
    inter = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-12-01",
            "place_of_supply": "27",
            "lines": [{"description": "Prints", "unit_price_paise": 500000, "gst_rate": 18}],
        },
    )
    cancelled = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-11-20",
            "lines": [{"description": "=HYPERLINK(1)", "unit_price_paise": 100, "gst_rate": 18}],
        },
    )
    await owner.post(f"/api/v1/billing/invoices/{cancelled.json()['id']}/cancel")

    res = await owner.get("/api/v1/billing/exports/gst-register.xlsx?start=2026-11-01&end=2026-11-30")
    assert res.status_code == 200 and res.headers["cache-control"] == "private, no-store"
    book = load_workbook(io.BytesIO(res.content))
    register = [r for r in book["GST register"].iter_rows(min_row=2, values_only=True)]
    # The December invoice is outside the range; the November one has a row per rate.
    assert [(r[1], r[2], r[9]) for r in register] == [
        ("INV-0001", "Issued", 12),
        ("INV-0001", "Issued", 18),
        ("INV-0003", "Cancelled", 18),
    ]
    twelve, eighteen, void = register
    assert eighteen[7] == "23AAAAA0000A1Z5" and eighteen[8] == "998383" and eighteen[5].startswith("23-")
    assert eighteen[10:] == (200000, 18000, 18000, 0, 236000)
    assert twelve[10:] == (10000, 600, 600, 0, 11200)
    assert void[10:] == (0, 0, 0, 0, 0)
    summary = list(book["By GST rate"].iter_rows(min_row=2, values_only=True))
    assert summary[-1] == ("Total", 210000, 18600, 18600, 0, 247200)

    everything = load_workbook(
        io.BytesIO((await owner.get("/api/v1/billing/exports/gst-register.xlsx")).content)
    )
    igst = [
        r
        for r in everything["GST register"].iter_rows(min_row=2, values_only=True)
        if r[1] == inter.json()["number"]
    ]
    assert igst[0][11:14] == (0, 0, 900)

    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    assert (await photographer.get("/api/v1/billing/exports/gst-register.xlsx")).status_code == 403
    await owner.put("/api/v1/billing/lock/passcode", json={"passcode": "4321"})
    await owner.post("/api/v1/billing/lock/lock")
    locked = await owner.get("/api/v1/billing/exports/gst-register.xlsx")
    assert locked.status_code == 403 and locked.json()["error"]["code"] == "billing_locked"


async def test_upi_qr_and_whatsapp_payment_reminder(make_client: ClientFactory) -> None:
    from urllib.parse import unquote

    from app.features.billing import upi

    owner = await owner_with_studio(make_client)
    profile_id, client_id = await _setup(owner)
    profile = next(p for p in (await owner.get("/api/v1/billing/profiles")).json() if p["id"] == profile_id)
    body = {k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix", "state_code", "gstin")}
    bad = await owner.put(f"/api/v1/billing/profiles/{profile_id}", json={**body, "upi_id": "not a upi id"})
    assert bad.status_code == 422
    saved = await owner.put(
        f"/api/v1/billing/profiles/{profile_id}", json={**body, "upi_id": "lensandlight@okhdfcbank"}
    )
    assert saved.status_code == 200 and saved.json()["upi_id"] == "lensandlight@okhdfcbank"

    inv = (
        await owner.post(
            "/api/v1/billing/invoices",
            json={
                "client_id": client_id,
                "issue_date": "2026-11-10",
                "lines": [{"description": "Album", "unit_price_paise": 1000000, "gst_rate": 0}],
            },
        )
    ).json()
    reminder = await owner.post(f"/api/v1/billing/invoices/{inv['id']}/reminder")
    assert reminder.status_code == 200, reminder.text
    r = reminder.json()
    assert r["balance_paise"] == 1000000
    token = r["share_url"].rsplit("/", 1)[-1]
    summary = (await owner.get(f"/api/v1/share/{token}/info")).json()
    assert summary["number"] == inv["number"]
    assert summary["upi_link"] and "am=10000.00" in summary["upi_link"]

    assert "INV-0001" in r["message"] and "lensandlight@okhdfcbank" in r["message"]
    assert r["share_url"] in unquote(r["whatsapp_url"]) and r["whatsapp_url"].startswith("https://wa.me/")
    pdf = await owner.get(f"/api/v1/billing/invoices/{inv['id']}/pdf")
    assert pdf.status_code == 200 and b"/Subtype /Image" in pdf.content  # the scan-to-pay QR

    # the UPI link asks for exactly the balance
    uri = upi.pay_uri("lensandlight@okhdfcbank", "Lens & Light", 1000050, "Invoice INV-0001")
    assert "am=10000.50" in uri and "cu=INR" in uri and "pa=lensandlight@okhdfcbank" in uri

    # once paid in full, there is nothing to remind about
    await owner.post(
        "/api/v1/billing/payments",
        json={"invoice_id": inv["id"], "amount_paise": 1000000, "method": "upi", "paid_on": "2026-11-11"},
    )
    settled = (await owner.get(f"/api/v1/share/{token}/info")).json()
    assert settled["upi_link"] is None and settled["bank_details"] is None
    done = await owner.post(f"/api/v1/billing/invoices/{inv['id']}/reminder")
    assert done.status_code == 409 and done.json()["error"]["code"] == "nothing_due"


async def test_payment_recording_is_idempotent_and_stays_within_the_invoice(
    make_client: ClientFactory,
) -> None:
    import asyncio
    import uuid

    owner = await owner_with_studio(make_client)
    _, client_id = await _setup(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    second = booking_payload(client_id, title="Second wedding", acknowledge_clashes=True)
    other = (await owner.post("/api/v1/bookings", json=second)).json()
    assert "id" in other, other
    invoice = (
        await owner.post(
            "/api/v1/billing/invoices",
            json={
                "client_id": client_id,
                "order_id": booking["id"],
                "issue_date": "2026-11-10",
                "lines": [{"description": "Album", "unit_price_paise": 1_000_000}],
            },
        )
    ).json()
    base = {"amount_paise": 400_000, "method": "upi", "paid_on": "2026-11-12"}

    # A double tap (two sends of the same form at once) gives one payment and one receipt.
    key = str(uuid.uuid4())
    first, second = await asyncio.gather(
        owner.post(
            "/api/v1/billing/payments", json={**base, "invoice_id": invoice["id"], "submission_key": key}
        ),
        owner.post(
            "/api/v1/billing/payments", json={**base, "invoice_id": invoice["id"], "submission_key": key}
        ),
    )
    assert first.status_code == second.status_code == 201, (first.text, second.text)
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["receipt_number"] == second.json()["receipt_number"]
    # The receipt number given back by the retry is reused: numbering stays continuous.
    nxt = await owner.post("/api/v1/billing/payments", json={**base, "client_id": client_id})
    assert int(nxt.json()["receipt_number"][-4:]) == int(first.json()["receipt_number"][-4:]) + 1
    await owner.post(f"/api/v1/billing/payments/{nxt.json()['id']}/void")

    # More than is due on the invoice is refused (the rest goes on the client's account).
    due = invoice["total_paise"] - 400_000
    over = await owner.post(
        "/api/v1/billing/payments", json={**base, "invoice_id": invoice["id"], "amount_paise": due + 1}
    )
    assert over.status_code == 422 and over.json()["error"]["code"] == "payments_exceed_total"
    # An invoice and a booking that don't belong together are refused.
    mismatch = await owner.post(
        "/api/v1/billing/payments",
        json={**base, "invoice_id": invoice["id"], "order_id": other["id"], "amount_paise": 100},
    )
    assert mismatch.status_code == 422 and mismatch.json()["error"]["code"] == "order_mismatch"
    # Two payments at once that each fit but together don't: one is refused.
    half = due // 2 + 1
    both = await asyncio.gather(
        *(
            owner.post(
                "/api/v1/billing/payments",
                json={**base, "invoice_id": invoice["id"], "amount_paise": half},
            )
            for _ in range(2)
        )
    )
    assert sorted(r.status_code for r in both) == [201, 422]
    state = (await owner.get(f"/api/v1/billing/invoices/{invoice['id']}")).json()
    assert state["paid_paise"] == 400_000 + half and state["payment_state"] == "partial"


def _png() -> str:
    import base64
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (40, 30), (20, 120, 90)).save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


async def test_payment_proof_photo(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    _, client_id = await _setup(owner)
    body = {"client_id": client_id, "amount_paise": 10000, "method": "upi", "paid_on": "2026-12-01"}
    with_proof = await owner.post("/api/v1/billing/payments", json={**body, "proof_image": _png()})
    assert with_proof.status_code == 201, with_proof.text
    assert with_proof.json()["has_proof"] is True
    image = await owner.get(f"/api/v1/billing/payments/{with_proof.json()['id']}/proof")
    assert image.status_code == 200 and image.headers["content-type"] == "image/jpeg"
    assert image.content.startswith(b"\xff\xd8")  # re-encoded as JPEG

    later = (await owner.post("/api/v1/billing/payments", json=body)).json()
    assert later["has_proof"] is False
    assert (await owner.get(f"/api/v1/billing/payments/{later['id']}/proof")).status_code == 404
    added = await owner.put(f"/api/v1/billing/payments/{later['id']}/proof", json={"image": _png()})
    assert added.status_code == 200 and added.json()["has_proof"] is True

    bad = await owner.put(f"/api/v1/billing/payments/{later['id']}/proof", json={"image": "bm90IGFuIGltYWdl"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "bad_proof_image"
    other = await owner_with_studio(make_client, email="other-proof@example.com")
    assert (await other.get(f"/api/v1/billing/payments/{later['id']}/proof")).status_code == 404
