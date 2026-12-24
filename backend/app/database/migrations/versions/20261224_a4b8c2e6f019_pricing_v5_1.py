"""Pricing v5.1 (owner approved 2026-12-24): a taste of the web quote and automatic payment
reminders on Basic, and the Spotlight 10 and 20-more-weddings add-on packs

- New plan limits `web_quotes_per_year` and `auto_payment_reminders_per_month`: Basic 3 and 20,
  Free and Starter 0, Premium and Signature unlimited (null). Basic gets both features, counted.
- `quotations.web_quote_at`: when a quotation first went out as a web quote (what the yearly limit
  counts). Quotations already sent keep showing on plans without a limit.
- `subscriptions.extra_weddings`: bought weddings, used after the plan's yearly weddings; never expire.
- Packs `spotlight_10` and `weddings_20` are seeded without prices; the admin sets them in /admin.

Revision ID: a4b8c2e6f019
Revises: 9e3a7c2d5f18
Create Date: 2026-12-24 10:00:00
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a4b8c2e6f019"
down_revision: str | None = "9e3a7c2d5f18"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# plan code -> (web_quotes_per_year, auto_payment_reminders_per_month); None = unlimited
_LIMITS = {
    "free": (0, 0),
    "starter": (0, 0),
    "basic": (3, 20),
    "premium": (None, None),
    "signature": (None, None),
}
_PACKS = [
    ("spotlight_10", "Spotlight 10 events", 10, "spotlight"),
    ("weddings_20", "20 more weddings", 20, "weddings"),
]


def upgrade() -> None:
    op.add_column("quotations", sa.Column("web_quote_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "subscriptions", sa.Column("extra_weddings", sa.Integer(), server_default=sa.text("0"), nullable=False)
    )
    for code, (quotes, reminders) in _LIMITS.items():
        limits = {"web_quotes_per_year": quotes, "auto_payment_reminders_per_month": reminders}
        op.execute(
            sa.text("UPDATE plans SET limits = limits || CAST(:limits AS jsonb) WHERE code = :code").bindparams(
                limits=json.dumps(limits), code=code
            )
        )
    # Basic gets a counted taste of both; Free and Starter stay locked.
    op.execute(
        sa.text(
            "UPDATE plans SET features = features || "
            "'{\"web_quote\": true, \"auto_payment_reminders\": true}'::jsonb WHERE code = 'basic'"
        )
    )
    for code, name, events, kind in _PACKS:
        op.execute(
            sa.text(
                "INSERT INTO ai_packs (id, code, name, events, kind, price_paise, price_placeholder, is_public,"
                " created_at, updated_at) VALUES (gen_random_uuid(), :code, :name, :events, :kind, NULL, false,"
                " true, now(), now()) ON CONFLICT (code) DO NOTHING"
            ).bindparams(code=code, name=name, events=events, kind=kind)
        )


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM ai_packs WHERE code IN ('spotlight_10', 'weddings_20')"))
    op.execute(
        sa.text(
            "UPDATE plans SET features = features || "
            "'{\"web_quote\": false, \"auto_payment_reminders\": false}'::jsonb WHERE code = 'basic'"
        )
    )
    op.execute(
        sa.text("UPDATE plans SET limits = limits - 'web_quotes_per_year' - 'auto_payment_reminders_per_month'")
    )
    op.drop_column("subscriptions", "extra_weddings")
    op.drop_column("quotations", "web_quote_at")
