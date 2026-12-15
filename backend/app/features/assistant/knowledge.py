"""Bounded lexical retrieval over the handbook and one user-selected document."""

import json
import math
import re
from collections import Counter
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.features.assistant.schemas import ChatDocument, ChatLink, ChatResponse
from app.features.auth.models import AuthSession
from app.features.billing import service as billing
from app.features.billing import terms as terms_library
from app.features.studios.dependencies import StudioContext

WORDS = re.compile(r"[^\W_]+", re.UNICODE)
STOP = set(
    [
        "a",
        "an",
        "and",
        "are",
        "about",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "please",
        "show",
        "slate",
        "studio",
        "tell",
        "that",
        "the",
        "this",
        "to",
        "use",
        "what",
        "when",
        "where",
        "who",
        "with",
        "you",
        "your",
    ]
)
QUESTIONS = re.compile(r"^(?:how |why |where |what (?:is|are|happens|if) |who |can |do |does |explain )")
TOPICS = (
    (
        "Your photos and Google Drive",
        "/faq#photos",
        "original photos files storage drive",
        "Originals stay in your studio's Google Drive, organized by wedding and function. Slate keeps "
        "the gallery's smaller web copies.",
    ),
    (
        "Google Drive permissions",
        "/faq#photos",
        "drive permissions access private storage folders",
        "Slate can open the Google Drive folders and files it creates for you. Your other folders "
        "stay private.",
    ),
    (
        "Galleries and album selection",
        "/faq#photos",
        "album selection photo selection album picks selected originals policy editing",
        "After the family finishes album selection, Slate copies the selected originals into a "
        "Selected folder in your Drive, grouped by function and selection category. "
        "Family comments are included in a text file.",
    ),
    (
        "Upload recovery",
        "/faq#photos",
        "drive upload quota daily limit paused resume",
        "When Google Drive reaches its daily upload limit, Slate pauses and resumes the next day from "
        "the same point.",
    ),
    (
        "Family reminders",
        "/faq#selection",
        "family reminder album selection whatsapp reminders",
        "Slate can send up to five WhatsApp selection reminders to the family over three weeks.",
    ),
    (
        "Gallery access",
        "/faq#selection",
        "gallery password pin album access shoot date protected",
        "A gallery can use a PIN or an album ID with the shoot date. Displayed photos are watermarked "
        "and each image link expires.",
    ),
    (
        "Guest selfie privacy",
        "/faq#faces",
        "guest selfie biometric saved deleted storage face faceprint permission privacy policy",
        "Guest selfies are deleted after the search. Stored faceprints and guest details are removed "
        "when the event expires or is deleted.",
    ),
    (
        "Event-scoped face search",
        "/faq#faces",
        "guest face search other weddings cross event privacy",
        "Face search is scoped to one event. A studio can also configure a gallery so guests see only "
        "the photos they appear in.",
    ),
    (
        "Crew and freelancers",
        "/faq#studio",
        "freelance assign team crew login clash assign double booking",
        "Freelancers can be kept in your crew list without a Slate login. You can assign them to "
        "functions and share details over WhatsApp. Slate warns about same-day conflicts.",
    ),
    (
        "Devices",
        "/faq#studio",
        "devices mobile phone laptop tablet app computer",
        "Studio Slate runs in a browser on a phone, tablet, or laptop.",
    ),
    (
        "Create an invoice",
        "/billing/invoices",
        "create invoice issue bill billing invoice customer",
        "Open Billing, select Invoices, and choose New invoice. Select the customer, review the items "
        "and dates, then save.",
    ),
    (
        "Check a date",
        "/calendar",
        "check calendar availability block booking date",
        "Open Calendar to check bookings and blocked dates. Changes to availability are available in "
        "Settings.",
    ),
    (
        "Work with enquiries",
        "/leads",
        "lead enquiries enquiry convert booking pipeline follow up",
        "Open Leads to review enquiries, organize follow-ups and convert a live enquiry into a booking.",
    ),
    (
        "Track instalments",
        "/billing",
        "payment plan instalment installment order schedule payments",
        "Open a booking to review its payment plan and recorded payments. Billing reports show "
        "studio-wide payment activity.",
    ),
)


def terms(text: str) -> list[str]:
    tokens = WORDS.findall(text.casefold())
    return [
        token[:-1] if len(token) > 4 and token.endswith("s") else token
        for token in tokens
        if token not in STOP
    ]


