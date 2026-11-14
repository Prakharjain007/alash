"""Imports every model so `Base.metadata` is complete for Alembic and tests."""

from app.core.rate_limit import RateLimitBucket
from app.database.base import Base
from app.features.audit.models import AuditLog
from app.features.auth.models import AuthSession, AuthToken, OtpCode, User
from app.features.billing.models import (
    BusinessProfile,
    Expense,
    Invoice,
    InvoiceLine,
    InvoiceRevision,
    Payment,
    Quotation,
    QuotationVersion,
    ShareLink,
)
from app.features.bookings.models import (
    EventFunction,
    FunctionCrew,
    FunctionStaff,
    Order,
    OrderContact,
)
from app.features.clients.models import Client
from app.features.crew.models import CrewMember
from app.features.crm.models import Lead, Task
from app.features.faces.models import Face, Guest, GuestMatch, Person
from app.features.gallery.models import Gallery, GalleryView, Pick, Selector
from app.features.media.models import DriveConnection, Folder, Photo
from app.features.notifications.models import MessageLog, Notification
from app.features.packages.models import StudioPackage
from app.features.studios.models import Invitation, Membership, Studio
from app.features.subscriptions.models import (
    AiPack,
    InvoiceCounter,
    PaymentEvent,
    Plan,
    PlatformPayment,
    Subscription,
    SubscriptionCheckout,
)

__all__ = [
    "AiPack",
    "AuditLog",
    "AuthSession",
    "AuthToken",
    "Base",
    "BusinessProfile",
    "Client",
    "CrewMember",
    "DriveConnection",
    "EventFunction",
    "Expense",
    "Face",
    "Folder",
    "FunctionCrew",
    "FunctionStaff",
    "Gallery",
    "GalleryView",
    "Guest",
    "GuestMatch",
    "Invitation",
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
    "OtpCode",
    "Payment",
    "PaymentEvent",
    "Person",
    "Photo",
    "Pick",
    "Plan",
    "PlatformPayment",
    "Quotation",
    "QuotationVersion",
    "RateLimitBucket",
    "Selector",
    "ShareLink",
    "Studio",
    "StudioPackage",
    "Subscription",
    "SubscriptionCheckout",
    "Task",
    "User",
]
