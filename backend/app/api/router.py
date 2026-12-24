from fastapi import APIRouter

from app.core.config import Settings
from app.core.errors import ErrorResponse
from app.features.admin.router import router as admin_router
from app.features.ai_entry.router import router as ai_entry_router
from app.features.assistant.router import router as assistant_router
from app.features.auth.mfa import router as mfa_router
from app.features.auth.router import router as auth_router
from app.features.billing.router import public_router as share_router
from app.features.billing.router import router as billing_router
from app.features.bookings.capacity import router as capacity_router
from app.features.bookings.router import router as bookings_router
from app.features.calendar.router import router as calendar_router
from app.features.clients.router import router as clients_router
from app.features.crew.router import router as crew_router
from app.features.dev.router import drive_router as dev_drive_router
from app.features.dev.router import install_fake_drive
from app.features.dev.router import router as dev_router
from app.features.faces.router import router as guest_router
from app.features.faces.router import studio_router as people_router
from app.features.gallery.images import router as images_router
from app.features.gallery.listing import router as gallery_list_router
from app.features.gallery.router import public_router as gallery_public_router
from app.features.gallery.router import router as gallery_router
from app.features.gallery.studio_qr_router import public_router as studio_qr_public_router
from app.features.gallery.studio_qr_router import router as studio_qr_router
from app.features.growth.router import public_router as growth_public_router
from app.features.growth.router import router as growth_router
from app.features.guest_brand.router import router as guest_brand_router
from app.features.imports.router import router as imports_router
from app.features.invitation_site import router as invitation_site_router
from app.features.invitation_video import router as invitation_video_router
from app.features.media.cull_router import router as cull_router
from app.features.media.router import router as media_router
from app.features.notifications.router import router as notifications_router
from app.features.packages.router import router as packages_router
from app.features.packages.router import services_router
from app.features.privacy.router import router as privacy_router
from app.features.profile.router import public_router as profile_public_router
from app.features.profile.router import router as profile_router
from app.features.reports.router import router as reports_router
from app.features.search.router import router as search_router
from app.features.shares.router import public_router as shares_public_router
from app.features.shares.router import router as shares_router
from app.features.storage_local.router import router as local_storage_router
from app.features.studios.router import router as studios_router
from app.features.subscriptions.router import public_router as plans_public_router
from app.features.subscriptions.router import router as subscription_router
from app.features.subscriptions.router import webhook_router
from app.features.support.router import admin_router as support_admin_router
from app.features.support.router import router as support_router
from app.features.team.router import router as team_router

# Documented on every endpoint so the generated client knows the error shape.
_ERRORS: dict[int | str, dict[str, object]] = {
    code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 422, 429)
}


def build_api_router(settings: Settings) -> APIRouter:
    api = APIRouter(prefix="/api/v1", responses=_ERRORS)
    for router in (
        auth_router,
        mfa_router,
        studios_router,
        team_router,
        clients_router,
        imports_router,
        crew_router,
        bookings_router,
        capacity_router,
        calendar_router,
        packages_router,
        services_router,
        reports_router,
        billing_router,
        share_router,
        media_router,
        cull_router,
        gallery_list_router,
        gallery_router,
        gallery_public_router,
        guest_brand_router,
        invitation_video_router,
        invitation_site_router,
        studio_qr_router,
        studio_qr_public_router,
        images_router,
        shares_router,
        shares_public_router,
        notifications_router,
        guest_router,
        people_router,
        growth_router,
        growth_public_router,
        profile_router,
        profile_public_router,
        subscription_router,
        plans_public_router,
        webhook_router,
        admin_router,
        support_router,
        support_admin_router,
        privacy_router,
        search_router,
        ai_entry_router,
        assistant_router,
    ):
        api.include_router(router)
    if settings.storage_provider == "local" and not settings.is_production:
        api.include_router(local_storage_router)
    if settings.dev_tools_enabled:
        api.include_router(dev_router)
        if settings.drive_fake:
            install_fake_drive(settings)
            api.include_router(dev_drive_router)
    return api