def rank(query: str, passages: list[str]) -> list[tuple[float, int]]:
    """BM25 over a small, bounded corpus. No model or database request."""
    needles = set(terms(query))
    documents = [Counter(terms(passage)) for passage in passages]
    count = len(documents)
    average = max(1, sum(sum(document.values()) for document in documents) / max(count, 1))
    frequencies = {word: sum(word in document for document in documents) for word in needles}
    scored = []
    for index, document in enumerate(documents):
        length = sum(document.values())
        score = sum(
            math.log1p((count - frequencies[word] + 0.5) / (frequencies[word] + 0.5))
            * (document[word] * 2.2)
            / (document[word] + 1.2 * (0.25 + 0.75 * length / average))
            for word in needles.intersection(document)
        )
        if score:
            scored.append((score, index))
    return sorted(scored, key=lambda match: (-match[0], match[1]))


HELP_CENTER = json.loads(Path(__file__).with_name("handbook.json").read_text(encoding="utf-8"))
HELP_PASSAGES = [f"{item['question']} {item['question']} {item['answer']}" for item in HELP_CENTER]
HANDBOOK = [f"{title} {keywords} {keywords} {answer}" for title, _, keywords, answer in TOPICS]


def handbook_answer(question: str) -> ChatResponse | None:
    if not QUESTIONS.match(question.casefold()):
        return None
    matches = rank(question, HANDBOOK)
    if matches:
        _, index = matches[0]
        title, url, keywords, answer = TOPICS[index]
        if len(set(terms(question)) & set(terms(keywords))) >= 2:
            return ChatResponse(answer=answer, links=[ChatLink(label=title, url=url)])
    needle = set(terms(question))
    for _, index in rank(question, HELP_PASSAGES):
        match = HELP_CENTER[index]
        if len(needle & set(terms(match["question"]))) >= 2:
            return ChatResponse(
                answer=match["answer"],
                links=[ChatLink(label=match["question"], url="/help")],
            )
    return None


async def studio_policy_answer(
    db: AsyncSession, ctx: StudioContext, session: AuthSession, question: str
) -> ChatResponse | None:
    if not QUESTIONS.match(question.casefold()) or not re.search(
        r"\b(?:our|studio)\b.{0,38}\b(?:policy|terms|policies)\b", question, re.I
    ):
        return None
    billing.require_read(ctx)
    await billing.ensure_unlocked(db, ctx, session)
    snippets = await terms_library.list_snippets(db, ctx)
    query = " ".join(word for word in terms(question) if word not in {"policy", "policie", "term"})
    matches = rank(query, [f"{snippet.title} {snippet.title} {snippet.body}" for snippet in snippets])
    links = [ChatLink(label="Studio terms library", url="/settings/billing#terms-library")]
    if not matches:
        result = ChatResponse(
            answer="I couldn't find that policy in your studio's terms library.", links=links
        )
    else:
        row = snippets[matches[0][1]]
        result = document_answer(query, ChatDocument(name=row.title, pages=[row.body[:12_000]]))
        result.answer = result.answer.replace(
            "Matching excerpts from the attached document.",
            "Matching excerpts from your studio's terms library.",
        )
        result.links = links
    result._keep_in_history = False
    return result


def document_answer(question: str, document: ChatDocument) -> ChatResponse:
    passages = [
        (page, text[offset : offset + 850])
        for page, raw in enumerate(document.pages, 1)
        if (text := " ".join(raw.split()))
        for offset in range(0, len(text), 750)
    ]
    matches = rank(question, [text for _, text in passages])
    summary = question.strip().casefold().rstrip("?.!") in {
        "summarize this document",
        "show document excerpt",
    }
    selected = (
        [index for _, index in matches[:3]]
        if matches
        else list(range(min(len(passages), 2)))
        if summary
        else []
    )
    # Escape quoted data, including autolink and Markdown markers. It never becomes a tool instruction.
    escape = str.maketrans({character: "\\" + character for character in "\\*_~`[]<>()|#:@."})
    blocks = [
        f"**Section {passages[index][0]}**\n\n> {passages[index][1].translate(escape)}" for index in selected
    ]
    answer = (
        "Matching excerpts from the attached document.\n\n" + "\n\n".join(blocks)
        if blocks
        else ("No matching passage in the extracted text. Try a term that appears in the document.")
    )
    result = ChatResponse(answer=answer)
    result._keep_in_history = False
    return result
