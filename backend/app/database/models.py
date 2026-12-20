"""Imports every model so `Base.metadata` is complete for Alembic and tests."""

from app.core.rate_limit import RateLimitBucket
from app.database.base import Base
from app.features.assistant.models import AssistantExchange
from app.features.audit.models import AuditLog
from app.features.auth.models import AuthSession, AuthToken, OtpCode, User
from app.features.billing.models import (
    BusinessProfile,
    CreditNote,
    CustomExpenseCategory,
    Expense,
    Invoice,
    InvoiceLine,
    InvoiceRevision,
    Overhead,
    Payment,
    PaymentReminder,
    Quotation,
    QuotationVersion,
    ShareLink,
    Supplier,
)
from app.features.bookings.capacity import DayLimit
from app.features.bookings.deliverables import Deliverable
from app.features.bookings.models import (
    EventFunction,
    FunctionCrew,
    FunctionStaff,
    Order,
    OrderContact,
    OrderEditor,
)
from app.features.clients.models import Client
from app.features.crew.models import CrewMember
from app.features.crm.models import Lead, Task
from app.features.faces.models import Face, Guest, GuestMatch, Person
from app.features.gallery.models import Favourite, Gallery, GalleryDriveLink, GalleryView, Pick, Selector
from app.features.gallery.renewals import GalleryRenewal
from app.features.gallery.videos import GalleryVideo
from app.features.guest_brand.models import GuestBrand
from app.features.invitation_site import InvitationReply, InvitationSite
from app.features.media.models import DriveConnection, Folder, Photo
from app.features.notifications.models import MessageLog, Notification
from app.features.packages.models import StudioPackage, StudioService
from app.features.profile.models import FamilyReview, ProfileVisit, StudioProfile
from app.features.shares.models import Share
from app.features.studios.models import Invitation, Membership, Studio
from app.features.subscriptions.models import (
    AiPack,
    InvoiceCounter,
    PaymentEvent,
    Plan,
    PlatformPayment,
    Subscription,
    SubscriptionCheckout,
    UsageCounter,
)
from app.features.support.models import SupportQuestion

__all__ = [
    "AiPack",
    "AssistantExchange",
    "AuditLog",
    "AuthSession",
    "AuthToken",
    "Base",
    "BusinessProfile",
    "Client",
    "CreditNote",
    "CrewMember",
    "CustomExpenseCategory",
    "DayLimit",
    "Deliverable",
    "DriveConnection",
    "EventFunction",
    "Expense",
    "Face",
    "FamilyReview",
    "Favourite",
    "Folder",
    "FunctionCrew",
    "FunctionStaff",
    "Gallery",
    "GalleryDriveLink",
    "GalleryRenewal",
    "GalleryVideo",
    "GalleryView",
    "Guest",
    "GuestBrand",
    "GuestMatch",
    "Invitation",
    "InvitationReply",
    "InvitationSite",
    "Invoice",
    "InvoiceCounter",
    "InvoiceLine",
    "InvoiceRevision",
    "Lead",
    "Membership",
    "MessageLog",
    "Notification",
    "Order",
    "OrderContact",
    "OrderEditor",
    "OtpCode",
    "Overhead",
    "Payment",
    "PaymentEvent",
    "PaymentReminder",
    "Person",
    "Photo",
    "Pick",
    "Plan",
    "PlatformPayment",
    "ProfileVisit",
    "Quotation",
    "QuotationVersion",
    "RateLimitBucket",
    "Selector",
    "Share",
    "ShareLink",
    "Studio",
    "StudioPackage",
    "StudioProfile",
    "StudioService",
    "Subscription",
    "SubscriptionCheckout",
    "Supplier",
    "SupportQuestion",
    "Task",
    "UsageCounter",
    "User",
]
