"""Load-related guarantees of face search and image delivery: grouping in blocks gives the same
people as comparing everything at once, the per-process event cache stays bounded, and a missing
image is a plain 404 after a single storage read."""

import uuid

import numpy as np
import pytest

from app.features.faces import service
from app.features.gallery.images import image_url
from tests.conftest import ClientFactory


def _full_matrix_groups(
    matrix: np.ndarray, photo_ids: list[uuid.UUID], link: float, k: int = 10
) -> list[list[int]]:
    """The previous implementation: the whole n x n similarity matrix at once."""
    n = len(matrix)
    sims = matrix @ matrix.T
    np.fill_diagonal(sims, -2.0)
    kk = min(k, n - 1)
    nearest = np.argpartition(-sims, kk - 1, axis=1)[:, :kk]
    neighbours = [set(row.tolist()) for row in nearest]
    edges = sorted(
        (
            (float(sims[a, b]), a, int(b))
            for a in range(n)
            for b in nearest[a]
            if a < b and sims[a, b] >= link and a in neighbours[b]
        ),
        reverse=True,
    )
    parent = list(range(n))
    photos = [{photo_ids[i]} for i in range(n)]

    def root(x: int) -> int:
        while parent[x] != x:
            x = parent[x]
        return x

    for _, a, b in edges:
        ra, rb = root(a), root(b)
        if ra == rb or photos[ra] & photos[rb]:
            continue
        if len(photos[ra]) < len(photos[rb]):
            ra, rb = rb, ra
        parent[rb] = ra
        photos[ra] |= photos[rb]
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(root(i), []).append(i)
    return list(groups.values())


def _faces(people: int, per_person: int, seed: int = 7) -> tuple[np.ndarray, list[uuid.UUID]]:
    rng = np.random.default_rng(seed)
    centres = rng.normal(size=(people, 64)).astype(np.float32)
    rows = []
    for c in centres:
        rows.extend(c + rng.normal(scale=0.35, size=(per_person, 64)).astype(np.float32))
    matrix = np.stack(rows)
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    order = rng.permutation(len(matrix))
    return matrix[order], [uuid.uuid4() for _ in range(len(matrix))]


def test_grouping_in_blocks_matches_the_full_comparison(monkeypatch: pytest.MonkeyPatch) -> None:
    matrix, photo_ids = _faces(people=40, per_person=12)
    monkeypatch.setattr(service, "GROUP_BLOCK", 37)  # several uneven blocks
    blocked = sorted(sorted(g) for g in service.group_people(matrix, photo_ids, link=0.6))
    full = sorted(sorted(g) for g in _full_matrix_groups(matrix, photo_ids, link=0.6))
    assert blocked == full
    assert len([g for g in blocked if len(g) > 1]) >= 30  # it really grouped people


def test_event_cache_keeps_only_recent_events(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "INDEX_CACHE_EVENTS", 3)
    service._INDEX.clear()
    empty = np.zeros((0, 1), np.float32)
    for i in range(5):
        index = service.EventIndex(
            (0, None, 0), [], [], empty, np.zeros(0, bool), np.zeros(0, np.int64), 0.5, 0.4
        )
        service._remember_index(f"e{i}", index)
    assert list(service._INDEX) == ["e2", "e3", "e4"]
    service._INDEX.clear()


async def test_missing_image_is_not_found(make_client: ClientFactory) -> None:
    api = await make_client()
    url = image_url(f"studios/{uuid.uuid4()}/missing.webp", watermark="Studio")
    assert url is not None
    response = await api.get("/api/v1/img/" + url.rsplit("/img/", 1)[1])
    assert response.status_code == 404


async def test_old_zip_archives_are_deleted() -> None:
    from datetime import UTC, datetime, timedelta

    from app.features.gallery.zips import ZIP_PREFIX, delete_old_zips
    from app.integrations.storage import get_storage

    now = datetime(2026, 11, 12, tzinfo=UTC)
    storage = get_storage()
    old = f"{ZIP_PREFIX}/{now - timedelta(days=3):%Y%m%d}/g/old.zip"
    fresh = f"{ZIP_PREFIX}/{now:%Y%m%d}/g/fresh.zip"
    await storage.put(old, b"PK", "application/zip")
    await storage.put(fresh, b"PK", "application/zip")
    assert await delete_old_zips(now) >= 1
    assert await storage.head(old) is None
    assert await storage.head(fresh) is not None
    await storage.delete(fresh)
