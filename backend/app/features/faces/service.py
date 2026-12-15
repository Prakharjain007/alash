"""Face detection, event-scoped search, people clusters, and guest selfie matching.

Privacy rules (CLAUDE.md, PRD N): guests consent before any selfie; selfies are processed in
memory and never stored; searches never cross events; faceprints and guest data are deleted
when the gallery expires or the booking is deleted (FK cascades).
"""

import asyncio
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import numpy as np
import structlog
from sqlalchemy import Select, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import UnprocessableError
from app.database.session import session_factory
from app.features.faces.models import Face, Guest, GuestMatch, Person
from app.features.faces.providers import DetectedFace, FaceEngine, decode, get_engine
from app.features.media.models import Folder, Photo, PhotoStatus
from app.integrations.storage import get_storage
from app.jobs.queue import enqueue

log = structlog.get_logger(__name__)
GUEST_PHOTO_FILTER = (
    Folder.hidden.is_(False),
    Photo.status == PhotoStatus.READY,
    Photo.display_key.is_not(None),
)


def _now() -> datetime:
    return datetime.now(UTC)


def _pack(vector: np.ndarray) -> bytes:
    return vector.astype(np.float16).tobytes()


def _unpack(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float16).astype(np.float32)


# The detector keeps per-call state (its input size), so one analysis runs at a time per process.
# It runs on a worker thread so the event loop keeps answering other requests meanwhile; ONNX
# Runtime and OpenCV release the GIL and use every core inside one analysis.
_ANALYZE_LOCK = threading.Lock()


def _analyze_locked(engine: FaceEngine, image: np.ndarray) -> list[DetectedFace]:
    with _ANALYZE_LOCK:
        return engine.analyze(image)


async def analyze_off_loop(data: bytes) -> list[DetectedFace] | None:
    """Faces in an encoded image, or None if it can't be decoded. Never blocks the event loop."""

    def run() -> list[DetectedFace] | None:
        image = decode(data)
        if image is None:
            return None
        with _ANALYZE_LOCK:
            return get_engine().analyze_selfie(image)

    return await asyncio.to_thread(run)


# --- detection (background job) -------------------------------------------------------------


# How long a face scan waits for an unreachable Drive before it uses the 2048 px copy instead.
DRIVE_WAIT = timedelta(days=7)


def _may_wait_for_drive(photo: Photo) -> bool:
    return photo.created_at is None or datetime.now(UTC) - photo.created_at < DRIVE_WAIT


async def _drive_wait_alert(db: AsyncSession, photo: Photo) -> None:
    from app.features.notifications.service import alert_once

    await alert_once(
        db,
        photo.studio_id,
        "faces_waiting",
        "Face search is waiting for Google Drive",
        "Some photos' originals couldn't be read from Google Drive, so their faces aren't searchable yet. "
        "Check Drive in Settings; we try again every hour.",
        link="/settings/drive",
    )


async def retry_waiting_faces(limit: int = 500) -> int:
    """Hourly: face scans that were waiting for Drive go back on the queue."""
    async with session_factory()() as db:
        ids = list(await db.scalars(select(Photo.id).where(Photo.faces_status == "waiting").limit(limit)))
        if ids:
            await db.execute(update(Photo).where(Photo.id.in_(ids)).values(faces_status="pending"))
            await db.commit()
    for pid in ids:
        await enqueue("faces.detect_photo", lock=f"faces:{pid}", photo_id=str(pid))
    return len(ids)


