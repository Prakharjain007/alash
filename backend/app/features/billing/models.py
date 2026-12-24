import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class BusinessProfile(UUIDPrimaryKey, Timestamps, Base):
    """A letterhead the studio bills under (a studio can run more than one business)."""

    __tablename__ = "business_profiles"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    gstin: Mapped[str | None] = mapped_column(String(15))
    state_code: Mapped[str | None] = mapped_column(String(2))  # GST state code, e.g. "23" (MP)
    address: Mapped[str | None] = mapped_column(String(400))
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(254))
    bank_details: Mapped[str | None] = mapped_column(String(400))
    # India: the UPI ID clients pay into (name@bank). Invoices print a QR for the exact balance.
    upi_id: Mapped[str | None] = mapped_column(String(255))
    # Printed at the end of every quotation made in the app (one point per line); a sent quotation
    # keeps the wording it was sent with.
    quote_payment_terms: Mapped[str | None] = mapped_column(Text)
    quote_terms: Mapped[str | None] = mapped_column(Text)
    invoice_prefix: Mapped[str] = mapped_column(String(20), default="INV-")
    next_invoice_number: Mapped[int] = mapped_column(Integer, default=1)
    receipt_prefix: Mapped[str] = mapped_column(String(20), default="RCPT-")
    next_receipt_number: Mapped[int] = mapped_column(Integer, default=1)
    # GST credit notes against invoices: "CN-0001" (B6, 2026-12-11).
    credit_note_prefix: Mapped[str] = mapped_column(String(20), default="CN-", server_default="CN-")
    next_credit_note_number: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    # Each quotation gets its number when it is first made: "QT-0001".
    quote_prefix: Mapped[str] = mapped_column(String(20), default="QT-", server_default="QT-")
    next_quote_number: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    # A new quotation is valid for this many days (the maker's "valid until" starts from it).
    quote_valid_days: Mapped[int] = mapped_column(SmallInteger, default=30, server_default=text("30"))
    # A scanned signature printed above "Authorised signatory" on the PDFs (not an e-signature).
    signature_key: Mapped[str | None] = mapped_column(String(300))
    is_default: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # Tax used on automatic invoices when the booking has no itemised (made-in-app) quotation.
    # India: a GST slab (0/5/12/18/28). Other countries: any rate up to 30% with 2 decimals; the
    # service checks which applies (app/core/region.py).
    default_tax_mode: Mapped[str] = mapped_column(String(10), default="exclusive", server_default="exclusive")
    default_gst_rate: Mapped[float] = mapped_column(
        Numeric(5, 2, asdecimal=False), default=18, server_default="18"
    )

    __table_args__ = (
        CheckConstraint("default_gst_rate BETWEEN 0 AND 30", name="default_gst_rate_range"),
        CheckConstraint("quote_valid_days BETWEEN 1 AND 365", name="quote_valid_days_range"),
    )


class TermsSnippet(UUIDPrimaryKey, Timestamps, Base):
    """A named piece of terms and conditions the studio reuses; a quotation picks and orders them."""

    __tablename__ = "terms_snippets"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(SmallInteger, default=0)


class TaxMode(StrEnum):
    EXCLUSIVE = "exclusive"  # prices are before GST
    INCLUSIVE = "inclusive"  # prices include GST
    NONE = "none"  # no GST charged


class InvoiceStatus(StrEnum):
    ISSUED = "issued"
    CANCELLED = "cancelled"


