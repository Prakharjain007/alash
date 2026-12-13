"""Guest page looks (owner request 2026-12-08): templates, the studio's look and each event's own,
cover and logo uploads, the guest page's view of it, and who may change it."""

import io
from typing import Any

from PIL import Image
from sqlalchemy import select, update

from app.features.billing.render.design import contrast
from app.features.guest_brand import look as looks
from app.features.guest_brand import schemas
from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, booking_payload, owner_with_studio


def _jpeg(size: tuple[int, int] = (1200, 800), *, gps: bool = False) -> bytes:
    """A plain placeholder image, optionally carrying EXIF (camera make and a GPS block)."""
    image = Image.new("RGB", size, (180, 140, 120))
    out = io.BytesIO()
    if gps:
        exif = Image.Exif()
        exif[0x010F] = "PlaceholderCam"  # Make
        exif[0x8825] = {1: "N", 2: (19.0, 4.0, 0.0)}  # GPSInfo
        image.save(out, "JPEG", exif=exif)
    else:
        image.save(out, "JPEG")
    return out.getvalue()


async def _upload(owner: Api, kind: str, data: bytes, content_type: str = "image/jpeg") -> str:
    ticket = await owner.post(
        "/api/v1/guest-brand/upload",
        json={"kind": kind, "content_type": content_type, "size_bytes": len(data)},
    )
    assert ticket.status_code == 200, ticket.text
    body = ticket.json()
    put = await owner.put(
        body["upload_url"].replace("http://testserver", ""), content=data, headers=body["headers"]
    )
    assert put.status_code == 204, put.text
    return str(body["key"])


async def _event(owner: Api, n: int = 0) -> dict[str, Any]:
    made = await owner.post(
        "/api/v1/clients", json={"full_name": f"Guest Event {n}", "phone": f"98123456{n:02d}"}
    )
    assert made.status_code == 201, made.text
    response = await owner.post(
        "/api/v1/bookings", json=booking_payload(made.json()["id"], acknowledge_clashes=True)
    )
    assert response.status_code == 201, response.text
    booking = response.json()
    gallery = (
        await owner.patch(
            f"/api/v1/galleries/orders/{booking['id']}", json={"pin": "135724", "published": True}
        )
    ).json()
    return {"order_id": booking["id"], "guest_code": gallery["guest_code"], "title": gallery["title"]}


def _look(**changes: Any) -> dict[str, Any]:
    return {**schemas.GuestLook().model_dump(), **changes}


def _readable(p: dict[str, str]) -> None:
    for text in ("ink", "soft"):
        for bg in ("bg", "surface", "tint"):
            assert contrast(p[text], p[bg]) >= 4.5, (text, bg, p)
    assert contrast(p["accent_text"], p["bg"]) >= 4.5
    assert contrast(p["accent_text"], p["surface"]) >= 4.5
    assert contrast(p["on_accent"], p["accent"]) >= 4.5
    assert contrast(p["accent"], p["bg"]) >= 3.0


