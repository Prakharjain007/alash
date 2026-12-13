"""Permission-scoped hybrid retrieval and a retryable batch embedding cache."""

import math
import unicodedata
from collections.abc import Sequence
from typing import Any, cast

import httpx
import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ConflictError
from app.core.permissions import Capability
from app.features.studios.dependencies import StudioContext

log = structlog.get_logger(__name__)
MODEL = "bge-m3"
DIMENSIONS = 1024
CANDIDATES = 24
CONTEXT_LIMIT = 8
_STOP = set(
    [
        "a",
        "an",
        "and",
        "are",
        "about",
        "at",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "give",
        "had",
        "has",
        "have",
        "how",
        "i",
        "in",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "please",
        "show",
        "tell",
        "the",
        "their",
        "this",
        "to",
        "us",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "whose",
        "will",
        "with",
        "would",
        "you",
        "your",
        "studio",
        "slate",
        "details",
        "information",
    ]
)
_TYPES = {
    "client": "clients",
    "customer": "clients",
    "booking": "bookings",
    "wedding": "bookings",
    "event": "bookings",
    "shoot": "bookings",
    "venue": "bookings",
    "calendar": "bookings",
    "lead": "leads",
    "enquiry": "leads",
    "task": "tasks",
    "deadline": "tasks",
    "invoice": "invoices",
    "quotation": "quotations",
    "quote": "quotations",
    "gallery": "galleries",
    "album": "galleries",
    "terms": "terms",
    "portfolio": "profile",
    "crew": "crew",
    "drive": "drive",
    "storage": "drive",
    "settings": "settings",
}
# SQL statements interpolate only this static ACL; request values are bound separately.
_SCOPE = """
    d.studio_id = :studio AND (
        d.kind = ANY(CAST(:kinds AS text[]))
        OR (d.kind = 'bookings' AND :assigned AND (
            EXISTS (
                SELECT 1 FROM order_editors oe WHERE oe.studio_id = d.studio_id
                    AND oe.order_id = d.order_id AND oe.membership_id = :member
            ) OR EXISTS (
                SELECT 1 FROM function_staff fs JOIN event_functions ef
                    ON ef.id = fs.function_id AND ef.studio_id = fs.studio_id
                WHERE fs.studio_id = d.studio_id AND ef.order_id = d.order_id
                    AND fs.membership_id = :member AND (d.id = d.order_id OR fs.function_id = d.id)
            )
        ))
    )
"""


def words(value: str) -> list[str]:
    value = unicodedata.normalize("NFKC", value).casefold()
    safe = "".join(c if c.isalnum() or unicodedata.category(c).startswith("M") else " " for c in value)
    return list(dict.fromkeys(word for word in safe.split() if word not in _STOP and len(word) <= 64))


async def embeddings(inputs: list[str]) -> list[list[float]] | None:
    url = get_settings().search_embedding_url
    if not url:
        return None
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False, trust_env=False) as client:
            result = await client.post(
                f"{str(url).rstrip('/')}/api/embed",
                json={"model": MODEL, "input": inputs, "truncate": False, "keep_alive": "5m"},
            )
            result.raise_for_status()
            vectors = result.json()["embeddings"]
        if len(vectors) != len(inputs) or any(
            len(vector) != DIMENSIONS
            or not all(isinstance(value, (float, int)) and math.isfinite(value) for value in vector)
            or not any(vector)
            for vector in vectors
        ):
            raise ValueError("invalid embedding dimensions or values")
        return cast(list[list[float]], vectors)
    except httpx.HTTPError, ValueError, KeyError, TypeError:
        log.warning("search_embeddings_unavailable")
        return None


async def vectors_ready(db: AsyncSession) -> bool:
    return bool(await db.scalar(text("SELECT to_regclass('search_vectors') IS NOT NULL")))


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(map(str, vector)) + "]"


def rerank(
    lexical: Sequence[dict[str, Any]], semantic: Sequence[dict[str, Any]], terms: list[str]
) -> list[dict[str, Any]]:
    candidates: dict[tuple[str, Any], tuple[dict[str, Any], float]] = {}
    for rows in (lexical, semantic):
        for rank, row in enumerate(rows, start=1):
            key = row["kind"], row["id"]
            _, previous_score = candidates.get(key, (row, 0.0))
            candidates[key] = row, previous_score + 1 / (60 + rank)
    query_words = set(terms)
    kinds = requested_kinds(terms)

    def score(item: tuple[dict[str, Any], float]) -> float:
        row, rrf = item
        title_words = set(words(row["title"]))
        overlap = len(title_words & query_words) / max(len(query_words), 1)
        return rrf + 0.012 * overlap + 0.006 * (row["kind"] in kinds)

    return [row for row, _ in sorted(candidates.values(), key=score, reverse=True)[:CONTEXT_LIMIT]]


def requested_kinds(terms: list[str]) -> set[str]:
    return {kind for term in terms if (kind := _TYPES.get(term, _TYPES.get(term.rstrip("s"))))}