class Invoice(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "invoices"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    business_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("business_profiles.id", ondelete="RESTRICT")
    )
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id", ondelete="RESTRICT"), index=True)
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), index=True
    )
    quotation_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("quotations.id", ondelete="SET NULL"))
    number: Mapped[str] = mapped_column(String(40))
    issue_date: Mapped[date]
    due_date: Mapped[date | None]
    place_of_supply: Mapped[str] = mapped_column(String(2))
    tax_mode: Mapped[TaxMode] = mapped_column(String(10))
    status: Mapped[InvoiceStatus] = mapped_column(String(10), default=InvoiceStatus.ISSUED)
    notes: Mapped[str | None] = mapped_column(Text)
    subtotal_paise: Mapped[int] = mapped_column(BigInteger)
    cgst_paise: Mapped[int] = mapped_column(BigInteger)
    sgst_paise: Mapped[int] = mapped_column(BigInteger)
    igst_paise: Mapped[int] = mapped_column(BigInteger)
    total_paise: Mapped[int] = mapped_column(BigInteger)
    version: Mapped[int] = mapped_column(Integer, default=1)
    # Created when the booking was marked booked and not edited by hand since: it is revised
    # automatically when the booking total changes.
    auto_managed: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # The booking total this invoice was last made from; a different total now means the booking
    # changed after invoicing.
    source_total_paise: Mapped[int | None] = mapped_column(BigInteger)
    # The studio's invoice look when this invoice was first issued ({"layout": InvoiceLayout,
    # "brand": "#RRGGBB" | None}), kept through revisions, so a later template change never
    # reprints invoices the family already has. None: the studio's current look.
    look: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    lines: Mapped[list[InvoiceLine]] = relationship(
        lazy="raise",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="InvoiceLine.position",
    )

    __table_args__ = (
        UniqueConstraint("business_profile_id", "number"),
        Index("ix_invoices_studio_issue", "studio_id", "issue_date"),
    )


class InvoiceLine(UUIDPrimaryKey, Base):
    __tablename__ = "invoice_lines"

    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(SmallInteger)
    description: Mapped[str] = mapped_column(String(300))
    sac_code: Mapped[str | None] = mapped_column(String(10))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price_paise: Mapped[int] = mapped_column(BigInteger)
    # Tax rate in percent: a GST slab in India, a plain rate (2 decimals) elsewhere.
    gst_rate: Mapped[float] = mapped_column(Numeric(5, 2, asdecimal=False))
    taxable_paise: Mapped[int] = mapped_column(BigInteger)
    tax_paise: Mapped[int] = mapped_column(BigInteger)

    __table_args__ = (CheckConstraint("gst_rate BETWEEN 0 AND 30", name="gst_rate_range"),)


class InvoiceRevision(UUIDPrimaryKey, Base):
    """Snapshot of an invoice before each edit, so earlier versions stay viewable."""

    __tablename__ = "invoice_revisions"

    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class QuoteKind(StrEnum):
    BUILT = "built"  # made in the app's quotation maker; the PDF is rendered from `content`
    PDF = "pdf"  # uploaded files
    JPEG = "jpeg"
    PNG = "png"


class Quotation(UUIDPrimaryKey, Timestamps, Base):
    """A quote for a booking: made in the app or uploaded (PDF/JPG/PNG). Every change is a version."""

    __tablename__ = "quotations"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id", ondelete="RESTRICT"), index=True)
    order_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(160))
    # "QT-0007", from the letterhead's quotation numbering when the quotation was first made.
    # Quotations made before numbering have none.
    number: Mapped[str | None] = mapped_column(String(40))
    amount_paise: Mapped[int | None] = mapped_column(BigInteger)
    # The version the family agreed to, fixed when the booking is marked booked.
    accepted_version: Mapped[int | None] = mapped_column(Integer)
    # The family clicked Accept on the share link: which version, when and the name they typed.
    # Not a signature; the studio still marks the booking as booked.
    client_accepted_version: Mapped[int | None] = mapped_column(Integer)
    client_accepted_at: Mapped[datetime | None]
    # When this quotation first went out as a web quote (counts towards `web_quotes_per_year`).
    web_quote_at: Mapped[datetime | None]
    client_accepted_name: Mapped[str | None] = mapped_column(String(120))
    # Until when the family can accept the latest sent version: its "valid until", frozen when it is
    # sent; the studio can extend it. None: no expiry (uploads, or quotations sent before this).
    valid_until: Mapped[date | None] = mapped_column(index=True)
    # The valid_until the studio was already reminded about (two days before), so the hourly job
    # reminds once per date; extending the date resets it.
    expiry_reminded_on: Mapped[date | None]

    versions: Mapped[list[QuotationVersion]] = relationship(
        lazy="raise",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="QuotationVersion.version",
    )


