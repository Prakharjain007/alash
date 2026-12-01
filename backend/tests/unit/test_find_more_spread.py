import uuid

from app.features.faces.service import spread_queries


def test_spread_takes_top_middle_and_lowest_per_folder() -> None:
    a, b = uuid.uuid4(), uuid.uuid4()
    rows = [(a, s) for s in (0.9, 0.8, 0.7, 0.6, 0.5)] + [(b, 0.95)]
    picked = spread_queries(rows, per_group=3, limit=30)
    assert sorted(rows[i][1] for i in picked if rows[i][0] == a) == [0.5, 0.7, 0.9]
    assert [rows[i][1] for i in picked if rows[i][0] == b] == [0.95]
    assert rows[picked[0]][1] == 0.95  # best first


def test_spread_respects_the_limit() -> None:
    rows = [(uuid.uuid4(), 0.9) for _ in range(50)]
    assert len(spread_queries(rows, per_group=3, limit=30)) == 30
