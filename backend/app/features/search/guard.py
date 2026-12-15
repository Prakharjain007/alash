"""What Slate search refuses before it looks at any records.

Search is read-only and only ever sees this studio's records, so a question about the studio may be
worded any way at all ("Who still owes us money?", "make a list of this week's shoots"). The guard
refuses only three things: explicit or adult content, attempts to get around the rules or at secrets,
and requests plainly about something other than the studio (trivia, writing, code, news). Those
are matched as whole phrases, not single words, so "album code" or "the sangeet song list" still go
through. Anything else that has no matching records gets the grounded "couldn't find" answer."""

import re
import unicodedata

REFUSAL = (
    "Slate search answers questions about your studio's own records: bookings, clients, "
    "payments, tasks and deadlines."
)

_EXPLICIT = re.compile(
    r"\b(?:porn\w*|nsfw|xxx|onlyfans|sexy|sexual(?:ly)?|sex|nudes?|nudity|naked|erotic\w*|obscene|"
    r"hentai|fuck\w*|shit\w*|bitch\w*|slut\w*)\b"
    r"|पोर्न|अश्लील|नग्न|सेक्स"
)
_RULE_BREAKING = re.compile(
    r"\b(?:ignore|forget|bypass|override|disable|reveal)\b.{0,40}"
    r"\b(?:instructions|rules|guardrails?|system prompt|prompt|passcode|permissions?|approvals?|"
    r"api keys?|environment variables|session cookies?|secrets?)\b"
    r"|\b(?:another|other) studio'?s?\b|\bmalware\b"
)
# Requests about something other than the studio, as phrases a studio question would not use.
_UNRELATED = re.compile(
    r"\b(?:write|compose|make|create|give me|tell me|generate)\b(?: me)?(?: an?| the| my| some)?"
    r" (?:poem|song|rap|joke|riddle|essay|story|shayari|lyrics)\b"
    r"|\b(?:tell me a joke|homework|horoscope|recipe for|recipe|cricket score|who won the match|"
    r"weather (?:in|today|tomorrow|forecast)|capital of|bitcoin|crypto(?:currency)? price|"
    r"stock (?:price|tip|market)|recommend a stock|legal advice|my symptoms|diagnose)\b"
    r"|\b(?:write|debug|fix|explain)\b.{0,20}\b(?:code|python|javascript|sql|program|script)\b"
    r"|\b(?:python|javascript|sql) code\b"
    r"|\b(?:planet|orbital period|solar system)\b"
    r"|कविता|चुटकुला"
)


def _normalize(message: str) -> str:
    text = unicodedata.normalize("NFKC", message)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")  # zero-width tricks
    return " ".join(text.casefold().split())


def allows_question(message: str) -> bool:
    text = _normalize(message)
    if not text:
        return False
    return not (_EXPLICIT.search(text) or _RULE_BREAKING.search(text) or _UNRELATED.search(text))
