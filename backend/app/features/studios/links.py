"""The studio's social accounts, shown on everything clients and guests see: quotation, invoice
and booking PDFs, the client gallery and the guest photo pages."""

from typing import Protocol

from pydantic import BaseModel


class SocialLink(BaseModel):
    label: str
    url: str


class _HasLinks(Protocol):
    instagram: str | None
    facebook: str | None
    youtube: str | None
    website: str | None


def social_links(studio: _HasLinks) -> list[SocialLink]:
    pairs = [
        ("Instagram", studio.instagram),
        ("Facebook", studio.facebook),
        ("YouTube", studio.youtube),
        ("Website", studio.website),
    ]
    return [SocialLink(label=label, url=url) for label, url in pairs if url]
