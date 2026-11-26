"""Premade packages: kept per studio, picked on a booking, and the start of its quotation."""

from tests.conftest import ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio

GOLD = {
    "name": "Gold",
    "price_paise": 22_500_000,
    "description": "Two-day wedding coverage",
    "services": [{"count": 1, "name": "Candid Photographer"}, {"count": 1, "name": "Cinematographer"}],
    "deliverables": [{"count": 1, "name": "Teaser (approx. 1 min)"}],
    "complimentary": [{"count": 1, "name": "Mini album"}],
    "add_ons": [{"name": "Drone", "price_paise": 800_000}],
}


async def test_package_fills_booking_quotation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    # a new studio starts with editable examples, priced at zero for the studio to set
    starters = (await owner.get("/api/v1/packages")).json()
    assert [p["name"] for p in starters] == [
        "Wedding: full coverage",
        "Wedding: photos only",
        "Pre-wedding shoot",
    ]
    assert all(p["price_paise"] == 0 and p["services"] for p in starters)
    for p in starters:
        assert (await owner.delete(f"/api/v1/packages/{p['id']}")).status_code == 204
    made = await owner.post("/api/v1/packages", json=GOLD)
    assert made.status_code == 201, made.text
    package = made.json()
    assert (await owner.post("/api/v1/packages", json=GOLD)).json()["error"]["code"] == "package_exists"
    assert [p["name"] for p in (await owner.get("/api/v1/packages")).json()] == ["Gold"]

    payload = booking_payload(
        await create_client_record(owner),
        status="quoted",
        advance_paise=0,
        package_name="Gold",
        package_id=package["id"],
        total_amount_paise=0,
    )
    booking = (await owner.post("/api/v1/bookings", json=payload)).json()
    assert booking["package_id"] == package["id"]
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking["id"]})).json()
    c = q["content"]
    assert c["package_price_paise"] == 22_500_000
    assert all(
        [s["name"] for s in p["services"]] == ["Candid Photographer", "Cinematographer"]
        for p in c["programs"]
    )
    assert c["deliverables"][0]["name"].startswith("Teaser") and c["complimentary"][0]["name"] == "Mini album"
    assert c["add_ons"][0]["name"] == "Drone" and c["add_ons"][0]["included"] is False

    # Another studio can't use it, and removing it keeps the booking's package name.
    other = await owner_with_studio(make_client, email="other@example.com")
    stolen = booking_payload(await create_client_record(other), package_id=package["id"])
    assert (await other.post("/api/v1/bookings", json=stolen)).status_code == 404
    assert (await owner.delete(f"/api/v1/packages/{package['id']}")).status_code == 204
    assert (await owner.get("/api/v1/packages")).json() == []
    kept = (await owner.get(f"/api/v1/bookings/{booking['id']}")).json()
    assert kept["package_name"] == "Gold"