class QuotationComment(UUIDPrimaryKey, Base):
    """A change the family asks for on the quotation's share page (one message per row)."""

    __tablename__ = "quotation_comments"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    quotation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quotations.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int] = mapped_column(Integer)  # the sent version they were reading
    name: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class QuotationVersion(UUIDPrimaryKey, Base):
    __tablename__ = "quotation_versions"

    quotation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("quotations.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer)
    kind: Mapped[QuoteKind] = mapped_column(String(8), default=QuoteKind.PDF, server_default="pdf")
    file_key: Mapped[str | None] = mapped_column(String(300))  # uploads only
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    # Built quotes: sections, items, discount, GST, terms, validity (schemas.QuoteContent).
    content: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    total_paise: Mapped[int | None] = mapped_column(BigInteger)
    note: Mapped[str | None] = mapped_column(String(300))
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Sent = shared with the family. A sent version is never edited; changes make a new version.
    sent_at: Mapped[datetime | None]
    # Fingerprint of the booking's details (functions, dates, venues, package) when this version
    # was made, so the studio is told when the booking changed afterwards.
    booking_stamp: Mapped[str | None] = mapped_column(String(64))

    __table_args__ = (
        UniqueConstraint("quotation_id", "version"),
        CheckConstraint(
            "(kind = 'built' AND content IS NOT NULL) OR (kind <> 'built' AND file_key IS NOT NULL)",
            name="ck_quotation_versions_source",
        ),
    )


class PaymentMethod(StrEnum):
    CASH = "cash"
    UPI = "upi"
    BANK_TRANSFER = "bank_transfer"
    CARD = "card"
    CHEQUE = "cheque"
    OTHER = "other"


class Payment(UUIDPrimaryKey, Timestamps, Base):
    """Money received from a client. Each payment gets a receipt number on its letterhead."""

    __tablename__ = "payments"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    business_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("business_profiles.id", ondelete="RESTRICT")
    )
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id", ondelete="RESTRICT"), index=True)
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), index=True
    )
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("invoices.id", ondelete="SET NULL"), index=True
    )
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    method: Mapped[PaymentMethod] = mapped_column(String(20))
    paid_on: Mapped[date]
    reference: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(String(500))
    # Who actually paid, when not the client (the bride's father, the groom's side); on the receipt.
    payer_name: Mapped[str | None] = mapped_column(String(120))
    receipt_number: Mapped[str] = mapped_column(String(40))
    # A screenshot or photo of the payment (UPI screen, cheque, bank slip), JPEG, at most 1600px.
    proof_image: Mapped[bytes | None] = mapped_column(deferred=True)
    voided_at: Mapped[datetime | None]
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # The recording form's random id: a double tap or retry returns the first payment.
    submission_key: Mapped[uuid.UUID | None] = mapped_column()
    # Set on a refund: money paid back to the client under a credit note. Refunds are stored as
    # negative payments so every balance and money-in figure nets them without special cases.
    credit_note_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("credit_notes.id", ondelete="RESTRICT"), index=True
    )

    __table_args__ = (
        UniqueConstraint("business_profile_id", "receipt_number"),
        UniqueConstraint("studio_id", "submission_key"),
        CheckConstraint(
            "amount_paise > 0 OR (amount_paise < 0 AND credit_note_id IS NOT NULL)", name="amount_positive"
        ),
        Index("ix_payments_studio_paid_on", "studio_id", "paid_on"),
    )


