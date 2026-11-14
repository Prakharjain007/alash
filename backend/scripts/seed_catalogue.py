"""Fills the plan and AI-pack catalogue with placeholder prices from seed/dev_catalogue.json,
flagged price_placeholder so production never sells them (saving in the admin clears the flag).

Local development only: refuses to run unless ENV=development. Production prices are set by the
platform admin in the admin console, never from this file.

    uv run python scripts/seed_catalogue.py
    uv run python scripts/seed_catalogue.py --razorpay   # also create yearly Razorpay *test* plans

--razorpay creates a Razorpay plan (price + GST, yearly) for each paid plan that has no
razorpay_plan_id yet and saves the id. It refuses anything but rzp_test_ keys.
"""

import json
import sys
from pathlib import Path

import httpx
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.features.subscriptions.service import GST_RATE

settings = get_settings()
if settings.env != "development":
    sys.exit(f"Refusing to seed placeholder prices in '{settings.env}': development only.")

data = json.loads((Path(__file__).resolve().parents[1] / "seed" / "dev_catalogue.json").read_text())
engine = create_engine(settings.database_url.replace("+asyncpg", "+psycopg"))
with engine.begin() as conn:
    for p in data["plans"]:
        n = conn.execute(
            text(
                "UPDATE plans SET price_paise = :price, max_active_events = :max_events,"
                " ai_events_included = :ai, gallery_days = :days, price_placeholder = true,"
                " updated_at = now() WHERE code = :code"
            ),
            {
                "price": p["price_rupees"] * 100,
                "max_events": p["max_active_events"],
                "ai": p["ai_events_included"],
                "days": p["gallery_days"],
                "code": p["code"],
            },
        ).rowcount
        print(f"plan {p['code']}: {'updated' if n else 'missing'}")
    for k in data["packs"]:
        n = conn.execute(
            text(
                "UPDATE ai_packs SET price_paise = :price, events = :events, price_placeholder = true,"
                " updated_at = now()"
                " WHERE code = :code"
            ),
            {"price": k["price_rupees"] * 100, "events": k["events"], "code": k["code"]},
        ).rowcount
        print(f"pack {k['code']}: {'updated' if n else 'missing'}")

if "--razorpay" in sys.argv[1:]:
    key_id = settings.razorpay_key_id or ""
    secret = settings.razorpay_key_secret.get_secret_value() if settings.razorpay_key_secret else ""
    if not key_id.startswith("rzp_test_") or not secret:
        sys.exit("Razorpay test keys (rzp_test_...) are needed in .env for --razorpay.")
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                "SELECT code, name, description, price_paise FROM plans"
                " WHERE price_paise > 0 AND razorpay_plan_id IS NULL AND interval = 'year'"
            )
        ).all()
        for code, name, description, price in rows:
            amount = price + (price * GST_RATE + 50) // 100
            resp = httpx.post(
                "https://api.razorpay.com/v1/plans",
                auth=(key_id, secret),
                timeout=20,
                json={
                    "period": "yearly",
                    "interval": 1,
                    "item": {
                        "name": name,
                        "amount": amount,
                        "currency": "INR",
                        "description": description or name,
                    },
                    "notes": {"code": code},
                },
            )
            if resp.status_code >= 400:
                reason = resp.json().get("error", {}).get("description")
                print(f"razorpay plan {code}: failed ({resp.status_code}) {reason}")
                continue
            plan_id = resp.json()["id"]
            conn.execute(
                text("UPDATE plans SET razorpay_plan_id = :pid, updated_at = now() WHERE code = :code"),
                {"pid": plan_id, "code": code},
            )
            print(f"razorpay plan {code}: created {plan_id} (Rs {amount / 100:,.2f} incl. GST, yearly)")
engine.dispose()
