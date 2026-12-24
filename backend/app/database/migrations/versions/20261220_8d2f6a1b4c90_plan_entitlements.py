"""plan entitlements: features and limits per plan, add-ons, usage counters, five plans

Seeds Free, Starter, Basic, Premium and Signature with the owner-approved features and limits
(founder/pricing.md section 3, runs 4c/4d). Prices are never written here: the platform admin sets
them in /admin, and a plan without a price isn't on sale. The older "studio" and "studio_ai" plans
are hidden, and their studios move to Basic and Premium.

Revision ID: 8d2f6a1b4c90
Revises: 7c1e5b9d3a42
Create Date: 2026-12-20 10:00:00
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "8d2f6a1b4c90"
down_revision: str | None = "7c1e5b9d3a42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ALL = [
    "document_builder", "web_quote", "enquiry_followups", "auto_payment_reminders",
    "auto_selection_reminders", "finance_reports", "team_logins", "team_roles", "crew_post_roles",
    "crew_payouts", "cost_sheet", "desktop_app", "desktop_ai_edit", "white_label", "client_branding",
    "own_domain",
]  # fmt: skip
_STARTER = {"team_logins"}
_BASIC = _STARTER | {"team_roles", "desktop_app"}
_PREMIUM = set(_ALL) - {"own_domain"}
_SIGNATURE = set(_ALL)

# code, name, description, sort, max_active_events, gallery_days, features, limits
_PLANS = [
    ("free", "Free", "Try it on one real wedding", 1, 5, 30, set(),
     (1, 1, 0, 20)),
    ("starter", "Starter", "Bookings and billing for a new studio", 2, None, 365, _STARTER,
     (2, 0, 0, 20)),
    ("basic", "Basic", "Runs a 1-2 person studio well", 3, None, 365, _BASIC,
     (20, 5, 100, 50)),
    ("premium", "Premium", "Look premium and get paid without chasing", 4, None, 365, _PREMIUM,
     (60, 25, 500, 300)),
    ("signature", "Signature", "For big studios, 100+ weddings", 5, None, 365, _SIGNATURE,
     (None, 100, 1500, 1000)),
]  # fmt: skip
_LIMIT_KEYS = ("weddings_per_year", "spotlight_events_per_year", "whatsapp_auto_per_month", "ai_fill_per_month")


def _features(included: set[str]) -> str:
    return json.dumps({k: k in included for k in _ALL})


def _limits(values: tuple[int | None, ...]) -> str:
    return json.dumps(dict(zip(_LIMIT_KEYS, values, strict=True)))


def upgrade() -> None:
    op.add_column("plans", sa.Column("features", postgresql.JSONB(), nullable=False, server_default="{}"))
    op.add_column("plans", sa.Column("limits", postgresql.JSONB(), nullable=False, server_default="{}"))
    op.add_column("subscriptions", sa.Column("addons", postgresql.JSONB(), nullable=False, server_default="[]"))
    op.add_column("galleries", sa.Column("first_published_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("galleries", sa.Column("ai_enabled_at", sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE galleries SET first_published_at = created_at WHERE published")
    op.execute("UPDATE galleries SET ai_enabled_at = created_at WHERE ai_enabled")
    op.create_table(
        "usage_counters",
        sa.Column("studio_id", sa.Uuid(), nullable=False),
        sa.Column("metric", sa.String(length=40), nullable=False),
        sa.Column("period", sa.String(length=7), nullable=False),
        sa.Column("used", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(
            ["studio_id"], ["studios.id"], name=op.f("fk_usage_counters_studio_id_studios"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("studio_id", "metric", "period", name=op.f("pk_usage_counters")),
    )

    bind = op.get_bind()
    for code, name, description, sort, max_events, days, included, limits in _PLANS:
        bind.execute(
            sa.text(
                """
                INSERT INTO plans (id, code, name, description, interval, max_active_events,
                                   ai_events_included, gallery_days, is_public, sort_order,
                                   features, limits, created_at, updated_at)
                VALUES (gen_random_uuid(), :code, :name, :description, 'year', :max_events, 0, :days,
                        true, :sort, CAST(:features AS jsonb), CAST(:limits AS jsonb), now(), now())
                ON CONFLICT (code) DO UPDATE
                  SET features = EXCLUDED.features, limits = EXCLUDED.limits,
                      sort_order = EXCLUDED.sort_order, is_public = true
                """
            ),
            {
                "code": code,
                "name": name,
                "description": description,
                "sort": sort,
                "max_events": max_events,
                "days": days,
                "features": _features(included),
                "limits": _limits(limits),
            },
        )
    # The older plans keep working for anyone still pointed at them, with the matching new plan's
    # entitlements, but leave the catalogue; their studios move to the new plan.
    for old, new in (("studio", "basic"), ("studio_ai", "premium")):
        bind.execute(
            sa.text(
                "UPDATE plans o SET features = n.features, limits = n.limits, is_public = false "
                "FROM plans n WHERE o.code = :old AND n.code = :new"
            ),
            {"old": old, "new": new},
        )
        for column in ("plan_id", "pending_plan_id", "scheduled_plan_id"):
            bind.execute(
                sa.text(
                    f"UPDATE subscriptions SET {column} = (SELECT id FROM plans WHERE code = :new) "  # noqa: S608
                    f"WHERE {column} = (SELECT id FROM plans WHERE code = :old) "
                    "AND razorpay_subscription_id IS NULL"
                ),
                {"old": old, "new": new},
            )
    # Any other plan (e.g. the fallback "trial") keeps what white label it had.
    bind.execute(
        sa.text(
            "UPDATE plans SET features = jsonb_build_object('white_label', white_label) "
            "WHERE features = '{}'::jsonb"
        )
    )
    op.drop_column("plans", "white_label")


def downgrade() -> None:
    op.add_column("plans", sa.Column("white_label", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.execute("UPDATE plans SET white_label = COALESCE((features->>'white_label')::boolean, false)")
    op.drop_table("usage_counters")
    op.drop_column("galleries", "ai_enabled_at")
    op.drop_column("galleries", "first_published_at")
    op.drop_column("subscriptions", "addons")
    op.drop_column("plans", "limits")
    op.drop_column("plans", "features")