class CreditNote(UUIDPrimaryKey, Timestamps, Base):
    """A GST credit note: lowers what an issued invoice charges (a cancelled function, a discount
    after billing). The invoice itself is never changed; the credit note is its own numbered
    document, and the GST report nets it in the month it is issued (B6, 2026-12-11)."""

    __tablename__ = "credit_notes"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    business_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("business_profiles.id", ondelete="RESTRICT")
    )
    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoices.id", ondelete="RESTRICT"), index=True)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id", ondelete="RESTRICT"))
    order_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    number: Mapped[str] = mapped_column(String(40))
    issue_date: Mapped[date]
    reason: Mapped[str] = mapped_column(String(300))
    # Split from the invoice's lines in proportion, per tax rate: [{"rate", "taxable", "tax"}].
    by_rate: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    taxable_paise: Mapped[int] = mapped_column(BigInteger)
    cgst_paise: Mapped[int] = mapped_column(BigInteger)
    sgst_paise: Mapped[int] = mapped_column(BigInteger)
    igst_paise: Mapped[int] = mapped_column(BigInteger)
    total_paise: Mapped[int] = mapped_column(BigInteger)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        UniqueConstraint("business_profile_id", "number"),
        CheckConstraint("total_paise > 0", name="total_positive"),
        Index("ix_credit_notes_studio_issue", "studio_id", "issue_date"),
    )


class ExpenseCategory(StrEnum):
    CREW = "crew"
    TEAM = "team"
    TRAVEL = "travel"
    FOOD = "food"
    EQUIPMENT = "equipment"
    PRINTING = "printing"
    OFFICE = "office"
    RENT = "rent"
    SOFTWARE = "software"
    MARKETING = "marketing"
    OTHER = "other"


class CustomExpenseCategory(UUIDPrimaryKey, Timestamps, Base):
    """A category the studio adds to the built-in ones (R6), such as "Studio loan" or "Props"."""

    __tablename__ = "expense_categories"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(40))
    archived: Mapped[bool] = mapped_column(default=False, server_default=text("false"))

    __table_args__ = (UniqueConstraint("studio_id", "name", name="uq_expense_categories_name"),)


class Overhead(UUIDPrimaryKey, Timestamps, Base):
    """A fixed monthly cost (rent, software subscriptions, a salary) that the studio-level P&L counts
    every month from `starts_on` until `ends_on`, without anyone recording it as an expense (R6)."""

    __tablename__ = "overheads"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    category: Mapped[ExpenseCategory] = mapped_column(String(20))
    custom_category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("expense_categories.id", ondelete="SET NULL")
    )
    amount_paise: Mapped[int] = mapped_column(BigInteger)  # per month
    starts_on: Mapped[date]  # first day of the first month counted
    ends_on: Mapped[date | None]  # first day of the last month counted

    __table_args__ = (CheckConstraint("amount_paise > 0", name="amount_positive"),)


class Supplier(UUIDPrimaryKey, Timestamps, Base):
    """Someone the studio buys from (album printer, rentals, freelance editor): their GSTIN makes
    their bills count as input tax credit in the GST report."""

    __tablename__ = "suppliers"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str | None] = mapped_column(String(60))
    phone: Mapped[str | None] = mapped_column(String(20))
    gstin: Mapped[str | None] = mapped_column(String(15))
    notes: Mapped[str | None] = mapped_column(String(500))
    archived: Mapped[bool] = mapped_column(default=False, server_default=text("false"))

    __table_args__ = (UniqueConstraint("studio_id", "name", name="uq_suppliers_name"),)


class Expense(UUIDPrimaryKey, Timestamps, Base):
    """Studio spending: per booking (order expenses), general, or paying crew and team."""

    __tablename__ = "expenses"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), index=True
    )
    category: Mapped[ExpenseCategory] = mapped_column(String(20))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    spent_on: Mapped[date]
    paid_to: Mapped[str | None] = mapped_column(String(160))
    crew_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("crew_members.id", ondelete="SET NULL"), index=True
    )
    membership_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("memberships.id", ondelete="SET NULL"), index=True
    )
    method: Mapped[PaymentMethod] = mapped_column(String(20), default=PaymentMethod.CASH)
    notes: Mapped[str | None] = mapped_column(String(500))
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), index=True
    )
    # GST on the supplier's bill, inside `amount_paise`; counts as input tax when the supplier has a GSTIN.
    gst_paise: Mapped[int] = mapped_column(BigInteger, default=0, server_default=text("0"))
    bill_number: Mapped[str | None] = mapped_column(String(40))
    # A studio-added category (R6); `category` is then "other".
    custom_category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("expense_categories.id", ondelete="SET NULL")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        Index("ix_expenses_studio_spent_on", "studio_id", "spent_on"),
    )


