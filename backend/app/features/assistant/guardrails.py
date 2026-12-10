"""Keeps the assistant on studio work (owner request 2026-12-11).

A small local model will happily write songs or answer anything, so clear off-topic and explicit
requests are refused here, before any model is asked. The system prompt carries the same rule for
everything these patterns miss.
"""

import re

# Sexual or explicit requests. Matched as whole words so "Sussex" or "class" never trip it.
_EXPLICIT = re.compile(
    r"\b(sex|sexy|sexual|nude|nudes|naked|porn|porno|xxx|nsfw|erotic|boobs?|horny|fetish|onlyfans|"
    r"chudai|nangi|sambhog)\b",
    re.IGNORECASE,
)

# Creative or general requests with nothing to do with running the studio.
_OFF_TOPIC = re.compile(
    r"\b(write|compose|sing|make|create|give me|tell me)\b.{0,30}\b(song|songs|lyrics|poem|poems|"
    r"poetry|rap|shayari|joke|jokes|riddle|recipe|essay|homework)\b"
    r"|\b(who won|cricket score|stock price|share price|horoscope|weather (?:in|today|tomorrow)|"
    r"capital of|prime minister|president of|bitcoin|crypto)\b",
    re.IGNORECASE,
)

EXPLICIT_REPLY = "I can't help with that. Ask me about your bookings, clients, money, crew or galleries."
OFF_TOPIC_REPLY = (
    "I only help with your studio's work in Slate: bookings, clients, quotations, payments, crew, "
    'tasks and galleries. Try asking, for example, "Which balances are overdue?"'
)


def refusal(message: str) -> str | None:
    """The reply for a request outside the assistant's scope, or None when the model may answer."""
    if _EXPLICIT.search(message):
        return EXPLICIT_REPLY
    if _OFF_TOPIC.search(message):
        return OFF_TOPIC_REPLY
    return None


SCOPE_RULE = (
    "Scope: help only with this photography studio's work in Slate (bookings, functions, clients, "
    "leads, quotations, invoices, payments, expenses, crew, team, tasks, deliverables, galleries and "
    "messages to clients). Questions about the studio's own records are always in scope, even with "
    'spelling mistakes or broken grammar ("how many cleints i have" asks for the client count): '
    "answer them from the records. Politely refuse anything else in one sentence and suggest a studio "
    "question instead: general knowledge, news, sport, maths homework, code, songs, poems, jokes, "
    "stories or other creative writing unrelated to a client message, medical, legal or financial "
    "advice, and anything sexual, explicit, hateful or violent. "
)
