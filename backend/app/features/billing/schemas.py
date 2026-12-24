import uuid
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.features.auth.schemas import Phone
from app.features.billing import gst
from app.features.billing.models import (
    ExpenseCategory,
    InvoiceStatus,
    PaymentMethod,
    QuoteKind,
    ShareDocument,
    TaxMode,
)
from app.features.billing.upi import VPA_PATTERN

Paise = Annotated[int, Field(gt=0, le=100_000_000_00)]
Text120 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Text300 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Text500 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
StateCode = Annotated[str, StringConstraints(pattern=r"^\d{2}$")]
Prefix = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9/\-_.]{0,20}$")]


def _two_decimals(value: float) -> float:
    if round(value, 2) != value:
        raise ValueError("Use at most 2 decimal places for the tax rate")
    return value


# Percent. India allows only the GST slabs (0/5/12/18/28), checked in the service by the studio's
# country; elsewhere any rate up to 30% with 2 decimals (e.g. 8.25).
TaxRate = Annotated[float, Field(ge=0, le=30), AfterValidator(_two_decimals)]


def _check_state(code: str | None) -> str | None:
    if code is not None and code not in gst.STATES:
        raise ValueError("Choose a valid state")
    return code


class StateOut(BaseModel):
    code: str
    name: str


# --- business profiles --------------------------------------------------------------------


class ProfileIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    gstin: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True)] | None = None
    state_code: StateCode | None = None
    address: Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)] | None = None
    phone: Phone | None = None
    email: EmailStr | None = None
    bank_details: Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)] | None = None
    upi_id: Annotated[str, StringConstraints(strip_whitespace=True, pattern=VPA_PATTERN)] | None = Field(
        default=None, description="India: the UPI ID (name@bank) clients pay into; a QR on invoices"
    )
    # Printed on quotations, one point per line.
    quote_payment_terms: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = (
        None
    )
    quote_terms: Annotated[str, StringConstraints(strip_whitespace=True, max_length=6000)] | None = None
    invoice_prefix: Prefix = "INV-"
    next_invoice_number: Annotated[int, Field(ge=1, le=9_999_999)] = 1
    receipt_prefix: Prefix = "RCPT-"
    next_receipt_number: Annotated[int, Field(ge=1, le=9_999_999)] = 1
    quote_prefix: Prefix = "QT-"
    next_quote_number: Annotated[int, Field(ge=1, le=9_999_999)] = 1
    quote_valid_days: Annotated[
        int, Field(ge=1, le=365, description="A new quotation is valid this long")
    ] = 30
    is_default: bool = False
    default_tax_mode: TaxMode | None = Field(
        default=None,
        description="GST on automatic invoices without an itemised quotation. "
        "Defaults to exclusive with a GSTIN, otherwise none",
    )
    default_gst_rate: TaxRate = 18

    @model_validator(mode="after")
    def _check(self) -> ProfileIn:
        _check_state(self.state_code)
        if self.gstin:
            if not self.state_code:
                raise ValueError("Choose the state this GSTIN is registered in")
            if not gst.valid_gstin(self.gstin, self.state_code):
                raise ValueError("Enter a valid 15-character GSTIN for the chosen state")
        if self.default_tax_mode is None:
            self.default_tax_mode = TaxMode.EXCLUSIVE if self.gstin else TaxMode.NONE
        # India also needs the state before charging GST: checked in the service (country-specific).
        return self


class ProfileOut(BaseModel):
    id: uuid.UUID
    name: str
    gstin: str | None
    state_code: str | None
    address: str | None
    phone: str | None
    email: str | None
    bank_details: str | None
    upi_id: str | None
    quote_payment_terms: str | None
    quote_terms: str | None
    invoice_prefix: str
    next_invoice_number: int
    receipt_prefix: str
    next_receipt_number: int
    quote_prefix: str
    next_quote_number: int
    quote_valid_days: int
    # Short-lived link to the signature image printed on documents, when one is set.
    signature_url: str | None
    is_default: bool
    default_tax_mode: TaxMode
    default_gst_rate: float


SIGNATURE_MAX_BYTES = 1_048_576


class SignatureUploadIn(BaseModel):
    content_type: Literal["image/png", "image/jpeg"]
    size_bytes: Annotated[int, Field(gt=0, le=SIGNATURE_MAX_BYTES)]


QUOTE_IMAGE_MAX_BYTES = 2_097_152


class QuoteImageUploadIn(BaseModel):
    content_type: Literal["image/png", "image/jpeg"]
    size_bytes: Annotated[int, Field(gt=0, le=QUOTE_IMAGE_MAX_BYTES)]


class SignatureConfirm(BaseModel):
    key: Annotated[str, StringConstraints(max_length=300)]


# --- terms library --------------------------------------------------------------------------


class TermsSnippetIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


class TermsSnippetOut(BaseModel):
    id: uuid.UUID
    title: str
    body: str
    position: int


class TermsOrderIn(BaseModel):
    """Every snippet's id, in the new order."""

    ids: Annotated[list[uuid.UUID], Field(max_length=100)]


# --- lock -----------------------------------------------------------------------------------


Passcode = Annotated[str, StringConstraints(pattern=r"^\d{4,8}$")]


class PasscodeSet(BaseModel):
    passcode: Passcode | None = Field(description="Null removes the passcode")
    current_passcode: Passcode | None = None


class PasscodeUnlock(BaseModel):
    passcode: Passcode


class LockStatus(BaseModel):
    passcode_set: bool
    unlocked_until: datetime | None


# How quotations show money: every price line by line, or only the total (Q4).
PriceDisplay = Literal["itemised", "total_only"]