async def detect_photo(photo_id: str) -> None:
    """Reads the ORIGINAL (small back-row faces are lost in web copies), stores faceprints."""
    from app.features.media.drive import download_original

    engine = get_engine()
    storage = get_storage()
    async with session_factory()() as db:
        photo = await db.scalar(select(Photo).where(Photo.id == uuid.UUID(photo_id)).with_for_update())
        if photo is None or photo.faces_status in (
            "done",
            "skipped",
        ):  # "off" is re-run when AI turns on
            return
        # Full-resolution original from the studio's Drive. At 2048 px a back-row face is ~12 px
        # (missed); on the 24 MP original it is ~35 px, which FaceFinder's native tiles find.
        image = None
        if (data := await download_original(db, photo)) is not None:
            image = await asyncio.to_thread(decode, data)
        if image is None and photo.drive_file_id and _may_wait_for_drive(photo):
            # Drive is down or its login broke: wait for it (maintenance retries) rather than
            # settle for the 2048 px copy and miss the back rows for good.
            photo.faces_status = "waiting"
            await _drive_wait_alert(db, photo)
            await db.commit()
            return
        if image is None and photo.display_key:
            log.warning("faces_on_display_copy", photo_id=photo_id)  # last resort: back rows may be missed
            image = await asyncio.to_thread(decode, await storage.get(photo.display_key))
        if image is None:
            photo.faces_status = "failed"
            await db.commit()
            return
        height, width = image.shape[:2]
        await db.execute(delete(Face).where(Face.photo_id == photo.id))
        found = await asyncio.to_thread(_analyze_locked, engine, image)
        for face in found:
            x, y, w, h = face.box
            db.add(
                Face(
                    studio_id=photo.studio_id,
                    order_id=photo.order_id,
                    photo_id=photo.id,
                    box=[x / width, y / height, w / width, h / height],
                    score=face.score,
                    quality=face.quality,
                    matchable=face.matchable,
                    embedding=_pack(face.embedding),
                    model=engine.name,
                )
            )
        photo.faces_status = "done"
        await db.commit()
    _INDEX.pop(str(photo.order_id), None)


# --- event index ----------------------------------------------------------------------------


@dataclass
class EventIndex:
    stamp: tuple[int, datetime | None, int]
    face_ids: list[uuid.UUID]
    photo_ids: list[uuid.UUID]
    matrix: np.ndarray  # N x D, float32, rows L2-normalised
    matchable: np.ndarray  # N bools: False = may only appear under "Maybe you"
    person: np.ndarray  # N ints: people group inside the event, -1 = none
    sure: float  # this event's thresholds (calibrated, never looser than the settings)
    maybe: float
    visible_folders: tuple[uuid.UUID, ...] = ()
    used_at: float = 0.0  # time.monotonic() of the last search


# Most recently searched events, per process. Each entry is checked against the database before
# use (see the stamp in event_index), so processes never serve stale results; the bound keeps
# memory flat when many events are searched (a 20,000-face event is about 40 MB). Entries unused
# for INDEX_IDLE_SECONDS are dropped too, so faceprints of an event nobody is searching (or one
# that expired in another process) don't stay in this process's memory.
INDEX_CACHE_EVENTS = 16
INDEX_IDLE_SECONDS = 30 * 60
_INDEX: OrderedDict[str, EventIndex] = OrderedDict()
# One build per event at a time: a guest's search waits for the warm-up build (or another guest's)
# instead of loading the same faceprints twice.
_BUILDING: dict[str, asyncio.Lock] = {}


def _remember_index(key: str, index: EventIndex) -> None:
    index.used_at = time.monotonic()
    _INDEX[key] = index
    _INDEX.move_to_end(key)
    while len(_INDEX) > INDEX_CACHE_EVENTS:
        _INDEX.popitem(last=False)


def _drop_idle_indexes(now: float | None = None) -> None:
    cutoff = (time.monotonic() if now is None else now) - INDEX_IDLE_SECONDS
    for key in [k for k, index in _INDEX.items() if index.used_at < cutoff]:
        _INDEX.pop(key, None)


def _fresh(
    key: str, stamp: tuple[int, datetime | None, int], folders: tuple[uuid.UUID, ...]
) -> EventIndex | None:
    cached = _INDEX.get(key)
    if cached and cached.stamp == stamp and cached.visible_folders == folders:
        cached.used_at = time.monotonic()
        _INDEX.move_to_end(key)
        return cached
    return None