class ShareDocument(StrEnum):
    QUOTATION = "quotation"
    INVOICE = "invoice"
    RECEIPT = "receipt"
    ORDER = "order"


class ShareLink(UUIDPrimaryKey, Base):
    """A login-free, revocable, expiring link to a document, with open tracking.

    The token is kept in plain form so the studio can copy the link again; it carries 128 bits
    of randomness, grants read access to one document only, and expires after a year.
    """

    __tablename__ = "share_links"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    document_type: Mapped[ShareDocument] = mapped_column(String(20))
    document_id: Mapped[uuid.UUID]
    token: Mapped[str] = mapped_column(String(64), unique=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
    open_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    last_opened_at: Mapped[datetime | None]

    __table_args__ = (Index("ix_share_links_document", "studio_id", "document_type", "document_id"),)


class InvoiceProof(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "invoice_proofs"

    invoice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True)
    submission_key: Mapped[uuid.UUID] = mapped_column()
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    paid_on: Mapped[date]
    method: Mapped[str] = mapped_column(String(20))
    reference: Mapped[str | None] = mapped_column(String(120))
    image: Mapped[bytes | None] = mapped_column(deferred=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))

    __table_args__ = (
        UniqueConstraint("invoice_id", "submission_key"),
        CheckConstraint("amount_paise > 0", name="positive_amount"),
    )


class PaymentPlanItem(UUIDPrimaryKey, Timestamps, Base):
    """One instalment of a booking's payment plan (owner decision 2026-12-06): what the family pays and
    by when. Payments are not linked to items; received money fills the items in due order."""

    __tablename__ = "payment_plan_items"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(80))
    due_on: Mapped[date | None]
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    position: Mapped[int] = mapped_column(SmallInteger, default=0)

    __table_args__ = (CheckConstraint("amount_paise > 0", name="amount_positive"),)


class PaymentReport(UUIDPrimaryKey, Timestamps, Base):
    """The family's "I've paid" on a booking's tracking link. The studio approves it (which records
    the payment) or declines it; until then it changes no figures."""

    __tablename__ = "payment_reports"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    plan_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payment_plan_items.id", ondelete="SET NULL")
    )
    submission_key: Mapped[uuid.UUID] = mapped_column()
    name: Mapped[str] = mapped_column(String(120))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    paid_on: Mapped[date]
    method: Mapped[str] = mapped_column(String(20))
    reference: Mapped[str | None] = mapped_column(String(120))
    image: Mapped[bytes | None] = mapped_column(deferred=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))

    __table_args__ = (
        UniqueConstraint("order_id", "submission_key"),
        CheckConstraint("amount_paise > 0", name="amount_positive"),
    )


class PaymentReminder(UUIDPrimaryKey, Timestamps, Base):
    """One reminder step for an instalment, made by the hourly run when the studio's rule says it is
    due (e.g. 3 days before, on the day, 3 days after, then weekly). "ready" is a WhatsApp draft the
    studio sends itself (free); "auto_sent" went as a template message when the studio turned that
    on (capped per month); "stopped" once the instalment is paid or a later step replaces it."""

    __tablename__ = "payment_reminders"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    plan_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("payment_plan_items.id", ondelete="CASCADE"))
    step: Mapped[int] = mapped_column(SmallInteger)
    remind_on: Mapped[date]
    amount_paise: Mapped[int] = mapped_column(BigInteger)  # still due when the reminder was made
    status: Mapped[str] = mapped_column(String(12), default="ready")  # ready|sent|auto_sent|dismissed|stopped
    sent_at: Mapped[datetime | None]
    sent_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        UniqueConstraint("plan_item_id", "step"),
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        Index("ix_payment_reminders_studio_status", "studio_id", "status"),
    )