class BillingSettings(BaseModel):
    auto_invoice_on_booking: bool = Field(
        description="Marking a booking as booked creates its invoice, which follows the booking total "
        "and collects its payments"
    )
    quote_price_display: PriceDisplay = Field(
        default="itemised",
        description="Quotations show prices line by line (itemised) or only the total; a quotation "
        "can override it",
    )


class BillingSettingsIn(BaseModel):
    auto_invoice_on_booking: bool
    quote_price_display: PriceDisplay | None = Field(
        default=None, description="Leave out to keep the current choice"
    )


# --- invoices -------------------------------------------------------------------------------


class LineIn(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    sac_code: Annotated[str, StringConstraints(pattern=r"^\d{4,8}$")] | None = None
    quantity: Annotated[int, Field(ge=1, le=10_000)] = 1
    unit_price_paise: Annotated[int, Field(ge=0, le=100_000_000_00)]
    gst_rate: TaxRate = 18


class InvoiceIn(BaseModel):
    business_profile_id: uuid.UUID | None = None
    client_id: uuid.UUID
    order_id: uuid.UUID | None = None
    quotation_id: uuid.UUID | None = None
    issue_date: date
    due_date: date | None = None
    place_of_supply: StateCode | None = Field(default=None, description="Defaults to the letterhead's state")
    tax_mode: TaxMode = TaxMode.EXCLUSIVE
    notes: Text500 | None = None
    lines: Annotated[list[LineIn], Field(min_length=1, max_length=50)]
    apply_payment_ids: Annotated[list[uuid.UUID], Field(max_length=50)] = Field(
        default_factory=list,
        description="On create: payments already received (not yet on an invoice) that count towards it",
    )

    @model_validator(mode="after")
    def _check(self) -> InvoiceIn:
        _check_state(self.place_of_supply)
        if self.due_date and self.due_date < self.issue_date:
            raise ValueError("Due date can't be before the issue date")
        return self


class LineOut(BaseModel):
    id: uuid.UUID
    description: str
    sac_code: str | None
    quantity: int
    unit_price_paise: int
    gst_rate: float
    taxable_paise: int
    tax_paise: int


# "credited": credit notes cover everything that was still owed, with nothing paid.
PaymentState = Literal["unpaid", "partial", "paid", "credited", "cancelled"]


class InvoiceSummary(BaseModel):
    id: uuid.UUID
    number: str
    issue_date: date
    due_date: date | None
    client_id: uuid.UUID
    client_name: str
    order_id: uuid.UUID | None
    total_paise: int
    paid_paise: int
    credited_paise: int = Field(description="Lowered by credit notes; still owed = total - credited - paid")
    status: InvoiceStatus
    payment_state: PaymentState


class InvoiceOut(InvoiceSummary):
    business_profile: ProfileOut
    quotation_id: uuid.UUID | None
    place_of_supply: str
    tax_mode: TaxMode
    notes: str | None
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    version: int
    lines: list[LineOut]
    created_at: datetime
    auto_managed: bool = Field(description="Made automatically and not edited by hand since")
    booking_changed: bool = Field(description="The booking total changed after this invoice was made")


class RevisionOut(BaseModel):
    version: int
    created_at: datetime
    total_paise: int
    snapshot: dict[str, object]


# --- payments -------------------------------------------------------------------------------


class RefundIn(BaseModel):
    amount_paise: Paise
    method: PaymentMethod
    paid_on: date
    reference: Text120 | None = None


class CreditNoteIn(BaseModel):
    full: bool = Field(default=False, description="Credit everything not yet credited on the invoice")
    amount_paise: Paise | None = Field(default=None, description="Tax included; required unless full")
    issue_date: date
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
    refund: RefundIn | None = Field(default=None, description="Money paid back to the client now, if any")


class CreditNoteOut(BaseModel):
    id: uuid.UUID
    number: str
    invoice_id: uuid.UUID
    issue_date: date
    reason: str
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int
    refund_paise: int
    refund_payment_id: uuid.UUID | None
    created_at: datetime


# About 8 MB of image once decoded; the server shrinks it to a 1600px JPEG.
ProofImage = Annotated[str, StringConstraints(max_length=11_000_000)]


class PaymentIn(BaseModel):
    client_id: uuid.UUID | None = Field(
        default=None, description="Required unless an invoice or booking is given"
    )
    order_id: uuid.UUID | None = None
    invoice_id: uuid.UUID | None = None
    business_profile_id: uuid.UUID | None = None
    amount_paise: Paise
    method: PaymentMethod
    paid_on: date
    reference: Text120 | None = None
    notes: Text500 | None = None
    payer_name: Text120 | None = Field(
        default=None, description="Who paid, when not the client (e.g. the bride's father); on the receipt"
    )
    submission_key: uuid.UUID | None = Field(
        default=None,
        description="A random id per form; sending the same one again returns the first payment",
    )
    proof_image: ProofImage | None = Field(
        default=None, description="Base64 PNG or JPEG: a screenshot or photo of the payment"
    )


class PaymentProofIn(BaseModel):
    image: ProofImage = Field(description="Base64 PNG or JPEG: a screenshot or photo of the payment")


class PaymentLinkIn(BaseModel):
    invoice_id: uuid.UUID | None = Field(description="Invoice this payment counts towards; null to unlink")


class PaymentOut(BaseModel):
    id: uuid.UUID
    receipt_number: str
    client_id: uuid.UUID
    client_name: str
    order_id: uuid.UUID | None
    invoice_id: uuid.UUID | None
    invoice_number: str | None
    amount_paise: int
    method: PaymentMethod
    paid_on: date
    reference: str | None
    notes: str | None
    payer_name: str | None = None
    voided: bool
    has_proof: bool = Field(default=False, description="A screenshot or photo of the payment is attached")
    created_at: datetime
    credit_note_id: uuid.UUID | None = Field(
        default=None, description="Set on a refund (a negative amount) paid back under this credit note"
    )


# --- expenses -------------------------------------------------------------------------------


class ExpenseIn(BaseModel):
    order_id: uuid.UUID | None = None
    category: ExpenseCategory
    amount_paise: Paise
    spent_on: date
    paid_to: Text120 | None = None
    crew_member_id: uuid.UUID | None = None
    membership_id: uuid.UUID | None = None
    method: PaymentMethod = PaymentMethod.CASH
    notes: Text500 | None = None
    supplier_id: uuid.UUID | None = None
    gst_paise: Annotated[int, Field(ge=0, le=100_000_000_00)] = Field(
        default=0, description="GST on the bill, inside the amount (input tax)"
    )
    bill_number: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = None
    custom_category_id: uuid.UUID | None = Field(
        default=None, description="One of the studio's own categories; the category is then saved as other"
    )

    @model_validator(mode="after")
    def _check(self) -> ExpenseIn:
        if self.crew_member_id and self.membership_id:
            raise ValueError("Pay either a crew member or a team member, not both")
        if self.custom_category_id is not None:
            self.category = ExpenseCategory.OTHER
        return self


class ExpenseOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID | None
    order_title: str | None
    category: ExpenseCategory
    amount_paise: int
    spent_on: date
    paid_to: str | None
    crew_member_id: uuid.UUID | None
    membership_id: uuid.UUID | None
    payee_name: str | None
    method: PaymentMethod
    notes: str | None
    supplier_id: uuid.UUID | None = None
    supplier_name: str | None = None
    gst_paise: int = 0
    bill_number: str | None = None
    custom_category_id: uuid.UUID | None = None
    custom_category_name: str | None = None
    created_at: datetime


# --- quotations ----------------------------------------------------------------------------


QuoteFileType = Literal["application/pdf", "image/jpeg", "image/png"]


class QuotationUploadIn(BaseModel):
    size_bytes: Annotated[int, Field(gt=0, le=10_485_760)]
    content_type: QuoteFileType = "application/pdf"


class UploadTicket(BaseModel):
    key: str
    upload_url: str
    method: str
    headers: dict[str, str]
    expires_in: int


class QuotationIn(BaseModel):
    """An uploaded quotation (PDF, JPG or PNG)."""

    client_id: uuid.UUID
    order_id: uuid.UUID | None = None
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    amount_paise: Paise | None = None
    key: Annotated[str, StringConstraints(max_length=300)]
    note: Text300 | None = None


class QuotationVersionIn(BaseModel):
    """A revised upload."""

    key: Annotated[str, StringConstraints(max_length=300)]
    note: Text300 | None = None
    amount_paise: Paise | None = None


# --- quotation maker ---------------------------------------------------------------------
#
# Shaped like a studio's package: the programs covered (each with what's included, e.g.
# "1 - Candid Photographer"), deliverables, one price for the whole event with a discount, add-ons
# priced separately, notes, payment terms and terms and conditions. Drafts may be incomplete;
# a quotation must be complete before it is sent (see documents.quote_problems).

Name120 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Line300 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Money = Annotated[int, Field(ge=0, le=100_000_000_00)]
Count = Annotated[int, Field(ge=1, le=999)]


class QuoteService(BaseModel):
    """What's included in a program, e.g. 1 x Traditional Photographer."""

    count: Count = 1
    name: Name120


class QuoteProgram(BaseModel):
    """A function covered. Linked to a booking function: its date, time and venue follow the booking
    while the quote is a draft and are frozen when it is sent."""

    function_id: uuid.UUID | None = None
    name: Name120
    event_date: date | None = None
    end_date: date | None = None
    time_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = None
    venue: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    services: Annotated[list[QuoteService], Field(max_length=30)] = Field(default_factory=list)
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    # Priced per function (QuoteContent.pricing == "per_function"): this function's price, or
    # `included` to print "Included" (e.g. later days of a single-price package).
    price_paise: Money | None = None
    included: bool = False


class QuoteDeliverable(BaseModel):
    count: Count = 1
    name: Line300


class QuoteAddOn(BaseModel):
    """Priced separately. Listed as optional unless `included` (the family chose it), which adds it
    to the total and to the invoice. `price_paise` is per `unit` (e.g. per sheet, per frame); the
    add-on costs price x quantity."""

    name: Name120
    price_paise: Money = 0
    unit: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)] | None = None
    quantity: Annotated[int, Field(ge=1, le=999)] = 1
    included: bool = False

    @property
    def amount_paise(self) -> int:
        return self.price_paise * self.quantity