async def retrieve(
    db: AsyncSession, ctx: StudioContext, question: str, *, show_billing: bool
) -> list[dict[str, Any]]:
    kinds: list[str] = []
    if ctx.can(Capability.CLIENTS_READ):
        kinds.extend(("clients", "tasks", "leads"))
    if ctx.can(Capability.BOOKINGS_READ_ALL):
        kinds.append("bookings")
    if ctx.can(Capability.MEDIA_MANAGE):
        kinds.extend(("galleries", "drive"))
    if ctx.can(Capability.CREW_READ):
        kinds.append("crew")
    if ctx.can(Capability.STUDIO_MANAGE):
        kinds.extend(("profile", "settings"))
    if show_billing:
        kinds.extend(("invoices", "quotations", "terms"))
    terms = words(question)[:16]
    if not terms:
        return []
    query_vectors = None
    has_vectors = await vectors_ready(db)
    if get_settings().search_embedding_url and has_vectors:
        indexed = await db.scalar(
            text("SELECT EXISTS (SELECT 1 FROM search_vectors WHERE studio_id = :studio AND model = :model)"),
            {"studio": ctx.studio_id, "model": MODEL},
        )
        if indexed:
            await db.commit()
            query_vectors = await embeddings([question])
    args = {
        "studio": ctx.studio_id,
        "member": ctx.membership.id,
        "kinds": kinds,
        "assigned": ctx.can(Capability.BOOKINGS_READ_ASSIGNED),
        "query": " | ".join(terms),
        "limit": CANDIDATES,
    }
    # The live branch keeps new and edited records immediately searchable between indexing runs.
    live = f"""
        SELECT d.id, d.kind, d.title, d.body, d.href, to_tsvector('simple', d.body) AS document
        FROM search_documents d WHERE {_SCOPE}
    """  # noqa: S608
    if has_vectors:
        cached = f"""
            SELECT d.id, d.kind, d.title, d.body, d.href, v.lexemes AS document
            FROM search_vectors v JOIN search_documents d USING (studio_id, kind, id)
            WHERE {_SCOPE} AND v.model = :model AND v.content_hash = md5(d.body)
        """  # noqa: S608
        live += """
            AND NOT EXISTS (
                SELECT 1 FROM search_vectors v
                WHERE v.studio_id = d.studio_id AND v.kind = d.kind AND v.id = d.id
                    AND v.model = :model AND v.content_hash = md5(d.body)
            )
        """
        live += " UNION ALL " + cached
    lexical = (
        await db.execute(
            text(
                f"""
        SELECT id, kind, title, body, href FROM ({live}) docs
        CROSS JOIN LATERAL (SELECT to_tsquery('simple', :query) AS q) search
        WHERE docs.document @@ search.q
        ORDER BY ts_rank_cd(docs.document, search.q) DESC, kind, id LIMIT :limit
        """  # noqa: S608
            ),
            {**args, "model": MODEL},
        )
    ).mappings()
    lexical_rows = [dict(row) for row in lexical]
    semantic_rows: list[dict[str, Any]] = []
    if query_vectors:
        semantic = (
            await db.execute(
                text(
                    f"""
            SELECT d.id, d.kind, d.title, d.body, d.href
            FROM search_documents d JOIN search_vectors v USING (studio_id, kind, id)
            WHERE {_SCOPE} AND v.model = :model AND v.content_hash = md5(d.body)
                AND (v.embedding <=> CAST(:vector AS vector)) <= 0.60
            ORDER BY v.embedding <=> CAST(:vector AS vector), d.kind, d.id LIMIT :limit
        """  # noqa: S608
                ),
                {**args, "model": MODEL, "vector": vector_literal(query_vectors[0])},
            )
        ).mappings()
        semantic_rows = [dict(row) for row in semantic]
    return rerank(lexical_rows, semantic_rows, terms)


async def refresh_vectors(db: AsyncSession, *, limit: int = 64) -> int:
    if not get_settings().search_embedding_url or not await vectors_ready(db):
        return 0
    await db.execute(
        text("""
        DELETE FROM search_vectors v WHERE model <> :model OR NOT EXISTS (
            SELECT 1 FROM search_documents d WHERE d.studio_id = v.studio_id AND d.kind = v.kind
                AND d.id = v.id AND md5(d.body) = v.content_hash
        )
    """),
        {"model": MODEL},
    )
    batch = (
        (
            await db.execute(
                text("""
        SELECT d.studio_id, d.kind, d.id, d.body, md5(d.body) AS content_hash
        FROM search_documents d
        WHERE NOT EXISTS (
            SELECT 1 FROM search_vectors v WHERE v.studio_id = d.studio_id AND v.kind = d.kind
                AND v.id = d.id AND v.model = :model AND v.content_hash = md5(d.body)
        )
        ORDER BY d.studio_id, d.kind, d.id LIMIT :limit
    """),
                {"model": MODEL, "limit": limit},
            )
        )
        .mappings()
        .all()
    )
    await db.commit()
    if not batch:
        return 0
    if not (vectors := await embeddings([row["body"] for row in batch])):
        raise ConflictError("Search indexing could not reach a compatible embedding model.")
    await db.execute(
        text("""
        INSERT INTO search_vectors (studio_id, kind, id, model, content_hash, embedding, lexemes)
        SELECT :studio_id, :kind, :id, :model, :content_hash, CAST(:embedding AS vector),
            to_tsvector('simple', d.body)
        FROM search_documents d
        WHERE d.studio_id = :studio_id AND d.kind = :kind
            AND d.id = :id AND md5(d.body) = :content_hash
        ON CONFLICT (studio_id, kind, id, model) DO UPDATE
        SET content_hash = EXCLUDED.content_hash, embedding = EXCLUDED.embedding, lexemes = EXCLUDED.lexemes
    """),
        [
            {**dict(row), "model": MODEL, "embedding": vector_literal(vector)}
            for row, vector in zip(batch, vectors, strict=True)
        ],
    )
    await db.commit()
    return len(batch)
