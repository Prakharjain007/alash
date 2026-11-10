"""Re-runs face detection for events whose faceprints came from another face model.

Faceprints from different models can't be compared, and search only reads rows of the current
model (FACE_MODEL_VERSION), so after switching models every event with face matching on must be
re-indexed. Originals are read from staging or the studio's Drive, as in normal processing.

    uv run python scripts/reindex_faces.py            # list the events that need it
    uv run python scripts/reindex_faces.py --run      # queue (or, with JOBS_EAGER, run) the jobs
"""

import asyncio
import sys
from pathlib import Path

from sqlalchemy import select, update

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.database.session import dispose_engine, init_engine, session_factory
from app.features.faces.models import Face
from app.features.faces.providers import get_engine
from app.features.media.models import Photo
from app.jobs.queue import enqueue


async def main(run: bool) -> None:
    init_engine(get_settings())
    try:
        await _reindex(run)
    finally:
        await dispose_engine()


async def _reindex(run: bool) -> None:
    model = get_engine().name
    async with session_factory()() as db:
        orders = list(await db.scalars(select(Face.order_id).where(Face.model != model).distinct()))
        print(f"current model: {model}; events with faceprints from another model: {len(orders)}")
        if not run or not orders:
            return
        photo_ids = list(
            await db.scalars(
                select(Photo.id).where(Photo.order_id.in_(orders), Photo.faces_status.in_(("done", "failed")))
            )
        )
        await db.execute(update(Photo).where(Photo.id.in_(photo_ids)).values(faces_status="pending"))
        await db.commit()
    print(f"re-indexing {len(photo_ids)} photos")

    async def queue_all() -> None:
        for done, pid in enumerate(photo_ids, 1):
            await enqueue("faces.detect_photo", lock=f"faces:{pid}", photo_id=str(pid))
            if done % 50 == 0:
                print(f"  {done}/{len(photo_ids)}")

    if get_settings().jobs_eager:
        await queue_all()
    else:
        from app.jobs.app import job_app

        async with job_app.open_async():
            await queue_all()
    print("done")


if __name__ == "__main__":
    asyncio.run(main("--run" in sys.argv))
