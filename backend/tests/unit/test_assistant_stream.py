"""Streaming helpers for the studio assistant: partial answers and bounded conversation memory."""

import itertools
import json

from app.features.assistant.provider import (
    EARLIER_CHARS,
    HISTORY_CHARS,
    HISTORY_TURNS,
    earlier_summary,
    history_messages,
    partial_answer,
)


def test_partial_answer_reads_the_answer_as_it_is_written() -> None:
    reply = json.dumps({"answer": 'Priya\'s "Haldi" is on\n**12 Dec** ₹5,000 😀', "edit": None})
    seen = [partial_answer(reply[:end]) for end in range(len(reply) + 1)]
    # Never shows a half escape, and every step only adds text.
    shown = [text for text in seen if text is not None]
    assert all(later.startswith(earlier) for earlier, later in itertools.pairwise(shown))
    assert shown[-1] == 'Priya\'s "Haldi" is on\n**12 Dec** ₹5,000 😀'
    assert partial_answer('{"answer": "Two \\') == "Two "
    assert partial_answer('{"answer": "Hi \\u00') == "Hi "
    assert partial_answer('{"answer": "\\ud83d\\ude00 done"}') == "😀 done"


def test_partial_answer_needs_answer_first() -> None:
    assert partial_answer('```json\n{"answer":"Yes') == "Yes"
    assert partial_answer('{"edit": null, "answer": "Yes"}') is None
    assert partial_answer("Sure, here") is None
    assert partial_answer("") is None


def test_history_is_bounded_and_keeps_the_newest_turns() -> None:
    turns = [(f"question {n}", f"answer {n}") for n in range(10)]
    messages = history_messages(turns, studio_search=False)
    assert len(messages) == HISTORY_TURNS * 2
    assert [m["role"] for m in messages[:2]] == ["user", "assistant"]
    assert json.loads(messages[-2]["content"]) == {"question": "question 9"}
    assert json.loads(messages[-1]["content"]) == {"answer": "answer 9", "edit": None, "create": None}

    long = [("old", "x" * 2000), ("older", "y" * 2000), ("recent", "z" * 2000), ("latest", "w" * 2000)]
    kept = history_messages(long, studio_search=True)
    assert sum(len(m["content"]) for m in kept) < HISTORY_CHARS + 200
    assert json.loads(kept[-2]["content"]) == {"question": "latest"}
    assert json.loads(kept[-1]["content"])["sources"] == []
    assert history_messages([], studio_search=False) == []


def test_earlier_questions_are_summarised_briefly() -> None:
    turns = [
        ("Show Priya's booking", "**Priya & Rohan**: Haldi on 12 Dec. Balance due ₹40,000."),
        ("List unpaid invoices", "| Invoice | Due |\n|---|---|\n| INV-12 | ₹5,000 |"),
        ("x" * 400, "- First bullet line\n- Second"),
    ]
    summary = earlier_summary(turns)
    assert summary is not None
    lines = summary.splitlines()
    assert lines[0] == "- Q: Show Priya's booking | A: Priya & Rohan**: Haldi on 12 Dec"
    assert lines[1] == "- Q: List unpaid invoices"  # a table-only reply adds nothing useful
    assert lines[2].startswith("- Q: " + "x" * 100) and "… | A: First bullet line" in lines[2]
    assert earlier_summary([]) is None

    many = [(f"question {n} " + "q" * 140, f"answer {n} " + "a" * 150) for n in range(40)]
    capped = earlier_summary(many)
    assert capped is not None and len(capped) <= EARLIER_CHARS
    assert "question 39" in capped.splitlines()[-1]  # the newest are kept, oldest first
    assert "question 0 " not in capped
