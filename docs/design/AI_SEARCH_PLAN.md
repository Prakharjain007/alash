# Slate AI search

1. Keep destination shortcuts and record lookup fast. Send entered questions to a separate read-only endpoint. Evaluate destination, lookup, factual, calculation and insufficient-evidence queries independently.
2. Use capability-filtered retrieval and source links. Index allowlisted fields by studio and entity, with current permission and assignment filters applied before retrieval. Exclude credentials, tokens and biometric data. Recheck live permissions and record existence before generation.
3. Add a PostgreSQL search projection with GIN full text and pgvector cosine similarity. Store model version and content hash, batch embeddings, and converge on writes and deletes with a retryable backfill. Start with exact vector ranking within eligible records. Evaluate filtered HNSW only when corpus size and measurements justify it. Fuse full-text and vector ranks with reciprocal rank fusion, then evaluate reranking on a held-out query set.
4. Resolve supported calculations via typed SQL over live rows, with explicit date range, statuses and currency. Supply the results and definitions to the answer engine. Return uncertainty if the metric, period or evidence is ambiguous.
5. Verify citation targets and scope; test mixed intents, aliases, no matches, search-provider failure, tenant isolation, and restricted finance. Run Chromium interaction checks and measure retrieval quality, answer correctness and latency before production rollout.

## References

- [pgvector search, filtering and hybrid retrieval](https://github.com/pgvector/pgvector)
- [PostgreSQL text search parsing and ranking](https://www.postgresql.org/docs/current/textsearch-controls.html)
- [Reciprocal rank fusion](https://learn.microsoft.com/en-us/azure/search/hybrid-search-ranking)
- [Ollama batch embeddings](https://docs.ollama.com/api/embed)

## Activation and evaluation

Deploy PostgreSQL 18 with pgvector available before applying the migration. The Compose service uses the pgvector image. Set SEARCH_EMBEDDING_URL on the API and worker to the studio deployment's Ollama endpoint, install bge-m3 there, and configure the existing assistant provider for natural-language generation. Run the bounded bootstrap with uv run python -m scripts.backfill_search_vectors from backend. Hourly maintenance catches up missing or changed vectors and removes obsolete rows. Lexical retrieval and exact SQL answers continue during embedding outages or before backfill. If Ollama serves both generation and embeddings on one GPU, measure cold-start latency and available accelerator memory.

The indexed corpus uses selected fields for clients, bookings, event functions, tasks, leads, invoices, quotations, terms, galleries, public studio profiles, crew, studio settings, and Drive storage. Keep secrets and media data outside the projection. Billing sources honor the live session unlock. Studio scope and assignment restrictions apply to both branches. The current ranker fuses lexical and cosine candidates and adjusts the fused score using query category and title overlap.

The local test matrix covers navigation, direct record lookup, grounded answers, source-link clicks, unsupported requests, billing unlock, count and cash flow calculations, tenant isolation, and stale embedding exclusion. The lexical branch uses GIN-indexed PostgreSQL lexemes for cached records and ranks live rows that have yet to be indexed. Benchmark recall and latency on a representative studio corpus before switching exact cosine to ANN.
