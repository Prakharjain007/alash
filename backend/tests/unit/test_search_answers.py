"""Unit checks for intent-sensitive reranking and date-bound calculations."""

from datetime import date

from app.features.search.answers import date_range
from app.features.search.retrieval import rerank


def test_reciprocal_rank_fusion_rewards_agreement_and_title_match() -> None:
    a = {"kind": "bookings", "id": 1, "title": "Orchid reception"}
    b = {"kind": "bookings", "id": 2, "title": "Garden party"}
    c = {"kind": "clients", "id": 3, "title": "Maya Orchid"}
    assert rerank([b, a], [c, a], ["orchid", "reception"])[0] == a


def test_finance_date_range_is_inclusive_and_validated() -> None:
    today = date(2026, 1, 12)
    assert date_range("last month", today) == (date(2025, 12, 1), date(2025, 12, 31))
    assert date_range("this month", today) == (date(2026, 1, 1), today)
    assert date_range("between 2024-02-29 and 2024-03-01", today) == (date(2024, 2, 29), date(2024, 3, 1))
    assert date_range("from 2026-03-02 to 2026-03-01", today) is None
    assert date_range("from 2026-02-30 to 2026-03-01", today) is None
