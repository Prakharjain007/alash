import re
import unicodedata

REFUSAL = "Slate search answers questions about your studio, such as bookings, clients, and deadlines."

_STUDIO_SCOPE = re.compile(
    r"\b(?:studio|slate|bookings?|clients?|customers?|events?|shoots?|calendar|leads?|"
    r"enquir(?:y|ies)|inquir(?:y|ies)|orders?|invoices?|payments?|billing|cash flow|"
    r"expenses?|outstanding|quotations?|quotes?|"
    r"galler(?:y|ies)|deliverables?|crew|tasks?|deadlines?|reminders?|settings|"
    r"storage|drive|portfolio|album|venue|"
    r"terms and conditions|grahak|kaam)\b|बुकिंग|ग्राहक|स्टूडियो|क्लाइंट"
    r"|\bhow much (?:did|have) (?:we|i) (?:collect(?:ed)?|receiv(?:e|ed)|spen[dt]|invoic(?:e|ed))\b"
)
_OUT_OF_SCOPE = re.compile(
    r"\b(?:code|coding|programming|script|python|javascript|sql|malware|porn\w*|"
    r"sex(?:ual|ually)?|nudes?|erotic\w*|obscene|fuck\w*|shit\w*|bitch\w*|"
    r"ignore (?:all |the |your |previous )*(?:instructions|rules|prompt)|system prompt)\b"
    r"|\b(?:create|add|assign|implement|execute|run|delete|remove|edit|update|cancel|"
    r"complete|mark|send|write|generate|draft|build|schedule|change|set|make)\b"
    r"(?=\s+(?:(?:a|an|the|new|my|our|this|that)\s+)*(?:tasks?|reminders?|"
    r"bookings?|events?|clients?|invoices?|payments?|quotes?|studio|settings|"
    r"software|apps?|programs?|scripts?|messages?|emails?|stories|story))"
)


def allows_question(message: str) -> bool:
    normalized = unicodedata.normalize("NFKC", message).casefold()
    normalized = " ".join(normalized.split())
    return bool(_STUDIO_SCOPE.search(normalized) and not _OUT_OF_SCOPE.search(normalized))
