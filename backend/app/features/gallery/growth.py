"""Guest-facing growth tools set per gallery (owner decisions of 2026-11-29): the Instagram follow
step, the guest details form and download quality. Each is off by default (download quality starts
at High for guests and Original for the family) and none of them is ever shown to the couple or
family picking photos."""

from urllib.parse import urlparse

from app.features.gallery import schemas
from app.features.gallery.models import DownloadSize, Gallery, sizes_up_to
from app.features.studios.models import Studio


def instagram_handle(url: str) -> str | None:
    """`https://instagram.com/aangan.studio/` -> `@aangan.studio`; None when no account is in the link."""
    try:
        parsed = urlparse(url if "//" in url else f"https://{url}")
    except ValueError:
        return None
    if not parsed.netloc.lower().removeprefix("www.").endswith("instagram.com"):
        return None
    first = next((part for part in parsed.path.split("/") if part), "")
    if not first or first in {"p", "reel", "reels", "stories", "explore"}:
        return None
    return f"@{first.lstrip('@')}"


def instagram_step(gallery: Gallery, studio: Studio) -> schemas.InstagramStep | None:
    """The "Follow us" card, when the studio turned it on and its profile has an Instagram account
    or a Facebook page. Optional for the visitor: it never blocks the photos."""
    if not gallery.instagram_step:
        return None
    handle = instagram_handle(studio.instagram) if studio.instagram else None
    facebook = studio.facebook or None
    if handle is None and facebook is None:
        return None
    return schemas.InstagramStep(
        url=studio.instagram if handle else None, handle=handle, facebook_url=facebook
    )


def guest_details(gallery: Gallery) -> schemas.GuestDetailsAsk:
    try:
        return schemas.GuestDetailsAsk(**(gallery.guest_details or {}))
    except ValueError:
        return schemas.GuestDetailsAsk()


def guest_sizes(gallery: Gallery) -> list[DownloadSize]:
    """Guests and view-only visitors never get the original, whatever is stored."""
    return [s for s in sizes_up_to(gallery.guest_download_size) if s != DownloadSize.ORIGINAL]


def family_sizes(gallery: Gallery) -> list[DownloadSize]:
    return sizes_up_to(gallery.client_download_size)
