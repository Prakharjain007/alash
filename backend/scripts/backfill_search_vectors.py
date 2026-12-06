"""Backfill Slate's allowlisted pgvector search documents in bounded batches."""

import argparse
import asyncio

from app.core.config import get_settings
from app.database.session import dispose_engine, init_engine, session_factory
from app.features.search.retrieval import refresh_vectors, vectors_ready


async def backfill(max_batches: int) -> None:
    settings = get_settings()
    init_engine(settings)
    try:
        async with session_factory()() as db:
            if not get_settings().search_embedding_url or not await vectors_ready(db):
                raise SystemExit(
                    "Configure SEARCH_EMBEDDING_URL and migrate a PostgreSQL server with pgvector."
                )
            count = 0
            for _ in range(max_batches):
                indexed = await refresh_vectors(db)
                count += indexed
                if indexed < 64:
                    break
            print(f"Indexed {count} search documents.")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-batches", type=int, default=100)
    asyncio.run(backfill(parser.parse_args().max_batches))
