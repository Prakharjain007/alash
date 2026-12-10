"""Guest face search guarantees (TF1, DPDP): one event only, selfies never kept (even on errors),
faceprints gone on expiry, and the per-event index that keeps the search fast."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pytest
from sqlalchemy import func, select

from app.database.session import session_factory
from app.features import maintenance
from app.features.faces import guests, service
from app.features.faces.models import Face, Guest, GuestMatch
from app.features.faces.providers import DetectedFace
from app.integrations.storage import LocalStorage
from tests.conftest import Api, ClientFactory
from tests.helpers import owner_with_studio
from tests.integration.test_faces import RED, WHITE, _event, quad


async def _count(model: Any) -> int:
    async with session_factory()() as db:
        return int(await db.scalar(select(func.count()).select_from(model)) or 0)


async def _search(guest: Api, code: str, selfie: bytes, liveness: str = "passed") -> Any:
    return await guest.post(
        f"/api/v1/guest/{code}/match",
        data={"liveness": liveness},
        files={"selfie_front": ("s.jpg", selfie, "image/jpeg")},
    )


async def test_search_never_crosses_events(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    first, first_photos = await _event(owner)
    other_studio = await owner_with_studio(make_client, email="o2@example.com", studio="Other")
    second, second_photos = await _event(other_studio)  # the same faces in another event
    guest = await make_client()
    code = first["guest_code"]
    await guest.post(f"/api/v1/guest/{code}/consent", json={"accept": True})
    assert (await _search(guest, code, quad(RED))).json()["found"] == 3

    results = (await guest.get(f"/api/v1/guest/{code}/photos")).json()
    found = {p["id"] for p in results["yours"] + results["maybe"]}
    assert found <= {p["id"] for p in first_photos.values()}
    assert not found & {p["id"] for p in second_photos.values()}

    # Confirming another event's photo does nothing, and "find more" stays in this event.
    await guest.post(f"/api/v1/guest/{code}/confirm", json={"confirmed": [second_photos["red_alone"]["id"]]})
    await guest.post(f"/api/v1/guest/{code}/find-more")
    async with session_factory()() as db:
        matched = set(await db.scalars(select(GuestMatch.photo_id)))
    assert not {str(p) for p in matched} & {p["id"] for p in second_photos.values()}

    # This event's guest cookie isn't a guest of the other event.
    other = second["guest_code"]
    assert (await guest.get(f"/api/v1/guest/{other}/photos")).status_code == 401
    assert (await _search(guest, other, quad(RED))).status_code == 401


async def test_selfies_are_never_kept_even_when_the_search_fails(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _event(owner)
    code = gallery["guest_code"]

    async def no_writes(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("a selfie must never be written to storage")

    monkeypatch.setattr(LocalStorage, "put", no_writes)
    monkeypatch.setattr(LocalStorage, "put_file", no_writes)
    seen: list[list[bytes]] = []
    real_match = guests.match

    async def spy(db: Any, gallery: Any, guest: Any, selfies: list[bytes], liveness: str) -> Any:
        seen.append(selfies)
        assert selfies, "the endpoint passes the selfie bytes in memory"
        return await real_match(db, gallery, guest, selfies, liveness)

    monkeypatch.setattr(guests, "match", spy)
    faces = await _count(Face)
    guest = await make_client()

    # before consent, without a blink, no face in the shot, then a search that works
    assert (await _search(guest, code, quad(RED))).status_code == 401  # not started: no guest yet
    await guest.post(f"/api/v1/guest/{code}/consent", json={"accept": True})
    assert (await _search(guest, code, quad(RED), liveness="failed")).status_code == 422
    no_face = await _search(guest, code, quad(WHITE))
    assert no_face.status_code == 422 and no_face.json()["error"]["code"] == "no_face"
    assert (await _search(guest, code, quad(RED))).status_code == 200
    too_big = await _search(guest, code, b"\xff" * (6 * 1024 * 1024 + 1))
    assert too_big.status_code == 413

    assert len(seen) == 3 and all(s == [] for s in seen)  # every request's bytes were dropped
    assert await _count(Face) == faces  # the selfie never became a stored faceprint
    async with session_factory()() as db:
        stored = list(await db.scalars(select(Guest)))
    assert len(stored) == 1 and stored[0].last_match_at is not None


async def test_unpublished_expired_event_still_loses_faceprints(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _event(owner)
    guest = await make_client()
    code = gallery["guest_code"]
    await guest.post(f"/api/v1/guest/{code}/consent", json={"accept": True})
    assert (await _search(guest, code, quad(RED))).status_code == 200
    await owner.patch(f"/api/v1/galleries/orders/{gallery['order_id']}", json={"published": False})
    assert await _count(Face) > 0 and await _count(Guest) == 1

    assert await maintenance.expire_galleries(datetime.now(UTC) + timedelta(days=800)) == 1
    assert await _count(Face) == 0 and await _count(Guest) == 0 and await _count(GuestMatch) == 0
    assert await maintenance.expire_galleries(datetime.now(UTC) + timedelta(days=800)) == 0


async def test_consent_warms_the_event_index_and_builds_run_once(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _event(owner)
    order_id = uuid.UUID(gallery["order_id"])
    service._INDEX.clear()
    guest = await make_client()
    await guest.post(f"/api/v1/guest/{gallery['guest_code']}/consent", json={"accept": True})
    warmed = service._INDEX.get(str(order_id))
    assert warmed is not None and len(warmed.face_ids) == 5  # red, red+blue, near red, green

    # Two searches arriving together load the event once.
    service._INDEX.clear()
    builds = 0
    real_build = service._build_index

    async def counting(*args: Any, **kwargs: Any) -> service.EventIndex:
        nonlocal builds
        builds += 1
        await asyncio.sleep(0.05)
        return await real_build(*args, **kwargs)

    monkeypatch.setattr(service, "_build_index", counting)

    async def load() -> service.EventIndex:
        async with session_factory()() as db:
            return await service.event_index(db, order_id)

    first, second = await asyncio.gather(load(), load())
    assert builds == 1 and first is second
    assert not service._BUILDING
    service._INDEX.clear()


def test_idle_event_indexes_are_dropped() -> None:
    service._INDEX.clear()
    empty = np.zeros((0, 1), np.float32)
    for key in ("old", "recent"):
        index = service.EventIndex(
            (0, None, 0), [], [], empty, np.zeros(0, bool), np.zeros(0, np.int64), 0.5, 0.4
        )
        service._remember_index(key, index)
    service._INDEX["old"].used_at -= service.INDEX_IDLE_SECONDS + 1
    service._drop_idle_indexes()
    assert list(service._INDEX) == ["recent"]
    service._INDEX.clear()


async def test_blurred_selfie_does_not_widen_a_clear_one(monkeypatch: pytest.MonkeyPatch) -> None:
    def face(value: float, matchable: bool) -> DetectedFace:
        vector = np.zeros(4, np.float32)
        vector[int(value)] = 1.0
        return DetectedFace(box=(0, 0, 100, 100), score=0.99, embedding=vector, matchable=matchable)

    shots = {b"clear": [face(0, True)], b"blurred": [face(1, False)], b"dark": [face(2, False)]}

    async def analyze(data: bytes) -> list[DetectedFace]:
        return shots[data]

    monkeypatch.setattr(service, "analyze_off_loop", analyze)
    clear = await service.selfie_queries([b"clear", b"blurred"])
    assert len(clear) == 1 and clear[0][0] == 1.0
    weak = await service.selfie_queries([b"blurred", b"dark"])  # nothing clear: use what there is
    assert len(weak) == 2