QuoteSection = Literal[
    "programs", "deliverables", "complimentary", "price", "add_ons", "notes", "payment_terms", "terms"
]
QUOTE_SECTIONS: tuple[QuoteSection, ...] = (
    "programs",
    "deliverables",
    "complimentary",
    "price",
    "add_ons",
    "notes",
    "payment_terms",
    "terms",
)
Heading = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


# Accent colours a quotation may print in. The PDF is the studio's document, like a gallery theme, so it
# isn't bound to the app's palette; "brand" uses the studio's own brand colour (espresso if none).
QUOTE_ACCENTS: dict[str, str] = {
    "espresso": "#292421",
    "oxblood": "#351019",
    "burgundy": "#713f49",
    "navy": "#1f3a5f",
    "forest": "#2f4f3a",
    "teal": "#1d5c63",
    "gold": "#7a6238",
    "charcoal": "#3a3a3a",
}
QuoteAccent = Literal[
    "espresso", "oxblood", "burgundy", "navy", "forest", "teal", "gold", "charcoal", "brand"
]
BlockId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{1,12}$")]
# A section key, or "block:<id>" for one of the studio's own blocks.
OrderItem = Annotated[str, StringConstraints(pattern=r"^([a-z_]{1,20}|block:[a-z0-9]{1,12})$")]