def same_photo_similarities(
    matrix: np.ndarray, photo_ids: list[uuid.UUID], boxes: np.ndarray | None = None
) -> np.ndarray:
    """Faces in the same photo are always different people: their similarities show this event's
    'different person' level for its camera, light and model.

    `boxes` (x, y, w, h as fractions of the image) drops pairs whose boxes overlap or sit within one face
    of each other: that is one face detected twice, not two people. Left in, a handful of such pairs push
    the 99.99% "sure" level near 0.95 and hide every real match (measured on a 3,865-photo wedding)."""
    by_photo: dict[uuid.UUID, list[int]] = {}
    for i, pid in enumerate(photo_ids):
        by_photo.setdefault(pid, []).append(i)
    sims = []
    for rows in by_photo.values():
        if len(rows) > 1:
            block = matrix[rows] @ matrix[rows].T
            a, b = np.triu_indices(len(rows), 1)
            values = block[a, b]
            keep = values < 0.98  # > 0.98 = the same face found twice, not two people
            if boxes is not None:
                bx = boxes[rows]
                cx, cy = bx[:, 0] + bx[:, 2] / 2, bx[:, 1] + bx[:, 3] / 2
                ix = np.minimum(bx[a, 0] + bx[a, 2], bx[b, 0] + bx[b, 2]) - np.maximum(bx[a, 0], bx[b, 0])
                iy = np.minimum(bx[a, 1] + bx[a, 3], bx[b, 1] + bx[b, 3]) - np.maximum(bx[a, 1], bx[b, 1])
                near = (np.abs(cx[a] - cx[b]) < np.minimum(bx[a, 2], bx[b, 2])) & (
                    np.abs(cy[a] - cy[b]) < np.minimum(bx[a, 3], bx[b, 3])
                )
                keep &= ~(((ix > 0) & (iy > 0)) | near)
            sims.append(values[keep])
    return np.concatenate(sims) if sims else np.zeros(0, np.float32)


def calibrate(
    matrix: np.ndarray,
    photo_ids: list[uuid.UUID],
    matchable: np.ndarray,
    boxes: np.ndarray | None = None,
    strict: bool = False,
) -> tuple[float, float]:
    """Per-event thresholds from same-photo pairs; the configured thresholds are floors.

    `strict` returns the older, tighter levels (99.99% + 0.02 / 99.9%), used to link people groups."""
    settings = get_settings()
    sure, maybe = settings.face_threshold_sure, settings.face_threshold_maybe
    if not settings.face_calibrate or len(photo_ids) == 0:
        return sure, maybe
    keep = np.flatnonzero(matchable)
    sims = same_photo_similarities(
        matrix[keep], [photo_ids[i] for i in keep], None if boxes is None else boxes[keep]
    )
    sure_q, margin, maybe_q = (
        (99.99, 0.02, 99.9)
        if strict
        else (settings.face_sure_quantile, settings.face_sure_margin, settings.face_maybe_quantile)
    )
    if len(sims) >= 20000:
        sure = max(sure, float(np.percentile(sims, sure_q)) + margin)
        maybe = max(maybe, float(np.percentile(sims, maybe_q)))
    elif len(sims) >= 2000:  # too few pairs for a fine percentile: 99.9% plus a safety margin
        p999 = float(np.percentile(sims, 99.9))
        sure, maybe = (
            max(sure, p999 + (0.06 if strict else 0.04)),
            max(maybe, float(np.percentile(sims, maybe_q))),
        )
    return sure, maybe


async def event_index(db: AsyncSession, order_id: uuid.UUID) -> EventIndex:
    """This one event's faceprints as an in-memory matrix (ADR 0012), cached per process and
    rebuilt when the event's faces or visible folders change. Never holds another event's faces."""
    _drop_idle_indexes()
    model = get_engine().name
    visible_folders = tuple(
        await db.scalars(
            select(Folder.id).where(Folder.order_id == order_id, Folder.hidden.is_(False)).order_by(Folder.id)
        )
    )
    eligible = (
        select(Face)
        .join(Photo, Photo.id == Face.photo_id)
        .where(
            Face.order_id == order_id,
            Face.model == model,
            Photo.folder_id.in_(visible_folders),
            Photo.status == PhotoStatus.READY,
            Photo.display_key.is_not(None),
        )
    )
    stamp_row = (
        await db.execute(
            eligible.with_only_columns(func.count(), func.max(Face.created_at), func.count(Face.person_id))
        )
    ).one()
    stamp = (int(stamp_row[0]), stamp_row[1], int(stamp_row[2]))
    key = str(order_id)
    if cached := _fresh(key, stamp, visible_folders):
        return cached
    lock = _BUILDING.setdefault(key, asyncio.Lock())
    try:
        async with lock:
            if cached := _fresh(key, stamp, visible_folders):  # built by another request meanwhile
                return cached
            index = await _build_index(db, eligible, stamp, visible_folders)
            _remember_index(key, index)
            return index
    finally:
        if not lock.locked() and _BUILDING.get(key) is lock:
            _BUILDING.pop(key, None)


