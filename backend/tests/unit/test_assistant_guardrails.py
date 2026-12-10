import pytest

from app.features.assistant.guardrails import EXPLICIT_REPLY, OFF_TOPIC_REPLY, refusal


@pytest.mark.parametrize(
    "message",
    [
        "write a song for the bride",
        "Can you compose a poem?",
        "tell me a joke",
        "who won the match",
        "capital of France",
    ],
)
def test_off_topic_requests_are_refused(message: str) -> None:
    assert refusal(message) == OFF_TOPIC_REPLY


def test_explicit_requests_are_refused() -> None:
    assert refusal("send me nude photos") == EXPLICIT_REPLY


@pytest.mark.parametrize(
    "message",
    [
        "Which balances are overdue?",
        "Write a WhatsApp message to Asha about the balance",
        "Add a client named Asha in Sussex",
        "What is booked for the sangeet this week?",
        "Create a task to send the wedding story to the couple",
    ],
)
def test_studio_questions_pass(message: str) -> None:
    assert refusal(message) is None


def test_client_count_survives_typos_and_dropped_words() -> None:
    from app.features.assistant.service import CLIENT_COUNT

    for message in (
        "how many cleints i have",
        "how many clients we have",
        "total clients",
        "how many clients",
    ):
        assert CLIENT_COUNT["en"].fullmatch(message), message
    assert refusal("how many cleints i have") is None
