# Slate Assistant release checks

Use a disposable PostgreSQL test database. The assistant integration suite recreates its schema.

```powershell
Set-Location backend
$env:TEST_DATABASE_URL = 'postgresql+asyncpg://studio@127.0.0.1:55433/slate_assistant_test'
uv run pytest -q -s tests/integration/test_assistant_enterprise.py tests/integration/test_assistant_matrix.py
```

The versioned prompt manifest is `tests/data/assistant_release_v1.json`. The suite exercises generated proposals, duplicate names, stale records, cross-studio isolation, and recovery after a lost or repeated confirmation. It verifies that drafting a command changes no business records.

To run the live sections, set `SLATE_LIVE_INTENT_TEST=1`, `ASSISTANT_PROVIDER=ollama`, and `OLLAMA_ASSISTANT_MODEL` to the locally installed model. Set `SLATE_EVAL_HINDI_WAV` and `SLATE_EVAL_HINGLISH_WAV` to mono 16 kHz PCM WAV clips asking for the studio client count. Set `SLATE_PHOTO_PYTHON` to the desktop cull environment’s Python executable to run the concurrent API benchmark alongside the actual photo-quality stage on generated frames.

The API logs `assistant_server_timing` and `assistant_browser_timing`. The server event includes SQL, model queue, and inference durations. The browser event measures sending the question through receiving the final answer. With JSON logs enabled, summarize samples by route with:

```powershell
uv run python scripts/assistant_latency.py path/to/api.jsonl
```

Deploy the assistant lifecycle migration before sending traffic to the new API. The daily maintenance worker purges expired transcripts and clears expired review payloads. Configure `ASSISTANT_HISTORY_RETENTION_DAYS` and `ASSISTANT_INFERENCE_CONCURRENCY` in the backend environment. The inference limit applies per API process.