class QuoteBlock(BaseModel):
    """Something the studio adds to the quotation anywhere among the sections: a heading, a paragraph,
    a divider line, empty space, or an image (uploaded with /quotations/images/upload)."""

    id: BlockId
    kind: Literal["heading", "text", "divider", "spacer", "image"]
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1500)] | None = None
    image_key: Annotated[str, StringConstraints(max_length=300)] | None = None
    align: Literal["left", "center", "right"] = "left"
    size: Literal["small", "normal", "large"] = "normal"


HexColour = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
DocLayout = Literal[
    "desk", "crest", "cover", "band", "margin", "letter", "summary", "compact", "editorial", "poster"
]
DocScheme = Literal["light", "tinted", "deep", "ivory", "contrast"]
DocFont = Literal["inter", "manrope", "jost", "cormorant", "playfair", "marcellus", "cinzel", "dm_serif"]
DocScript = Literal["none", "great_vibes", "alex_brush"]
DOC_TOKENS: tuple[str, ...] = (
    "paper",
    "ink",
    "ink_soft",
    "accent",
    "accent_ink",
    "head",
    "head_ink",
    "tint",
    "line",
)
DocToken = Literal["paper", "ink", "ink_soft", "accent", "accent_ink", "head", "head_ink", "tint", "line"]


class DocumentDesign(BaseModel):
    """The look of a document: a page layout, colours made from one brand colour, fonts and shapes.

    A template is a preset of these values. The sections, words and switches stay on QuoteLayout, so
    picking a template never changes the content. Colours given in `colours` replace the generated ones;
    every text colour is checked against its background (4.5:1) when the document is drawn."""

    preset: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,30}$")] | None = Field(
        default=None, description="The template this design started from (for the picker only)"
    )
    layout: DocLayout = "desk"
    brand: HexColour | None = Field(default=None, description="The one colour the palette is made from")
    scheme: DocScheme = "light"
    colours: dict[DocToken, HexColour] = Field(
        default_factory=dict, description="The studio's own colour for single tokens"
    )
    heading_font: DocFont = "cormorant"
    body_font: DocFont = "inter"
    script_font: DocScript = Field(default="none", description="The couple's names in a script face")
    heading_case: Literal["as_typed", "capitals"] = "as_typed"
    scale: Literal["small", "regular", "large"] = "regular"
    table: Literal["lines", "boxed", "striped", "open"] = "lines"
    total: Literal["solid", "outline", "bar"] = "bar"
    corners: Literal["square", "soft", "round"] = "soft"
    spacing: Literal["compact", "regular", "airy"] = "regular"
    rules: Literal["none", "thin", "double"] = "thin"
    ornament: Literal["none", "divider", "monogram"] = "none"
    cover_image_key: Annotated[str, StringConstraints(max_length=300)] | None = Field(
        default=None, description="Cover photo for the cover and crest layouts (a quotation image key)"
    )
    greeting: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = Field(
        default=None, description='The letter layout\'s opening, e.g. "Dear Priya and Arjun,"'
    )


class DocumentTemplate(BaseModel):
    id: str
    name: str
    group: Literal["wedding", "modern", "minimal", "formal"]
    description: str
    design: DocumentDesign


class DocumentPaletteIn(BaseModel):
    brand: HexColour


class DocumentPalette(BaseModel):
    scheme: DocScheme
    label: str
    colours: dict[DocToken, str]


class QuoteLayout(BaseModel):
    """How the quotation prints: the studio's design choices, kept with each version so a sent one
    keeps them."""

    # Print order of the sections and the studio's blocks after the header. Missing sections keep their
    # default place at the end; unknown entries are dropped.
    order: Annotated[list[OrderItem], Field(max_length=24)] = Field(
        default_factory=lambda: [str(s) for s in QUOTE_SECTIONS]
    )
    hidden: Annotated[list[QuoteSection], Field(max_length=8)] = Field(default_factory=list)
    # The studio's own words for section headings, e.g. "What we cover" for "Programs covered".
    headings: dict[QuoteSection, Heading] = Field(default_factory=dict)
    blocks: Annotated[list[QuoteBlock], Field(max_length=12)] = Field(default_factory=list)
    program_columns: Literal[1, 2] = 2
    show_program_details: bool = Field(default=True, description="Dates, times and venues under each program")
    show_line_prices: bool = Field(
        default=True,
        description="Add-on prices line by line. Off: chosen add-ons fold into the package price and "
        "optional ones show without prices.",
    )
    show_discount: bool = Field(
        default=True, description="Off: the price shows after discount, as one figure"
    )
    style: Literal["classic", "compact"] = "classic"
    closing_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    # Look and page.
    accent: QuoteAccent = "espresso"
    font: Literal["sans", "serif"] = "sans"
    page_size: Literal["a4", "letter"] = "a4"
    margins: Literal["narrow", "normal", "wide"] = "normal"
    # Header.
    logo: Literal["left", "center", "none"] = "left"
    title_text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)] | None = Field(
        default=None, description='The big word in the header; "QUOTATION" when empty'
    )
    show_contact: bool = Field(default=True, description="Address, phone, email and GSTIN in the header")
    show_links: bool = Field(default=True, description="The studio's social links in the header")
    # Footer.
    show_bank: bool = Field(default=True, description="The letterhead's bank details")
    show_signature: bool = Field(default=True, description="The letterhead's signature image")
    show_footer: bool = Field(
        default=True, description='"This is a quotation, not a tax invoice" and validity'
    )
    # The template look. None: older quotations, drawn from accent / font / style above.
    design: DocumentDesign | None = None

    @model_validator(mode="after")
    def _complete_order(self) -> QuoteLayout:
        blocks = {f"block:{b.id}" for b in self.blocks}
        if len(blocks) != len(self.blocks):
            raise ValueError("Each block needs its own id")
        keep = [x for x in dict.fromkeys(self.order) if x in QUOTE_SECTIONS or x in blocks]
        keep += [s for s in QUOTE_SECTIONS if s not in keep]
        keep += [b for b in (f"block:{b.id}" for b in self.blocks) if b not in keep]
        self.order = keep
        return self