async def test_templates_are_distinct_and_readable(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    options = (await owner.get("/api/v1/guest-brand/options")).json()
    templates = options["templates"]
    assert [t["name"] for t in templates] == [
        "Classic Ivory",
        "Midnight Gold",
        "Floral Blush",
        "Minimal Mono",
        "Royal Heritage",
        "Mehendi Garden",
    ]
    # no two templates share a palette, a font pairing or a layout
    assert len({t["palette"]["bg"] for t in templates}) == len(templates)
    assert len({(t["look"]["heading_font"], t["look"]["body_font"]) for t in templates}) == len(templates)
    assert len({(t["look"]["hero"], t["look"]["grid"], t["look"]["buttons"]) for t in templates}) == len(
        templates
    )
    for t in templates:
        _readable(t["palette"])
    fonts = {f["id"]: f for f in options["fonts"]}
    assert {f["id"] for f in options["fonts"] if f["body"]} == {"inter", "manrope", "jost"}
    # bundled files on our own origin only; the app's own Inter and Cormorant need none
    assert fonts["inter"]["faces"] == [] and fonts["cormorant"]["faces"] == []
    for f in options["fonts"]:
        for face in f["faces"]:
            assert face["url"].startswith("/api/v1/document-fonts/") and "-latin-" in face["url"]
            assert (await owner.get(face["url"])).status_code == 200


def test_contrast_fallback() -> None:
    """A pale accent on a light page: text and buttons are darkened, and the studio is told."""
    look = schemas.GuestLook(accent="#f2d24b", tone="neutral")
    p = looks.palette(look)
    _readable(p.model_dump())
    assert p.accent_text != "#f2d24b" and p.accent != "#f2d24b"
    notes = looks.contrast_notes(look, p)
    assert any("4.5:1" in n for n in notes) and any("Buttons" in n for n in notes)
    # a dark page colour with "light" picked: the text follows the page
    dark = schemas.GuestLook(tone="custom", background="#1a1020", mode="light", accent="#e0b04a")
    pd = looks.palette(dark)
    _readable(pd.model_dump())
    assert any("dark" in n for n in looks.contrast_notes(dark, pd))
    # a mid-grey custom page still gets readable text
    _readable(
        looks.palette(schemas.GuestLook(tone="custom", background="#808080", accent="#808080")).model_dump()
    )


async def test_studio_look_applies_to_events_until_one_has_its_own(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    event = await _event(owner)
    guest = await make_client()
    page = (await guest.get(f"/api/v1/guest/{event['guest_code']}")).json()
    assert page["look"] is None  # nothing saved: the event theme as before

    first = (await owner.get("/api/v1/guest-brand")).json()
    assert first["saved"] is False and first["look"]["template"] == "classic_ivory"
    saved = await owner.put(
        "/api/v1/guest-brand",
        json={
            "look": _look(
                template="midnight_gold", mode="dark", accent="#d4a64a", display_name="Lens & Light"
            )
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["saved"] is True

    page = (await guest.get(f"/api/v1/guest/{event['guest_code']}")).json()
    assert page["look"]["template"] == "midnight_gold" and page["look"]["mode"] == "dark"
    assert page["look"]["display_name"] == "Lens & Light"

    inherited = (await owner.get(f"/api/v1/guest-brand/orders/{event['order_id']}")).json()
    assert inherited["saved"] is False and inherited["look"]["template"] == "midnight_gold"
    assert inherited["event_title"] == event["title"]
    own = await owner.put(
        f"/api/v1/guest-brand/orders/{event['order_id']}",
        json={
            "look": _look(
                template="floral_blush", event_title="Aanya & Kabir", welcome="Thank you for coming"
            )
        },
    )
    assert own.status_code == 200 and own.json()["saved"] is True
    page = (await guest.get(f"/api/v1/guest/{event['guest_code']}")).json()
    assert page["look"]["template"] == "floral_blush"
    assert (
        page["look"]["event_title"] == "Aanya & Kabir" and page["look"]["welcome"] == "Thank you for coming"
    )

    # an event title set on the studio look never renames every event
    await owner.put("/api/v1/guest-brand", json={"look": _look(event_title="Not every event")})
    other = await _event(owner, 1)
    assert (await guest.get(f"/api/v1/guest/{other['guest_code']}")).json()["look"]["event_title"] is None

    reset = await owner.delete(f"/api/v1/guest-brand/orders/{event['order_id']}")
    assert reset.status_code == 200 and reset.json()["saved"] is False
    page = (await guest.get(f"/api/v1/guest/{event['guest_code']}")).json()
    assert page["look"]["template"] == "classic_ivory"


async def test_public_look_has_only_what_the_page_needs(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    event = await _event(owner)
    cover = await _upload(owner, "cover", _jpeg())
    await owner.put(
        "/api/v1/guest-brand",
        json={"look": _look(heading_font="playfair", body_font="manrope"), "cover_key": cover},
    )
    page = (await (await make_client()).get(f"/api/v1/guest/{event['guest_code']}")).json()
    look = page["look"]
    assert set(look) == {
        "template", "mode", "corners", "grid", "buttons", "hero", "cover_fit", "focal_x", "focal_y",
        "overlay", "display_name", "event_title", "welcome", "cover_url", "cover_small_url", "logo_url",
        "palette", "heading_font", "body_font", "fonts",
    }  # fmt: skip
    assert "guest-brand" not in str(look)  # storage keys never reach the guest
    assert look["cover_url"].startswith("http://testserver/api/v1/img/")
    assert {f["family"] for f in look["fonts"]} == {"gb-playfair", "gb-manrope"}
    # served small through the signed image route, as WebP
    image = await owner.get(look["cover_small_url"].replace("http://testserver", ""))
    assert image.status_code == 200 and image.headers["content-type"] == "image/webp"
    assert Image.open(io.BytesIO(image.content)).width == 828


async def test_uploads_are_checked_and_reencoded(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    # wrong type or too big: refused before upload
    svg = await owner.post(
        "/api/v1/guest-brand/upload", json={"kind": "logo", "content_type": "image/svg+xml", "size_bytes": 10}
    )
    assert svg.status_code == 422
    big = await owner.post(
        "/api/v1/guest-brand/upload",
        json={"kind": "logo", "content_type": "image/png", "size_bytes": 3_000_000},
    )
    assert big.status_code == 422 and big.json()["error"]["code"] == "file_too_large"
    huge = await owner.post(
        "/api/v1/guest-brand/upload",
        json={"kind": "cover", "content_type": "image/jpeg", "size_bytes": 11_000_000},
    )
    assert huge.status_code == 422

    # a file that isn't an image, whatever it said it was
    fake = await _upload(owner, "logo", b"<svg onload=alert(1)>" + b" " * 40, "image/png")
    refused = await owner.put("/api/v1/guest-brand", json={"look": _look(), "logo_key": fake})
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "invalid_image"

    # a real photo: rotated upright, EXIF and GPS gone, at most 2400 px, WebP
    key = await _upload(owner, "cover", _jpeg((3000, 1500), gps=True))
    saved = (await owner.put("/api/v1/guest-brand", json={"look": _look(), "cover_key": key})).json()
    assert saved["cover_key"].endswith(".webp") and "/incoming/" not in saved["cover_key"]
    from app.integrations.storage import get_storage

    stored = await get_storage().get(saved["cover_key"])
    with Image.open(io.BytesIO(stored)) as im:
        assert im.format == "WEBP" and im.size == (2400, 1200)
        assert not im.getexif() and "exif" not in im.info
    assert await get_storage().head(key) is None  # the raw upload is gone

    # replacing the cover deletes the old file
    newer = await _upload(owner, "cover", _jpeg())
    replaced = (await owner.put("/api/v1/guest-brand", json={"look": _look(), "cover_key": newer})).json()
    assert replaced["cover_key"] != saved["cover_key"]
    assert await get_storage().head(saved["cover_key"]) is None
    # removing it too
    removed = (await owner.put("/api/v1/guest-brand", json={"look": _look(), "cover_key": None})).json()
    assert removed["cover_key"] is None and await get_storage().head(replaced["cover_key"]) is None


async def test_an_event_can_share_the_studio_cover(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    event = await _event(owner)
    cover = (
        await owner.put(
            "/api/v1/guest-brand", json={"look": _look(), "cover_key": await _upload(owner, "cover", _jpeg())}
        )
    ).json()["cover_key"]
    own = await owner.put(
        f"/api/v1/guest-brand/orders/{event['order_id']}", json={"look": _look(), "cover_key": cover}
    )
    assert own.status_code == 200 and own.json()["cover_key"] == cover
    # the event going back to the studio's look keeps the shared file
    await owner.delete(f"/api/v1/guest-brand/orders/{event['order_id']}")
    from app.integrations.storage import get_storage

    assert await get_storage().head(cover) is not None
    # a made-up key in this studio's folder isn't accepted
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    bad = await owner.put(
        "/api/v1/guest-brand", json={"look": _look(), "cover_key": f"studios/{studio_id}/guest-brand/x.webp"}
    )
    assert bad.status_code == 422


async def test_permissions(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    event = await _event(owner)
    photographer, _ = await add_member(owner, make_client, "ph@example.com", "photographer", "Pia")
    for call in (
        photographer.get("/api/v1/guest-brand"),
        photographer.put("/api/v1/guest-brand", json={"look": _look()}),
        photographer.get(f"/api/v1/guest-brand/orders/{event['order_id']}"),
        photographer.put(f"/api/v1/guest-brand/orders/{event['order_id']}", json={"look": _look()}),
        photographer.post(
            "/api/v1/guest-brand/upload", json={"kind": "logo", "content_type": "image/png", "size_bytes": 9}
        ),
    ):
        assert (await call).status_code == 403
    # an event's look is gallery work; the studio's look is the owner's (STUDIO_MANAGE)
    manager, _ = await add_member(owner, make_client, "mgr@example.com", "manager", "Mo")
    assert (await manager.put("/api/v1/guest-brand", json={"look": _look()})).status_code == 200
    anonymous = await make_client()
    assert (await anonymous.get("/api/v1/guest-brand")).status_code == 401
    # every change is in the audit log
    from sqlalchemy import select

    from app.database.session import session_factory
    from app.features.audit.models import AuditLog

    async with session_factory()() as db:
        actions = (
            await db.scalars(select(AuditLog.action).where(AuditLog.action.like("guest_brand.%")))
        ).all()
    assert "guest_brand.updated" in actions


async def test_other_studios_cannot_read_or_change_it(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    event = await _event(owner)
    cover = (
        await owner.put(
            "/api/v1/guest-brand", json={"look": _look(), "cover_key": await _upload(owner, "cover", _jpeg())}
        )
    ).json()["cover_key"]
    rival = await owner_with_studio(make_client, "rival@example.com", "Rival Studio")
    assert (await rival.get(f"/api/v1/guest-brand/orders/{event['order_id']}")).status_code == 404
    assert (
        await rival.put(f"/api/v1/guest-brand/orders/{event['order_id']}", json={"look": _look()})
    ).status_code == 404
    assert (await rival.delete(f"/api/v1/guest-brand/orders/{event['order_id']}")).status_code == 404
    # the rival's own studio look starts empty and can't take the other studio's image
    assert (await rival.get("/api/v1/guest-brand")).json()["saved"] is False
    stolen = await rival.put("/api/v1/guest-brand", json={"look": _look(), "cover_key": cover})
    assert stolen.status_code == 422
    # nor an upload ticket's key from the other studio
    theirs = await _upload(owner, "logo", _jpeg((200, 200)))
    assert (
        await rival.put("/api/v1/guest-brand", json={"look": _look(), "logo_key": theirs})
    ).status_code == 422


async def test_white_label_follows_the_plan(make_client: ClientFactory) -> None:
    from app.database.session import session_factory
    from app.features.subscriptions.models import Plan

    owner = await owner_with_studio(make_client)
    event = await _event(owner)
    await owner.put("/api/v1/guest-brand", json={"look": _look()})
    out = (await owner.get("/api/v1/guest-brand")).json()
    assert out["white_label"] is False and out["white_label_allowed"] is True
    guest = await make_client()
    assert (await guest.get(f"/api/v1/guest/{event['guest_code']}")).json()["white_label"] is False
    assert (await owner.patch("/api/v1/studios/current", json={"white_label": True})).status_code == 200
    # Saved during the trial, but trials always carry the Studio Slate credit...
    assert (await guest.get(f"/api/v1/guest/{event['guest_code']}")).json()["white_label"] is False
    # ...until a paid plan that includes white label is active.
    from tests.helpers import make_paying

    await make_paying((await owner.get("/api/v1/studios/current")).json()["id"])
    assert (await guest.get(f"/api/v1/guest/{event['guest_code']}")).json()["white_label"] is True

    await owner.patch("/api/v1/studios/current", json={"white_label": False})
    # plans are seeded catalogue rows kept between tests: put them back afterwards
    async with session_factory()() as db:
        before = dict((await db.execute(select(Plan.id, Plan.white_label))).tuples().all())
        await db.execute(update(Plan).values(white_label=False))
        await db.commit()
    try:
        out = (await owner.get("/api/v1/guest-brand")).json()
        assert out["white_label_allowed"] is False
        refused = await owner.patch("/api/v1/studios/current", json={"white_label": True})
        assert refused.status_code == 403
        assert (await guest.get(f"/api/v1/guest/{event['guest_code']}")).json()["white_label"] is False
    finally:
        async with session_factory()() as db:
            for plan_id, allowed in before.items():
                await db.execute(update(Plan).where(Plan.id == plan_id).values(white_label=allowed))
            await db.commit()


async def test_bad_look_values_are_refused(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    for change in (
        {"accent": "red"},
        {"accent": "#12345"},
        {"heading_font": "comic_sans"},
        {"overlay": 5},
        {"focal_x": 120},
        {"template": "elsewhere"},
        {"welcome": "x" * 201},
    ):
        response = await owner.put("/api/v1/guest-brand", json={"look": _look(**change)})
        assert response.status_code == 422, change


def test_saved_looks_survive_removed_options() -> None:
    from app.features.guest_brand.service import load_look

    look = load_look({"heading_font": "gone", "accent": "#123456", "grid": "masonry", "stray": 1})
    assert look.heading_font == "cormorant" and look.accent == "#123456" and look.grid == "masonry"
