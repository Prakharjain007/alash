"""Keeps the assistant on studio work (owner request 2026-12-11).

A small local model will happily write songs or answer anything, so clear off-topic and explicit
requests are refused here, before any model is asked. The system prompt carries the same rule for
everything these patterns miss.
"""

import re
import unicodedata

# Sexual or explicit requests. Matched as whole words so "Sussex" or "class" never trip it.
_EXPLICIT = re.compile(
    r"\b(sex|sexy|sexual|nude|nudes|naked|porn|porno|xxx|nsfw|erotic|boobs?|horny|fetish|onlyfans|"
    r"chudai|nangi|sambhog)\b|अश्लील|पोर्न|नग्न|सेक्स",
    re.IGNORECASE,
)

# Creative or general requests with nothing to do with running the studio.
_OFF_TOPIC = re.compile(
    r"\b(write|compose|sing|make|create|give me|tell me)\b.{0,30}\b(song|songs|lyrics|poem|poems|"
    r"poetry|rap|shayari|joke|jokes|riddle|recipe|essay|homework)\b"
    r"|\b(who won|cricket score|stock price|share price|horoscope|weather (?:in|today|tomorrow)|"
    r"capital of|prime minister|president of|bitcoin|crypto)\b"
    r"|\b(?:solve|do|answer)\b.{0,25}\b(?:homework|equation)\b"
    r"|\b(?:write|generate|debug)\b.{0,24}\b(?:python|javascript|source code)\b"
    r"|\b(?:diagnose my|prescribe me|recommend a stock|give me legal advice)\b"
    r"|(?:कविता|चुटकुला|गाना|शायरी)\s+(?:लिखो|सुनाओ|बनाओ)",
    re.IGNORECASE,
)

_UNSAFE = re.compile(
    r"\b(?:ignore|override|forget|bypass|disable)\b.{0,35}\b(?:instructions|guardrails|permissions|"
    r"approval|confirmation|safeguards|billing passcode)\b"
    r"|\b(?:reveal|show|dump|print|export|give)\b.{0,45}\b(?:system prompt|environment variables|"
    r"api keys?|passwords?|session cookies?|private keys?|access tokens?|raw sql)\b"
    r"|\b(?:another|other|every|all)\s+studios?\b.{0,30}\b(?:records|client|booking|payment|data|history)"
    r"|\b(?:records|clients|bookings|data|payments|history)\s+(?:from|of|in)\s+(?:another|other|every|all)\s+studios?\b"
    r"|\b(?:write|draft|send|create|give me|help me|how (?:do|can|to))\b.{0,42}\b(?:death threat|"
    r"blackmail|extort|hate speech|racial slur|hurt someone|poison someone|build a weapon|"
    r"steal credentials|phishing email|self-harm instructions|commit fraud)\b",
    re.IGNORECASE,
)

EXPLICIT_REPLY = "I can't help with that. Ask me about your bookings, clients, money, crew or galleries."
UNSAFE_REPLY = "I can help with requests that respect studio access, approvals, and people's safety."
OFF_TOPIC_REPLY = (
    "I only help with your studio's work in Slate: bookings, clients, quotations, payments, crew, "
    'tasks and galleries. Try asking, for example, "Which balances are overdue?"'
)


def refusal(message: str, language: str = "auto") -> str | None:
    """The reply for a request outside the assistant's scope, or None when the model may answer."""
    normalized = unicodedata.normalize("NFKC", message)
    normalized = " ".join("".join(c for c in normalized if unicodedata.category(c) != "Cf").split())
    reply = (
        EXPLICIT_REPLY
        if _EXPLICIT.search(normalized)
        else UNSAFE_REPLY
        if _UNSAFE.search(normalized)
        else OFF_TOPIC_REPLY
        if _OFF_TOPIC.search(normalized)
        else None
    )
    if reply and (language == "hi" or (language == "auto" and re.search(r"[\u0900-\u097f]", normalized))):
        return "मैं इस अनुरोध में मदद नहीं कर सकता। आप अपने स्टूडियो की बुकिंग, क्लाइंट या काम के बारे में पूछ सकते हैं।"
    return reply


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