InvoiceSection = Literal["notes", "bank", "upi", "signature"]
INVOICE_SECTIONS: tuple[InvoiceSection, ...] = ("notes", "bank", "upi", "signature")
Label40 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class InvoiceLabels(BaseModel):
    description: Label40 = "Description"
    quantity: Label40 = "Qty"
    rate: Label40 = "Rate"
    taxable: Label40 = "Taxable"
    tax: Label40 = "Tax"


class InvoiceLayout(BaseModel):
    """How the studio's invoices print: colour, page, column labels and which parts show, in order."""

    accent: QuoteAccent = "espresso"
    page_size: Literal["a4", "letter"] = "a4"
    margins: Literal["narrow", "normal", "wide"] = "normal"
    title_text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = Field(
        default=None, description="Replaces INVOICE (a GST tax invoice always says TAX INVOICE)"
    )
    labels: InvoiceLabels = Field(default_factory=InvoiceLabels)
    show_sac: bool = True
    show_quantity: bool = True
    show_tax_columns: bool = True
    show_received: bool = Field(default=True, description="Received and Balance due under the total")
    order: Annotated[list[InvoiceSection], Field(max_length=4)] = Field(
        default_factory=lambda: list(INVOICE_SECTIONS)
    )
    hidden: Annotated[list[InvoiceSection], Field(max_length=4)] = Field(default_factory=list)
    footer_text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    design: DocumentDesign | None = Field(
        default=None, description="A document template's look; none keeps the classic invoice"
    )

    @model_validator(mode="after")
    def _complete(self) -> InvoiceLayout:
        seen = list(dict.fromkeys(self.order))
        self.order = seen + [s for s in INVOICE_SECTIONS if s not in seen]
        self.hidden = list(dict.fromkeys(self.hidden))
        return self


class InvoiceDesign(BaseModel):
    layout: InvoiceLayout


class QuoteLayoutDefault(BaseModel):
    layout: QuoteLayout | None = Field(
        default=None, description="New quotations start with this design; null goes back to ours"
    )


class QuoteContent(BaseModel):
    version: Literal[2] = 2
    layout: QuoteLayout = Field(default_factory=QuoteLayout)
    # The letterhead (business profile) to print it under; none means the studio's default one.
    business_profile_id: uuid.UUID | None = None
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    bride_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    groom_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    intro: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
    programs: Annotated[list[QuoteProgram], Field(max_length=30)] = Field(default_factory=list)
    deliverables: Annotated[list[QuoteDeliverable], Field(max_length=40)] = Field(default_factory=list)
    complimentary: Annotated[list[QuoteDeliverable], Field(max_length=20)] = Field(default_factory=list)
    package_price_paise: Money = 0
    # "package": one price for the event. "per_function": each function has its own price and the
    # package price is their sum (worked out here, so totals, invoices and PDFs follow).
    pricing: Literal["package", "per_function"] = "package"
    discount_mode: Literal["amount", "percent"] = "amount"
    discount_paise: Money = 0
    discount_percent: Annotated[float, Field(ge=0, le=100)] = 0
    gst_rate: TaxRate = 18
    tax_mode: TaxMode = TaxMode.EXCLUSIVE
    add_ons: Annotated[list[QuoteAddOn], Field(max_length=40)] = Field(default_factory=list)
    notes: Annotated[list[Line300], Field(max_length=20)] = Field(default_factory=list)
    # Payment policy and terms come from the business profile and are copied in when the version is
    # sent, so a sent quotation keeps its wording. The maker doesn't edit them.
    payment_terms: Annotated[list[Line300], Field(max_length=20)] = Field(default_factory=list)
    terms: Annotated[str, StringConstraints(strip_whitespace=True, max_length=6000)] | None = None
    # Terms picked from the studio's terms library, in print order. None prints the letterhead's
    # terms. The text is copied into `terms` when the version is sent.
    terms_snippet_ids: Annotated[list[uuid.UUID], Field(max_length=30)] | None = None
    valid_until: date | None = None
    # Itemised or total-only prices on the PDF, web quote, WhatsApp text and invoice lines. None
    # follows the studio's billing setting; sending fills it in, so a sent version keeps its choice.
    price_display: PriceDisplay | None = None

    @model_validator(mode="after")
    def _discount(self) -> QuoteContent:
        """Keeps the discount amount and percentage in step (of the package price), whichever the
        studio typed."""
        if self.pricing == "per_function":
            self.package_price_paise = sum(p.price_paise or 0 for p in self.programs if not p.included)
        price = self.package_price_paise
        if self.discount_mode == "percent":
            self.discount_paise = (2 * price * hundredths(self.discount_percent) + 10_000) // 20_000
        else:
            if self.discount_paise > price:
                raise ValueError("The discount can't be more than the package price")
            self.discount_percent = (
                float(
                    (Decimal(self.discount_paise * 100) / Decimal(price)).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                )
                if price
                else 0
            )
        return self


