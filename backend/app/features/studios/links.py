"""The studio's social accounts, shown on everything clients and guests see: quotation, invoice
and booking PDFs, the client gallery and the guest photo pages. `kind` picks the logo."""

from typing import Any, Literal, Protocol

from pydantic import BaseModel

LinkKind = Literal["whatsapp", "instagram", "facebook", "youtube", "website", "other"]


class SocialLink(BaseModel):
    kind: LinkKind
    label: str
    url: str


class _HasLinks(Protocol):
    whatsapp: str | None
    instagram: str | None
    facebook: str | None
    youtube: str | None
    website: str | None
    other_links: Any


def whatsapp_url(phone: str) -> str:
    return "https://wa.me/" + "".join(c for c in phone if c.isdigit())


def social_links(studio: _HasLinks) -> list[SocialLink]:
    out: list[SocialLink] = []
    if studio.whatsapp:
        out.append(SocialLink(kind="whatsapp", label="WhatsApp", url=whatsapp_url(studio.whatsapp)))
    pairs: list[tuple[LinkKind, str, str | None]] = [
        ("instagram", "Instagram", studio.instagram),
        ("facebook", "Facebook", studio.facebook),
        ("youtube", "YouTube", studio.youtube),
        ("website", "Website", studio.website),
    ]
    out += [SocialLink(kind=kind, label=label, url=url) for kind, label, url in pairs if url]
    for extra in studio.other_links or []:
        if extra.get("url") and extra.get("label"):
            out.append(SocialLink(kind="other", label=str(extra["label"]), url=str(extra["url"])))
    return out