async def _build_index(
    db: AsyncSession,
    eligible: Select[Face],
    stamp: tuple[int, datetime | None, int],
    visible_folders: tuple[uuid.UUID, ...],
) -> EventIndex:
    rows = (
        await db.execute(
            eligible.with_only_columns(
                Face.id, Face.photo_id, Face.box, Face.embedding, Face.matchable, Face.person_id
            )
        )
    ).all()
    photo_ids = [r.photo_id for r in rows]
    matchable = np.array([bool(r.matchable) for r in rows], bool)
    people = {pid: i for i, pid in enumerate(sorted({r.person_id for r in rows if r.person_id}, key=str))}
    person = np.array([people.get(r.person_id, -1) if r.person_id else -1 for r in rows], np.int64)
    blobs = [r.embedding for r in rows]
    boxes = np.array([r.box for r in rows], np.float32).reshape(-1, 4)

    def build() -> tuple[np.ndarray, float, float]:
        matrix = np.stack([_unpack(b) for b in blobs]) if blobs else np.zeros((0, 1), np.float32)
        return matrix, *calibrate(matrix, photo_ids, matchable, boxes)

    matrix, sure, maybe = await asyncio.to_thread(build)
    return EventIndex(
        stamp=stamp,
        face_ids=[r.id for r in rows],
        photo_ids=photo_ids,
        matrix=matrix,
        matchable=matchable,
        person=person,
        sure=sure,
        maybe=maybe,
        visible_folders=visible_folders,
    )


async def warm_event_index(order_id: uuid.UUID) -> None:
    """Loads an event's index while the guest is still taking their selfie (it runs after the
    consent or event-page response is sent), so the search itself only embeds and compares. The
    index lives in this API process's memory, which is why this isn't a queue job. Best effort."""
    try:
        async with session_factory()() as db:
            await event_index(db, order_id)
    except Exception:  # a cold search still works; never fail the guest's page for this
        log.warning("face_index_warm_failed", order_id=str(order_id), exc_info=True)


@dataclass
class PhotoHit:
    score: float
    face_id: uuid.UUID
    tier: str  # sure | maybe


def face_scores(index: EventIndex, queries: list[np.ndarray]) -> np.ndarray:
    """score = max(best query, averaged queries, the face's people group if it already looks like
    the guest). Several selfies cover several angles; the group finds darker / side-angle shots
    through clearer photos of the same person."""
    q = np.stack(queries)
    scores = (index.matrix @ q.T).max(axis=1)
    if len(q) > 1:
        mean = q.mean(axis=0)
        scores = np.maximum(scores, index.matrix @ (mean / (np.linalg.norm(mean) + 1e-9)))
    if get_settings().face_group_boost and (index.person >= 0).any():
        boost = np.full(len(scores), -1.0, np.float32)
        for group in np.unique(index.person[index.person >= 0]):
            members = np.flatnonzero((index.person == group) & index.matchable)
            if len(members) < 2:
                continue
            centroid = index.matrix[members].mean(axis=0)
            centroid /= np.linalg.norm(centroid) + 1e-9
            boost[index.person == group] = float((q @ centroid).max())
        boost[scores < index.maybe] = -1.0  # only promotes faces that already look like the guest
        scores = np.maximum(scores, boost)
    return np.asarray(scores)


def search(index: EventIndex, queries: list[np.ndarray]) -> dict[uuid.UUID, PhotoHit]:
    """Best hit per photo with its tier. 'sure' needs a matchable face above the sure threshold;
    small/blurry faces above it, and anything above the maybe threshold, are 'maybe'."""
    if not queries or len(index.face_ids) == 0:
        return {}
    scores = face_scores(index, queries)
    best: dict[uuid.UUID, PhotoHit] = {}
    for i, score in enumerate(scores.tolist()):
        if score < index.maybe:
            continue
        tier = "sure" if score >= index.sure and index.matchable[i] else "maybe"
        photo = index.photo_ids[i]
        current = best.get(photo)
        if current is None or (tier, score) > (current.tier, current.score):  # "sure" > "maybe"
            best[photo] = PhotoHit(score, index.face_ids[i], tier)
    return best


# --- people view ----------------------------------------------------------------------------


GROUP_BLOCK = 1024


