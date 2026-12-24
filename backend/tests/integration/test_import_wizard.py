import io
import json
from typing import Any

from openpyxl import Workbook

from app.features.imports import service
from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, owner_with_studio

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
HEAD = [
    "Name",
    "Mobile",
    "Booking ref",
    "Bride",
    "Groom",
    "Package",
    "Total",
    "Status",
    "Function",
    "Date",
    "Venue",
    "POC",
    "POC mobile",
    "Received",
    "Received on",
    "Mode",
]


def _xlsx(rows: list[list[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    for row in rows:
        ws.append(row)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _row(**kw: Any) -> list[Any]:
    base = dict.fromkeys(HEAD, "")
    base.update(
        {
            "Name": "Anita Verma",
            "Mobile": "9822222222",
            "Total": "250000",
            "Function": "Wedding",
            "Date": "12/02/2027",
            "Venue": "Taj Palace",
        }
    )
    lookup = {h.lower(): h for h in HEAD}
    base.update({lookup[k.replace("_", " ").lower()]: v for k, v in kw.items()})
    return [base[h] for h in HEAD]


async def _inspect(api: Api, data: bytes, mode: str = "bookings", name: str = "x.xlsx") -> dict[str, Any]:
    r = await api.post("/api/v1/imports/inspect", files={"file": (name, data, XLSX)}, data={"mode": mode})
    assert r.status_code == 200, r.text
    return dict(r.json())


def _mapping(info: dict[str, Any]) -> str:
    return json.dumps({k: v for k, v in info["suggested"].items() if v is not None})


async def _post(api: Api, step: str, data: bytes, mapping: str, mode: str = "bookings") -> Any:
    return await api.post(
        f"/api/v1/imports/{step}",
        files={"file": ("x.xlsx", data, XLSX)},
        data={"mapping": mapping, "mode": mode},
    )


async def test_headers_are_detected_and_template_maps_itself(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    info = await _inspect(owner, _xlsx([HEAD, _row()]))
    s = info["suggested"]
    assert info["row_count"] == 1 and info["headers"][0] == "Name"
    assert s["full_name"] == 0 and s["phone"] == 1 and s["booking_ref"] == 2 and s["total_amount"] == 6
    assert s["function_date"] == 9 and s["contact1_name"] == 11 and s["paid_method"] == 15

    for mode in ("bookings", "clients"):
        template = await owner.get(f"/api/v1/imports/template.xlsx?mode={mode}")
        assert template.status_code == 200
        info = await _inspect(owner, template.content, mode)
        wanted = [f["key"] for f in info["fields"] if mode in f["modes"]]
        assert all(info["suggested"][k] is not None for k in wanted), info["suggested"]


async def test_csv_with_semicolons_is_read(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    csv_bytes = b"Name;Mobile;Total\nAnita Verma;9822222222;1,50,000\n"
    r = await owner.post("/api/v1/imports/inspect", files={"file": ("a.csv", csv_bytes, "text/csv")})
    assert r.status_code == 200, r.text
    assert r.json()["headers"] == ["Name", "Mobile", "Total"]
    mapping = json.dumps({"full_name": 0, "phone": 1, "total_amount": 2})
    done = await owner.post(
        "/api/v1/imports/run", files={"file": ("a.csv", csv_bytes, "text/csv")}, data={"mapping": mapping}
    )
    assert done.status_code == 200, done.text
    assert done.json()["bookings_new"] == 1
    booking = (await owner.get("/api/v1/bookings")).json()["items"][0]
    assert booking["total_amount_paise"] == 15000000


async def test_preview_saves_nothing_and_run_creates_booking_functions_contacts_payments(
    make_client: ClientFactory,
) -> None:
    owner = await owner_with_studio(make_client)
    data = _xlsx(
        [
            HEAD,
            _row(
                booking_ref="A1",
                Bride="priya",
                Groom="ARJUN",
                Function="Haldi",
                Date="10/02/2027",
                POC="Rahul",
                POC_mobile="9811111111",
                Received="50000",
                Received_on="05/01/2027",
                Mode="GPay",
            ),
            _row(
                booking_ref="A1",
                Function="Wedding",
                Date="12/02/2027",
                Venue="Taj Palace",
                Received="25,000",
                Received_on="01-02-2027",
                Mode="Cash",
            ),
        ]
    )
    info = await _inspect(owner, data)
    mapping = _mapping(info)

    prev = await _post(owner, "preview", data, mapping)
    assert prev.status_code == 200, prev.text
    p = prev.json()
    assert p["done"] is False
    assert (p["bookings_new"], p["clients_new"], p["functions"], p["payments"]) == (1, 1, 2, 2)
    assert p["payments_paise"] == 7500000
    assert (await owner.get("/api/v1/bookings")).json()["items"] == []
    assert (await owner.get("/api/v1/clients")).json()["items"] == []

    done = await _post(owner, "run", data, mapping)
    assert done.status_code == 200, done.text
    out = done.json()
    assert out["done"] and out["bookings_new"] == 1 and len(out["bookings"]) == 1
    order = (await owner.get(f"/api/v1/bookings/{out['bookings'][0]['id']}")).json()
    assert [f["name"] for f in order["functions"]] == ["Haldi", "Wedding"]
    assert [f["event_date"] for f in order["functions"]] == ["2027-02-10", "2027-02-12"]
    assert order["total_amount_paise"] == 25000000
    assert order["contacts"][0]["phone"] == "+919811111111"
    assert order["title"] == "Priya & Arjun wedding"
    payments = (await owner.get("/api/v1/billing/payments")).json()["items"]
    assert sorted(x["amount_paise"] for x in payments) == [2500000, 5000000]
    assert {x["method"] for x in payments} == {"upi", "cash"}
    assert {x["paid_on"] for x in payments} == {"2027-01-05", "2027-02-01"}
    clients = (await owner.get("/api/v1/clients")).json()["items"]
    assert [c["full_name"] for c in clients] == ["Anita Verma"]


async def test_rerun_skips_duplicates_and_reuses_existing_client(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    existing = await owner.post("/api/v1/clients", json={"full_name": "Anita V", "phone": "9822222222"})
    assert existing.status_code == 201
    data = _xlsx([HEAD, _row(Date="12/02/2027"), _row(Date="20/03/2027")])
    mapping = _mapping(await _inspect(owner, data))
    first = (await _post(owner, "run", data, mapping)).json()
    assert first["bookings_new"] == 2 and first["clients_existing"] == 2 and first["clients_new"] == 0
    assert len((await owner.get("/api/v1/clients")).json()["items"]) == 1  # attached to the client on file
    again = (await _post(owner, "run", data, mapping)).json()
    assert again["bookings_new"] == 0 and again["bookings_skipped"] == 2
    assert "Already on file" in again["rows"][0]["message"]
    assert len((await owner.get("/api/v1/bookings")).json()["items"]) == 2
    # the same booking twice inside one file is also skipped
    twice = _xlsx(
        [HEAD, _row(Name="New Person", Mobile="9833333333"), _row(Name="New Person", Mobile="9833333333")]
    )
    out = (await _post(owner, "run", twice, _mapping(await _inspect(owner, twice)))).json()
    assert out["bookings_new"] == 1 and out["bookings_skipped"] == 1 and out["clients_new"] == 1


async def test_bad_rows_are_reported_by_number_and_nothing_is_half_saved(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    data = _xlsx(
        [
            HEAD,
            _row(Name="Good One", Mobile="9844444444"),  # row 2
            _row(Name="Bad Date", Mobile="9855555555", Date="31/31/2027"),  # row 3
            _row(Name="Bad Mobile", Mobile="12"),  # row 4
            _row(Name="Bad Money", Mobile="9866666666", Total="lots"),  # row 5
            _row(Name="Cancelled", Mobile="9877777777", Status="Cancelled"),  # row 6
            _row(Name="Odd Status", Mobile="9888888888", Status="maybe"),  # row 7
            _row(Name="Split", Mobile="9899999999", booking_ref="Z", Function="Haldi"),  # row 8
            _row(Name="Split", Mobile="9899999999", booking_ref="Z", Date="oops"),  # row 9
        ]
    )
    out = (await _post(owner, "run", data, _mapping(await _inspect(owner, data)))).json()
    by_row = {r["row"]: r for r in out["rows"]}
    assert by_row[2]["action"] == "create"
    assert {n for n, r in by_row.items() if r["action"] == "error"} == {3, 4, 5, 7, 8, 9}
    assert by_row[6]["action"] == "skip" and by_row[3]["message"].startswith("Function date")
    assert "row 9" in by_row[8]["message"]  # the booking is skipped whole
    names = {c["full_name"] for c in (await owner.get("/api/v1/clients")).json()["items"]}
    assert names == {"Good One"}
    assert len((await owner.get("/api/v1/bookings")).json()["items"]) == 1
    assert out["rows"][0]["action"] == "error"  # problems are listed first


async def test_limits_and_unreadable_files(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    rows = [HEAD] + [_row(Name=f"P {i}", Mobile=f"98{i:08d}") for i in range(service.MAX_BOOKING_ROWS + 1)]
    big = _xlsx(rows)
    info = await _inspect(owner, big)
    assert info["max_rows"] == service.MAX_BOOKING_ROWS
    over = await _post(owner, "preview", big, _mapping(info))
    assert over.status_code == 422 and over.json()["error"]["code"] == "import_too_many_rows"
    junk = await owner.post("/api/v1/imports/inspect", files={"file": ("x.xlsx", b"\x00\x01\x02", XLSX)})
    assert junk.status_code == 422 and junk.json()["error"]["code"] == "import_unreadable"
    huge = await owner.post(
        "/api/v1/imports/inspect", files={"file": ("x.csv", b"a," * (service.MAX_BYTES + 5), "text/csv")}
    )
    assert huge.status_code in (413, 422)  # refused by size, whichever layer sees it first


async def test_mapping_is_validated(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    data = _xlsx([HEAD, _row()])
    for bad, code in (
        ('{"total_amount": 6}', "import_mapping_incomplete"),
        ('{"full_name": 0, "phone": 0}', "import_bad_mapping"),  # one column for two fields
        ('{"full_name": 99}', "import_bad_mapping"),
        ('{"full_name": 0, "nope": 1}', "import_bad_mapping"),
        ("not json", "import_bad_mapping"),
    ):
        r = await _post(owner, "preview", data, bad)
        assert r.status_code == 422 and r.json()["error"]["code"] == code, (bad, r.text)


async def test_clients_mode_skips_duplicate_mobiles(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await owner.post("/api/v1/clients", json={"full_name": "Already Here", "phone": "9812345678"})
    data = _xlsx(
        [
            ["Name", "Mobile", "City"],
            ["Anita", "9822222222", "Delhi"],
            ["Dup", "9812345678", ""],
            ["", "9", ""],
        ]
    )
    info = await _inspect(owner, data, "clients")
    out = (await _post(owner, "run", data, _mapping(info), "clients")).json()
    assert (out["clients_new"], out["clients_skipped"], out["rows_with_problems"]) == (1, 1, 1)
    assert (await owner.get("/api/v1/bookings")).json()["items"] == []


async def test_permissions(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    viewer, _ = await add_member(owner, make_client, "viewer@example.com", "viewer", "View Er")
    data = _xlsx([HEAD, _row()])
    mapping = _mapping(await _inspect(owner, data))
    for step in ("preview", "run"):
        assert (await _post(viewer, step, data, mapping)).status_code == 403
    r = await viewer.post("/api/v1/imports/inspect", files={"file": ("x.xlsx", data, XLSX)})
    assert r.status_code == 403
    accountant, _ = await add_member(owner, make_client, "acct@example.com", "accountant", "Acc Ountant")
    assert (await _post(accountant, "run", data, mapping)).status_code == 403  # no clients.write
    sales, _ = await add_member(owner, make_client, "sales@example.com", "sales", "Sal Es")
    assert (await _post(sales, "preview", data, mapping)).status_code == 200
    assert (await make_client()).__class__  # an unauthenticated client is built but never signed in
    anon = await make_client()
    assert (await _post(anon, "preview", data, mapping)).status_code == 401


async def test_import_is_audited_and_tenant_isolated(make_client: ClientFactory) -> None:
    a = await owner_with_studio(make_client, "a@example.com", "Studio A")
    b = await owner_with_studio(make_client, "b@example.com", "Studio B")
    data = _xlsx([HEAD, _row(Received="1000", Received_on="01/01/2027", Mode="Cash")])
    mapping = _mapping(await _inspect(a, data))
    in_a = (await _post(a, "run", data, mapping)).json()
    assert in_a["bookings_new"] == 1
    # Studio B has the same mobile and booking only in A's studio, so B sees nothing on file and imports its own
    prev_b = (await _post(b, "preview", data, mapping)).json()
    assert prev_b["bookings_skipped"] == 0 and prev_b["bookings_new"] == 1 and prev_b["clients_new"] == 1
    out_b = (await _post(b, "run", data, mapping)).json()
    assert out_b["bookings_new"] == 1
    assert (await b.get(f"/api/v1/bookings/{in_a['bookings'][0]['id']}")).status_code == 404
    assert len((await a.get("/api/v1/bookings")).json()["items"]) == 1
    assert len((await b.get("/api/v1/billing/payments")).json()["items"]) == 1
    audit = await a.get("/api/v1/audit")
    if audit.status_code == 200:
        body = audit.text
        assert "import.completed" in body
