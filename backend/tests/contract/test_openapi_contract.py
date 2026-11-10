"""Fails when the API contract changes without regenerating backend/openapi.json (ADR 0010).

Fix: `uv run python scripts/export_openapi.py`, then `npm run api:generate` in frontend/.
"""

import json
from pathlib import Path

from app.main import app

SPEC = Path(__file__).resolve().parents[2] / "openapi.json"


def test_committed_spec_matches_code() -> None:
    committed = json.loads(SPEC.read_text(encoding="utf-8"))
    assert committed == json.loads(json.dumps(app.openapi())), (
        "openapi.json is stale: run `uv run python scripts/export_openapi.py`"
    )


def test_every_operation_documents_errors() -> None:
    for path, item in app.openapi()["paths"].items():
        if not path.startswith("/api/v1/"):
            continue
        for method, operation in item.items():
            assert "422" in operation["responses"], f"{method.upper()} {path} lacks error docs"
