"""AI credits: a non-expiring add-on balance per studio, an add-on pack, and who may buy it

One AI credit is one model call (assistant chat, AI search, Fill with AI). Monthly credits come
from the plan's `ai_fill_per_month` limit; add-on credits are spent after them. The pack is seeded
without a price: the platform admin sets it in /admin, and a pack without a price isn't on sale.

Revision ID: 9e3a7c2d5f18
Revises: 8d2f6a1b4c90
Create Date: 2026-12-23 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9e3a7c2d5f18"
down_revision: str | None = "8d2f6a1b4c90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Plans whose studios may buy extra AI credits (Free and Starter upgrade instead).
_ADDON_PLANS = ("basic", "premium", "signature", "studio", "studio_ai")


def upgrade() -> None:
    op.add_column(
        "subscriptions", sa.Column("ai_addon_credits", sa.Integer(), server_default=sa.text("0"), nullable=False)
    )
    op.add_column(
        "ai_packs", sa.Column("kind", sa.String(20), server_default=sa.text("'spotlight'"), nullable=False)
    )
    op.execute(
        sa.text(
            "INSERT INTO ai_packs (id, code, name, events, kind, price_paise, price_placeholder, is_public,"
            " created_at, updated_at) VALUES (gen_random_uuid(), 'assistant_500', '500 AI credits', 500,"
            " 'assistant', NULL, false, true, now(), now()) ON CONFLICT (code) DO NOTHING"
        )
    )
    op.execute(
        sa.text(
            "UPDATE plans SET features = features || '{\"ai_credit_addon\": true}'::jsonb WHERE code = ANY(:codes)"
        ).bindparams(sa.bindparam("codes", value=list(_ADDON_PLANS), type_=sa.ARRAY(sa.String())))
    )


def downgrade() -> None:
    op.execute(sa.text("UPDATE plans SET features = features - 'ai_credit_addon'"))
    op.execute(sa.text("DELETE FROM ai_packs WHERE kind = 'assistant'"))
    op.drop_column("ai_packs", "kind")
    op.drop_column("subscriptions", "ai_addon_credits")