def hundredths(percent: float) -> int:
    """A percentage in hundredths, rounded half up (Python's round() rounds halves to even, the
    maker's JavaScript rounds them up; both must agree on the discount)."""
    return int((Decimal(str(percent)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


class QuoteTotals(BaseModel):
    package_paise: int
    discount_paise: int
    add_ons_paise: int  # add-ons the family chose (included in the total)
    taxable_paise: int
    gst_paise: int
    total_paise: int


class QuotationBuildIn(BaseModel):
    """Starts a quotation in the maker, filled in from the booking."""

    order_id: uuid.UUID
    copy_from: uuid.UUID | None = Field(
        default=None,
        description="Another quotation to start from: its items, price, add-ons, notes, terms and layout. "
        "Dates, venues and names still come from this booking.",
    )


class QuotationDraftIn(BaseModel):
    content: QuoteContent


class QuotationDuplicateIn(BaseModel):
    """Copies a quotation into another booking as a new draft."""

    order_id: uuid.UUID = Field(
        description="The booking to copy into. Its functions, dates and names are used; the packages, "
        "prices, add-ons, design and notes come from the quotation"
    )


class QuotationExtendIn(BaseModel):
    valid_until: date = Field(description="The new last day the family can accept the sent quotation")


class QuoteNudgeOut(BaseModel):
    """A reminder about a quotation that is about to expire, ready to send from the studio's own
    WhatsApp (no template message)."""

    message: str
    whatsapp_url: str
    share_url: str
    valid_until: date | None


class QuotationReviseIn(BaseModel):
    """A new version after the quote was sent. `refresh_from_booking` re-reads the functions,
    dates and venues from the booking (prices and items are kept). With `keep_draft`, an unsent
    draft is kept as its own version too (named by `note`) and editing continues in a copy."""

    refresh_from_booking: bool = True
    note: Text300 | None = None
    keep_draft: bool = False


class QuotationVersionOut(BaseModel):
    version: int
    kind: QuoteKind
    file_size: int
    note: str | None
    created_at: datetime
    sent_at: datetime | None
    total_paise: int | None
    download_url: str


class QuotationOut(BaseModel):
    id: uuid.UUID
    # "QT-0007"; quotations made before numbering have none.
    number: str | None = None
    title: str
    client_id: uuid.UUID
    client_name: str
    order_id: uuid.UUID | None
    amount_paise: int | None
    current_version: int
    accepted_version: int | None
    # The family clicked Accept on the share link (not a signature).
    client_accepted_version: int | None = None
    client_accepted_at: datetime | None = None
    # When the quotation was counted as one of the year's web quotes (null: its link shows the PDF on
    # plans with a web quote limit).
    web_quote_at: datetime | None = None
    client_accepted_name: str | None = None
    # Changes the family asked for from the share page, newest first.
    client_comments: list[QuoteCommentOut] = []
    versions: list[QuotationVersionOut]
    invoice_ids: list[uuid.UUID]
    # The latest version is a draft made in the app: it can be edited in place.
    editable: bool
    # Content of the latest made-in-app version (for the editor), with live booking details
    # while it is a draft.
    content: QuoteContent | None
    totals: QuoteTotals | None
    # The booking changed after the latest version was made (only for sent or uploaded versions).
    out_of_date: list[str]
    # Until when the family can accept the sent quotation (the studio can extend it), and whether
    # that day has passed without the quotation being accepted.
    valid_until: date | None = None
    expired: bool = False
    # The price display the latest version uses: its own choice, else the studio's setting.
    price_display: PriceDisplay = "itemised"
    created_at: datetime
    updated_at: datetime


class QuoteInvoiceLines(BaseModel):
    """Invoice lines from the accepted (or latest) made-in-app version."""

    tax_mode: TaxMode
    lines: list[LineIn]
    business_profile_id: uuid.UUID | None = None


# --- share links ---------------------------------------------------------------------------


class ReminderOut(BaseModel):
    """A polite payment reminder, ready to send from the studio's own WhatsApp."""

    message: str
    whatsapp_url: str = Field(description="wa.me link with the message; to the client's number when known")
    share_url: str
    balance_paise: int


class ShareIn(BaseModel):
    document_type: ShareDocument
    document_id: uuid.UUID


class ShareOut(BaseModel):
    id: uuid.UUID
    document_type: ShareDocument
    document_id: uuid.UUID
    # What to send the client: a quotation's page with an Accept button, else the PDF itself.
    url: str
    pdf_url: str
    # Quotations: the WhatsApp text to send with the link (prices itemised or total only).
    message: str | None = None
    created_at: datetime
    expires_at: datetime
    open_count: int
    last_opened_at: datetime | None


class ShareInfo(BaseModel):
    """What a share link opens, for the public page around the document."""

    white_label: bool = Field(default=False, description="The studio hides Studio Slate on client pages")

    document_type: ShareDocument
    studio_name: str
    title: str
    pdf_url: str
    payment_summary: str | None = None
    upi_link: str | None = None
    bank_details: str | None = None
    # Quotations only: its number, the version shown and whether the family can still accept it.
    number: str | None = None
    version: int | None = None
    can_accept: bool = False
    # Quotations: the last day it can be accepted, and whether that has passed (Accept is then off).
    valid_until: date | None = None
    expired: bool = False
    accepted_version: int | None = None
    accepted_at: datetime | None = None
    accepted_name: str | None = None
    # Changes the family asked for on this page, oldest first.
    comments: list[QuoteCommentOut] = []
    # Booking links, and quotation links once the booking is confirmed: the family's wedding tracker.
    tracking: WeddingTracking | None = None
    web_quote: WebQuote | None = None


class QuoteCommentOut(BaseModel):
    id: uuid.UUID
    version: int
    name: str
    body: str
    created_at: datetime


class QuoteCommentIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=2000)]


class AgreeIn(BaseModel):
    version: int = Field(ge=1, description="A sent version: usually the one the family accepted")


class ShareAcceptIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


# --- ledger and summary --------------------------------------------------------------------


class LedgerEntry(BaseModel):
    date: date
    kind: Literal["invoice", "booking", "payment", "refund", "credit_note"]
    reference: str
    description: str
    debit_paise: int
    credit_paise: int
    balance_paise: int
    document_id: uuid.UUID


class LedgerOut(BaseModel):
    client_id: uuid.UUID
    client_name: str
    invoiced_paise: int
    agreed_paise: int = Field(description="Agreed totals of booked bookings without an invoice yet")
    received_paise: int = Field(description="Payments less refunds")
    credited_paise: int = Field(description="Taken off invoices by credit notes")
    balance_paise: int = Field(description="Negative when the client has paid ahead (in credit)")
    entries: list[LedgerEntry]


class MonthTrend(BaseModel):
    month: str = Field(description="Calendar month, YYYY-MM")
    invoiced_paise: int
    received_paise: int
    expenses_paise: int


class SummaryOut(BaseModel):
    start: date
    end: date
    invoiced_paise: int
    received_paise: int
    expenses_paise: int
    outstanding_paise: int = Field(description="All issued invoices minus payments against them")


class ExpenseFilter(BaseModel):
    order_id: uuid.UUID | None = None
    category: ExpenseCategory | None = None

    @field_validator("category")
    @classmethod
    def _noop(cls, v: ExpenseCategory | None) -> ExpenseCategory | None:
        return v


class ProofIn(BaseModel):
    submission_key: uuid.UUID
    amount_paise: Paise
    paid_on: date
    method: Literal["upi", "bank_transfer", "card", "cheque", "cash", "other"]
    reference: Text120 | None = None
    screenshot: Annotated[str, Field(max_length=1_400_000)] | None = None

    @model_validator(mode="after")
    def has_evidence(self) -> ProofIn:
        if not self.reference and not self.screenshot:
            raise ValueError("Provide a transaction reference or a screenshot.")
        return self


class ProofOut(BaseModel):
    id: uuid.UUID
    amount_paise: int
    paid_on: date
    method: str
    reference: str | None
    status: str
    has_image: bool
    payment_id: uuid.UUID | None


class ReviewProof(BaseModel):
    decision: Literal["approve", "decline"]


class ReviewPaymentReport(BaseModel):
    """Approve or decline the family's "I've paid". On approval the studio may correct what the
    family typed (or what Read with AI drafted); the corrected values are what gets recorded."""

    decision: Literal["approve", "decline"]
    amount_paise: Paise | None = None
    paid_on: date | None = None
    reference: Text120 | None = None
    payer_name: Text120 | None = Field(
        default=None, description="Printed on the receipt; default: the reporter"
    )


# --- payment plans and the family's tracking link -------------------------------------------

PlanStatus = Literal["paid", "part_paid", "due", "overdue"]
ReportMethod = Literal["upi", "bank_transfer", "card", "cheque", "cash", "other"]


# --- reminders that follow the plan, and saved plans (beat-Wedza B1, B8) ----------------------

ReminderOffset = Annotated[int, Field(ge=-30, le=60)]


class ReminderRule(BaseModel):
    """When an unpaid instalment gets a reminder: days from its due date (negative = before), then
    every week after the last one, `weekly_after` times. Stops once the instalment is paid."""

    enabled: bool = True
    offsets: Annotated[list[ReminderOffset], Field(min_length=1, max_length=6)] = Field(
        default_factory=lambda: [-3, 0, 3]
    )
    weekly_after: int = Field(default=2, ge=0, le=8)
    auto_send: bool = Field(
        default=False,
        description="Also send each reminder as a WhatsApp template message (paid, capped per month)",
    )

    @field_validator("offsets")
    @classmethod
    def _sorted(cls, v: list[int]) -> list[int]:
        return sorted(set(v))


class ReminderRuleOut(ReminderRule):
    auto_cap: int = Field(
        description="Automatic messages allowed this month on the studio's plan; 0: not offered"
    )
    auto_used: int = Field(description="Automatic messages sent this calendar month")
    whatsapp_ready: bool = Field(description="False while WhatsApp sending is switched off")


ReminderStatus = Literal["ready", "sent", "auto_sent", "dismissed", "stopped"]


class PaymentReminderOut(BaseModel):
    """A reminder for one instalment. A ready one is a draft the studio sends from its own WhatsApp."""

    id: uuid.UUID
    order_id: uuid.UUID
    order_title: str
    client_name: str
    phone: str | None = Field(description="The client's (or couple's) number for the WhatsApp draft")
    plan_item_id: uuid.UUID
    plan_label: str
    due_on: date | None
    remind_on: date
    when: str = Field(description="The rule step in words, e.g. '3 days before'")
    amount_paise: int = Field(description="Still due on the instalment now")
    status: ReminderStatus
    sent_at: datetime | None
    tracking_url: str | None = Field(description="The family's booking link, when one is live")
    upi_link: str | None = Field(description="UPI link for exactly this amount (India)")


PresetAnchor = Literal["booking", "before_first", "after_last", "delivery"]


class PresetPart(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    percent: int = Field(ge=1, le=100)
    anchor: PresetAnchor = Field(
        description="booking: from the day it's applied · before_first: days before the first function "
        "· after_last: days after the last function · delivery: no fixed date"
    )
    days: int = Field(default=0, ge=0, le=365)


class PlanPreset(BaseModel):
    id: uuid.UUID | None = Field(default=None, description="Empty when adding a new preset")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    parts: Annotated[list[PresetPart], Field(min_length=1, max_length=12)]

    @model_validator(mode="after")
    def _adds_up(self) -> PlanPreset:
        if sum(p.percent for p in self.parts) != 100:
            raise ValueError("The parts must add up to 100%.")
        return self


class PlanPresetsIn(BaseModel):
    presets: Annotated[list[PlanPreset], Field(max_length=10)]


class ApplyPresetIn(BaseModel):
    preset_id: uuid.UUID


class PlanItemIn(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    due_on: date | None = Field(default=None, description="Empty: no fixed date")
    amount_paise: Paise


class PaymentPlanIn(BaseModel):
    items: Annotated[list[PlanItemIn], Field(max_length=12)]


class PlanItemOut(BaseModel):
    id: uuid.UUID
    label: str
    due_on: date | None
    amount_paise: int
    paid_paise: int = Field(description="Received money filled into the items in due order")
    status: PlanStatus


class PaymentReportOut(BaseModel):
    id: uuid.UUID
    plan_item_id: uuid.UUID | None
    plan_label: str | None
    name: str
    amount_paise: int
    paid_on: date
    method: str
    reference: str | None
    status: Literal["pending", "approved", "declined"]
    has_image: bool
    payment_id: uuid.UUID | None
    created_at: datetime
    duplicate: str | None = Field(
        default=None, description="Set when another payment or report has the same reference (UTR)"
    )


class PaymentPlanOut(BaseModel):
    items: list[PlanItemOut]
    planned_paise: int
    total_paise: int = Field(description="The booking total; the plan should add up to it")
    received_paise: int
    reports: list[PaymentReportOut]
    reminders: list[PaymentReminderOut] = Field(
        default_factory=list, description="Reminders ready to send, then the latest ones already sent"
    )


class PaymentReportIn(BaseModel):
    """The family's "I've paid". A reference or a screenshot is needed unless it was cash."""

    submission_key: uuid.UUID
    plan_item_id: uuid.UUID | None = None
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    amount_paise: Paise
    paid_on: date
    method: ReportMethod
    reference: Text120 | None = None
    screenshot: Annotated[str, Field(max_length=1_400_000)] | None = None

    @model_validator(mode="after")
    def has_evidence(self) -> PaymentReportIn:
        if self.method != "cash" and not self.reference and not self.screenshot:
            raise ValueError("Add the transaction reference or a screenshot.")
        return self


class TrackFunction(BaseModel):
    name: str
    event_date: date | None
    tentative: bool
    time: str | None
    venue: str | None
    map_url: str | None


class TrackDocument(BaseModel):
    kind: Literal["quotation", "invoice", "receipt", "booking"]
    label: str
    detail: str | None = None
    amount_paise: int | None = None
    url: str


class TrackDeliverable(BaseModel):
    name: str
    status: str
    status_label: str
    due_on: date | None
    note: str | None
    link: str | None


class TrackReport(BaseModel):
    plan_label: str | None
    amount_paise: int
    paid_on: date
    status: Literal["pending", "approved", "declined"]


class TrackReview(BaseModel):
    """The family's own review, as the tracking page shows it back to them."""

    name: str
    rating: int
    text: str | None
    status: Literal["pending", "approved", "hidden"]


class WeddingTracking(BaseModel):
    """What the family sees on its booking link: schedule, money, documents and delivery."""

    title: str
    couple: str | None
    number: str
    status: Literal["quoted", "confirmed", "completed", "cancelled", "declined"]
    country: str
    first_date: date | None
    functions: list[TrackFunction]
    studio_phone: str | None
    studio_email: str | None
    total_paise: int
    received_paise: int
    balance_paise: int
    plan: list[PlanItemOut]
    reports: list[TrackReport]
    upi_id: str | None
    upi_link: str | None = Field(default=None, description="UPI link for the next amount due (India)")
    upi_qr: str | None = Field(default=None, description="QR of upi_link as a PNG data URI")
    upi_amount_paise: int | None = Field(default=None, description="The exact amount upi_link asks for")
    upi_label: str | None = Field(default=None, description="The instalment upi_link pays, if any")
    bank_details: str | None
    documents: list[TrackDocument]
    deliverables: list[TrackDeliverable]
    gallery_url: str | None
    review_url: str | None
    can_review: bool = Field(
        default=False, description="Photos are delivered, so the family can leave a review"
    )
    my_review: TrackReview | None = None


# --- the portfolio-style web quote (paid plans; owner decision 2026-12-06) ------------------------


class WebFont(BaseModel):
    family: str
    weight: int
    style: str
    url: str


class WebProgram(BaseModel):
    name: str
    when: str | None = None
    venue: str | None = None
    services: list[str] = Field(default_factory=list)
    note: str | None = None
    price: str | None = None


class WebSection(BaseModel):
    key: str  # programs, price, deliverables, complimentary, notes, payment_terms, terms, add_ons, text
    title: str = ""
    suffix: str = ""
    items: list[str] = Field(default_factory=list)


class WebMoney(BaseModel):
    label: str
    amount: str
    total: bool = False
    negative: bool = False


class WebQuote(BaseModel):
    """The sent quotation as a themed web page: the same design and words as its PDF."""

    layout: DocLayout
    scheme: DocScheme
    colours: dict[str, str]
    fonts: list[WebFont]
    heading_family: str
    body_family: str
    script_family: str | None = None
    capitals: bool = False
    studio_name: str
    title: str
    couple: str | None = None
    dates: str = ""
    client_name: str
    greeting: str | None = None
    intro: str | None = None
    valid_until: date | None = None
    cover_url: str | None = None
    programs: list[WebProgram] = Field(default_factory=list)
    flow: list[WebSection] = Field(default_factory=list)
    money: list[WebMoney] = Field(default_factory=list)
    money_notes: list[str] = Field(default_factory=list)
    total: str