def group_people(matrix: np.ndarray, photo_ids: list[uuid.UUID], link: float, k: int = 10) -> list[list[int]]:
    """Mutual nearest neighbours above `link`, merged strongest first; two groups never merge if
    they hold faces from the same photo (one person can't appear twice in a photo)."""
    n = len(matrix)
    if n < 2:
        return [[i] for i in range(n)]
    kk = min(k, n - 1)
    # Nearest neighbours a block of rows at a time: the full n x n similarity matrix would need
    # n^2 x 4 bytes (1.6 GB at 20,000 faces); a block of GROUP_BLOCK rows needs ~80 MB at most.
    nearest = np.empty((n, kk), np.int64)
    near_sims = np.empty((n, kk), np.float32)
    for start in range(0, n, GROUP_BLOCK):
        block = matrix[start : start + GROUP_BLOCK] @ matrix.T
        rows = np.arange(len(block))
        block[rows, start + rows] = -2.0
        idx = np.argpartition(-block, kk - 1, axis=1)[:, :kk]
        nearest[start : start + len(block)] = idx
        near_sims[start : start + len(block)] = np.take_along_axis(block, idx, axis=1)
    neighbours = [set(row.tolist()) for row in nearest]
    edges = sorted(
        (
            (float(near_sims[a, j]), a, int(b))
            for a in range(n)
            for j, b in enumerate(nearest[a])
            if a < b and near_sims[a, j] >= link and a in neighbours[b]
        ),
        reverse=True,
    )
    parent = list(range(n))
    photos = [{photo_ids[i]} for i in range(n)]

    def root(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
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


async def recluster(db: AsyncSession, order_id: uuid.UUID) -> None:
    """Groups a booking's matchable faces into people (names kept where possible)."""
    model = get_engine().name
    faces = list(
        await db.scalars(
            select(Face)
            .where(Face.order_id == order_id, Face.model == model)
            .order_by(Face.quality.desc(), Face.score.desc())
        )
    )
    old_names = {p.id: p.name for p in await db.scalars(select(Person).where(Person.order_id == order_id))}
    old_assignment = {f.id: f.person_id for f in faces}
    for face in faces:
        face.person_id = None
    await db.flush()
    await db.execute(delete(Person).where(Person.order_id == order_id))
    usable = [f for f in faces if f.matchable]
    if usable:
        blobs = [f.embedding for f in usable]
        photo_ids = [f.photo_id for f in usable]
        boxes = np.array([f.box for f in usable], np.float32).reshape(-1, 4)

        def groups() -> list[list[int]]:
            matrix = np.stack([_unpack(b) for b in blobs])
            sure, _ = calibrate(matrix, photo_ids, np.ones(len(blobs), bool), boxes, strict=True)
            return group_people(matrix, photo_ids, max(get_settings().face_group_link, sure + 0.06))

        for members in await asyncio.to_thread(groups):
            group = [usable[i] for i in sorted(members)]  # quality order: the first is the best cover
            if len({f.photo_id for f in group}) < 2:
                continue  # one-off faces don't make a person
            previous = [pid for f in group if (pid := old_assignment.get(f.id)) is not None]
            name = next((old_names.get(pid) for pid in previous if old_names.get(pid)), None)
            person = Person(
                order_id=order_id,
                name=name,
                face_count=len(group),
                photo_count=len({f.photo_id for f in group}),
                cover_face_id=group[0].id,
            )
            db.add(person)
            await db.flush()
            for face in group:
                face.person_id = person.id
    await db.commit()
    _INDEX.pop(str(order_id), None)


# Face stamp (count, newest) each event's regroup was last requested at, per process. Grouping is
# idempotent (names are kept) and the queue lock merges duplicates, so another process asking again
# is harmless.
_GROUPED: dict[str, tuple[int, datetime | None]] = {}


async def ensure_groups(db: AsyncSession, order_id: uuid.UUID) -> None:
    """Asks for a regroup of an event's people when faces were added since the last request, so
    guest search gets the group boost (dark and side-angle shots found through clearer photos of
    the same person) without the studio opening the People view first. Grouping compares every
    face with its neighbours, which takes seconds on a big wedding, so it runs as a background job;
    searches meanwhile use the current groups."""
    model = get_engine().name
    count, newest = (
        await db.execute(
            select(func.count(), func.max(Face.created_at)).where(
                Face.order_id == order_id, Face.model == model, Face.matchable.is_(True)
            )
        )
    ).one()
    stamp = (int(count), newest)
    if count < 2 or _GROUPED.get(str(order_id)) == stamp:
        return
    _GROUPED[str(order_id)] = stamp
    await enqueue("faces.regroup_event", lock=f"regroup:{order_id}", order_id=str(order_id))


async def regroup_event(order_id: str) -> None:
    """Background job: regroups one event's people. One regroup per event at a time."""
    oid = uuid.UUID(order_id)
    async with session_factory()() as db:
        locked = await db.scalar(select(func.pg_try_advisory_xact_lock(func.hashtext(f"faces:group:{oid}"))))
        if not locked:
            return  # another process is regrouping it now
        await recluster(db, oid)  # commits, which releases the lock


async def guest_photo_ids(db: AsyncSession, guest_id: uuid.UUID) -> set[uuid.UUID]:
    rows = await db.scalars(
        select(GuestMatch.photo_id).where(
            GuestMatch.guest_id == guest_id,
            GuestMatch.rejected.is_(False),
            (GuestMatch.tier == "sure") | GuestMatch.confirmed.is_(True),
        )
    )
    return set(rows)


# --- guest matching -------------------------------------------------------------------------


async def selfie_queries(selfies: list[bytes]) -> list[np.ndarray]:
    """One faceprint per selfie: its largest face. Selfies whose face passes the quality gate
    (size, sharpness, light) are used alone when there are any, so a blurred or dark second shot
    can't add strangers' photos; otherwise the weaker shots are used as they are."""
    clear: list[np.ndarray] = []
    weak: list[np.ndarray] = []
    for data in selfies:
        faces = await analyze_off_loop(data) or []
        if faces:
            largest = max(faces, key=lambda f: f.box[2] * f.box[3])
            (clear if largest.matchable else weak).append(largest.embedding)
    return clear or weak


async def match_selfies(db: AsyncSession, guest: Guest, order_id: uuid.UUID, selfies: list[bytes]) -> int:
    """Embeds 1-2 selfies (front, slight turn), searches this event, stores photo matches.
    The selfies are embedded on a worker thread while this event's index loads, so the guest waits
    for the slower of the two, not both. The selfie bytes and their embeddings are discarded when
    this function returns, whether it succeeds or fails."""
    embedding = asyncio.create_task(selfie_queries(list(selfies)))
    queries: list[np.ndarray] = []
    try:
        await ensure_groups(db, order_id)
        index = await event_index(db, order_id)
        queries = await embedding
        if not queries:
            raise UnprocessableError(
                "We couldn't see a face in the selfie. Try again in good light, facing the camera.",
                code="no_face",
            )
        return await _store_matches(db, guest, order_id, queries, index=index)
    finally:
        if not embedding.done():
            embedding.cancel()
        queries.clear()


async def _store_matches(
    db: AsyncSession,
    guest: Guest,
    order_id: uuid.UUID,
    queries: list[np.ndarray],
    expansion: bool = False,
    index: EventIndex | None = None,
) -> int:
    """Stores this search's photo matches; returns how many photos it found.

    `expansion`: the queries are the guest's own matched faces, not a selfie. Photos found this way
    only ever go to "Maybe you" (the guest confirms them), and an existing match never changes tier,
    so one wrong photo can't pull a stranger into "Your photos". Returns only the NEW photos then."""
    index = index or await event_index(db, order_id)
    results = search(index, queries)
    visible = (
        set(
            await db.scalars(
                select(Photo.id)
                .join(Folder, Folder.id == Photo.folder_id)
                .where(Photo.order_id == order_id, *GUEST_PHOTO_FILTER)
            )
        )
        if results
        else set()
    )
    existing = {
        m.photo_id: m for m in await db.scalars(select(GuestMatch).where(GuestMatch.guest_id == guest.id))
    }
    count = 0
    for photo_id, hit in sorted(results.items(), key=lambda kv: -kv[1].score):
        if photo_id not in visible:
            continue
        match = existing.get(photo_id)
        if match is None:
            tier = "maybe" if expansion else hit.tier
            db.add(
                GuestMatch(
                    guest_id=guest.id, photo_id=photo_id, face_id=hit.face_id, tier=tier, score=hit.score
                )
            )
            count += 1
        elif not expansion:
            if hit.score > match.score:
                match.score, match.face_id = hit.score, hit.face_id
                if hit.tier == "sure":
                    match.tier = "sure"
            count += 1
    guest.last_match_at = _now()
    await db.commit()
    return count


FIND_MORE_PER_FOLDER = 3  # spread over the event's folders (functions): varied looks find varied photos
FIND_MORE_MAX = 30


def spread_queries(rows: list[tuple[uuid.UUID, float]], per_group: int, limit: int) -> list[int]:
    """Indexes of up to `per_group` rows per group, spread from the highest to the lowest score
    (not just the clearest faces: a veiled or side-on match finds other veiled or side-on photos)."""
    groups: dict[uuid.UUID, list[int]] = {}
    for i, (group, _) in enumerate(rows):
        groups.setdefault(group, []).append(i)
    picked: list[int] = []
    for members in groups.values():
        members.sort(key=lambda i: -rows[i][1])
        if len(members) <= per_group:
            picked += members
        else:
            step = (len(members) - 1) / (per_group - 1) if per_group > 1 else 0
            picked += [members[round(k * step)] for k in range(per_group)]
    picked.sort(key=lambda i: -rows[i][1])
    return picked[:limit]


async def find_more(db: AsyncSession, guest: Guest, order_id: uuid.UUID) -> int:
    """'Find more of my photos': the guest's own sure and confirmed photos become extra searches
    (their faceprints already exist for this event; no selfie is involved). New finds go to
    'Maybe you' only. Returns how many new photos were found."""
    rows = (
        await db.execute(
            select(Face.embedding, Photo.folder_id, GuestMatch.score)
            .join(Face, Face.id == GuestMatch.face_id)
            .join(Photo, Photo.id == GuestMatch.photo_id)
            .join(Folder, Folder.id == Photo.folder_id)
            .where(
                GuestMatch.guest_id == guest.id,
                GuestMatch.rejected.is_(False),
                (GuestMatch.tier == "sure") | GuestMatch.confirmed.is_(True),
                Face.order_id == order_id,
                *GUEST_PHOTO_FILTER,
            )
        )
    ).all()
    if not rows:
        raise UnprocessableError(
            "Find a few of your photos first, then we can look for more.", code="nothing_to_expand"
        )
    chosen = spread_queries(
        [(r.folder_id, float(r.score)) for r in rows], FIND_MORE_PER_FOLDER, FIND_MORE_MAX
    )
    queries = [_unpack(rows[i].embedding) for i in chosen]
    await ensure_groups(db, order_id)
    return await _store_matches(db, guest, order_id, queries, expansion=True)


async def confirm(
    db: AsyncSession,
    guest: Guest,
    order_id: uuid.UUID,
    confirmed: list[uuid.UUID],
    rejected: list[uuid.UUID],
) -> None:
    """'This is me' / 'Not me'. Confirmed photos' existing faceprints widen the search (same event)."""
    matches = {
        m.photo_id: m for m in await db.scalars(select(GuestMatch).where(GuestMatch.guest_id == guest.id))
    }
    for pid in confirmed:
        if pid in matches:
            matches[pid].confirmed, matches[pid].rejected = True, False
    for pid in rejected:
        if pid in matches:
            matches[pid].rejected, matches[pid].confirmed = True, False
    await db.flush()
    face_ids = [m.face_id for m in matches.values() if m.confirmed and m.face_id]
    if face_ids:
        blobs = await db.scalars(
            select(Face.embedding)
            .join(Photo, Photo.id == Face.photo_id)
            .join(Folder, Folder.id == Photo.folder_id)
            .where(Face.id.in_(face_ids), Face.order_id == order_id, *GUEST_PHOTO_FILTER)
        )
        queries = [_unpack(b) for b in blobs]
        await _store_matches(db, guest, order_id, queries, expansion=True)
    await db.commit()


async def purge_gallery_faces(db: AsyncSession, gallery: object) -> None:
    """Deletes faceprints, people and guests of an expired gallery (originals stay in Drive)."""
    from app.features.gallery.models import Gallery

    assert isinstance(gallery, Gallery)
    await db.execute(delete(Guest).where(Guest.gallery_id == gallery.id))
    await db.execute(delete(Face).where(Face.order_id == gallery.order_id))
    await db.execute(delete(Person).where(Person.order_id == gallery.order_id))
    _INDEX.pop(str(gallery.order_id), None)
