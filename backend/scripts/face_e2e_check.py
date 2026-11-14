# ruff: noqa: ASYNC240  (a one-off CLI script: blocking file reads are fine here)
"""End-to-end check of face matching through the real API, with the real model, on synthetic faces.

Drives the same calls a studio and a guest make: upload an event's photos (each one goes through
web copies + FaceFinder + the fine-tuned faceprint model), publish with face matching on, then for
every person sign in as a guest, send a selfie and read "Your photos" / "Maybe you". Answers come
from ml/data/fake_weddings/truth.json (generated HSFace identities, not real people).

Prints numbers only: no image is shown or saved outside the disposable storage folder.
Uses its own database (studio_ai_test), rebuilt from migrations on every run.

    uv run python scripts/face_e2e_check.py            # Wedding_A (120 photos)
    uv run python scripts/face_e2e_check.py --both     # Wedding_A and Wedding_B
"""

import asyncio
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ML = BACKEND.parent / "ml"
DB = "postgresql+asyncpg://studio@localhost:5433/studio_ai_test"
os.environ.update(
    {
        "ENV": "test",
        "DATABASE_URL": DB,
        "SECRET_KEY": "face-check-secret-key-that-is-long-enough-0123456789",
        "COOKIE_SECURE": "false",
        "EMAIL_PROVIDER": "console",
        "SMS_PROVIDER": "console",
        "WHATSAPP_PROVIDER": "console",
        "STORAGE_PROVIDER": "local",
        "STORAGE_LOCAL_DIR": tempfile.mkdtemp(prefix="face-check-"),
        "FRONTEND_URL": "http://localhost:3000",
        "API_PUBLIC_URL": "http://testserver",
        "CORS_ORIGINS": '["http://localhost:3000"]',
        "LOG_LEVEL": "WARNING",
        "LOG_JSON": "false",
        "RATE_LIMIT_ENABLED": "false",
        "JOBS_EAGER": "true",
        "JOBS_EAGER_BACKGROUND": "false",
        "STORAGE_LOCAL_UPLOAD_URL": "",
        "GOOGLE_CLIENT_ID": "",
        "GOOGLE_CLIENT_SECRET": "",
        "RAZORPAY_KEY_ID": "",
        "RAZORPAY_KEY_SECRET": "",
        "FACE_PROVIDER": "onnx",
        "FACE_DETECTOR_MODEL": str(ML / "models" / "yunet.onnx"),
        "FACE_EMBEDDER_MODEL": str(ML / "runs" / "round2" / "finetuned.onnx"),
        "FACE_MODEL_VERSION": "alash-face-r2",
        "FACE_THRESHOLD_SURE": "0.62",
        "FACE_THRESHOLD_MAYBE": "0.44",
    }
)
sys.path.insert(0, str(BACKEND))


def rebuild_database() -> None:
    from sqlalchemy import create_engine, text

    admin = create_engine("postgresql+psycopg://studio@localhost:5433/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        if not conn.scalar(text("select 1 from pg_database where datname = 'studio_ai_test'")):
            conn.execute(text("create database studio_ai_test"))
    admin.dispose()
    env = {**os.environ}
    subprocess.run(
        [sys.executable, "scripts/reset_db.py"], cwd=BACKEND, env=env, check=True, capture_output=True
    )


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, round(q * (len(xs) - 1)))] if xs else 0.0


async def run(weddings: list[str]) -> None:
    import cv2
    import httpx
    from sqlalchemy import select

    from app.core.config import get_settings
    from app.database.session import session_factory
    from app.features.faces import service as faces_service
    from app.features.faces.models import Face
    from app.features.faces.providers import get_engine
    from app.integrations import messaging
    from app.main import app

    csrf_cookie = get_settings().csrf_cookie_name

    class Api(httpx.AsyncClient):
        async def send(self, request, **kwargs):  # type: ignore[no-untyped-def]
            if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                token = self.cookies.get(csrf_cookie)
                if token:
                    request.headers["X-CSRF-Token"] = token
            return await super().send(request, **kwargs)

    def client() -> Api:
        return Api(transport=httpx.ASGITransport(app=app), base_url="http://testserver", timeout=600)

    engine = get_engine()
    detect_ms: dict[str, list[float]] = {"event": [], "selfie": []}
    phase = {"now": "event"}
    original = engine.analyze

    def timed(image):  # type: ignore[no-untyped-def]
        t0 = time.perf_counter()
        out = original(image)
        detect_ms[phase["now"]].append((time.perf_counter() - t0) * 1000)
        return out

    engine.analyze = timed  # type: ignore[method-assign]
    print(f"engine: {engine.name}")

    truth: dict[str, list[list[float]]] = json.loads(
        (ML / "data" / "fake_weddings" / "truth.json").read_text()
    )
    owner = client()
    r = await owner.post(
        "/api/v1/auth/register",
        json={"email": "owner@example.com", "password": "correct-horse-battery", "full_name": "Owner"},
    )
    assert r.status_code == 201, r.text
    assert (await owner.post("/api/v1/studios", json={"name": "Check Studio"})).status_code == 201
    totals: dict[str, float] = {}

    for wi, wedding in enumerate(weddings, 1):
        tag = f"W{wi:02d}"
        files = sorted(p for p in truth if Path(p).parts[-3] == wedding)
        cl = (
            await owner.post("/api/v1/clients", json={"full_name": f"Client {tag}", "phone": "9812345678"})
        ).json()
        booking = (
            await owner.post(
                "/api/v1/bookings",
                json={
                    "client_id": cl["id"],
                    "title": f"Event {tag}",
                    "total_amount_paise": 0,
                    "functions": [{"name": "Wedding", "event_date": "2026-12-10"}],
                },
            )
        ).json()
        assert "id" in booking, booking
        gallery = await owner.patch(
            f"/api/v1/galleries/orders/{booking['id']}",
            json={"pin": "1357", "published": True, "ai_enabled": True, "guest_downloads": True},
        )
        assert gallery.status_code == 200, gallery.text
        code = gallery.json()["guest_code"]
        folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]

        # --- upload every photo through the real pipeline
        phase["now"] = "event"
        photo_of: dict[str, str] = {}
        upload_ms: list[float] = []
        for path in files:
            data = Path(path).read_bytes()
            t0 = time.perf_counter()
            batch = (
                await owner.post(
                    f"/api/v1/media/folders/{folder['id']}/uploads",
                    json={
                        "files": [
                            {
                                "filename": Path(path).name,
                                "size_bytes": len(data),
                                "content_type": "image/jpeg",
                            }
                        ]
                    },
                )
            ).json()
            ticket = batch["tickets"][0]
            size = ticket["part_size"]
            for part in ticket["parts"]:
                n = part["part_number"]
                put = await owner.put(
                    part["url"].replace("http://testserver", ""), content=data[(n - 1) * size : n * size]
                )
                assert put.status_code == 204, put.text
            done = await owner.post(
                f"/api/v1/media/photos/{ticket['photo_id']}/complete",
                json={"upload_token": ticket["upload_token"]},
            )
            assert done.status_code == 200, done.text
            upload_ms.append((time.perf_counter() - t0) * 1000)
            photo_of[path] = ticket["photo_id"]
        path_of = {v: k for k, v in photo_of.items()}

        # --- what was stored: faces vs the answer key (a face counts if its box holds a true face centre)
        async with session_factory()() as db:
            rows = (
                await db.execute(
                    select(Face.photo_id, Face.box, Face.matchable).where(Face.order_id == booking["id"])
                )
            ).all()
            index = await faces_service.event_index(db, booking["id"])
        width, height = 1600, 900
        found_truth, false_faces, matchable = 0, 0, 0
        for pid, box, ok in rows:
            x, y, w, h = box[0] * width, box[1] * height, box[2] * width, box[3] * height
            hit = any(x <= cx <= x + w and y <= cy <= y + h for cx, cy, _ in truth[path_of[str(pid)]])
            found_truth += hit
            false_faces += not hit
            matchable += bool(ok)
        n_truth = sum(len(truth[p]) for p in files)

        # --- every person searches with a selfie cut from one of their photos
        people: dict[int, list[str]] = {}
        for p in files:
            for _, _, person in truth[p]:
                people.setdefault(int(person), []).append(p)
        phase["now"] = "selfie"
        match_ms: list[float] = []
        s_tp = s_n = b_tp = b_n = targets = 0
        example = None
        for k, (person, photos) in enumerate(sorted(people.items()), 1):
            source = photos[0]
            cx, cy = next((a, b) for a, b, q in truth[source] if int(q) == person)
            img = cv2.imread(source)
            half = 170
            crop = img[max(0, int(cy) - half) : int(cy) + half, max(0, int(cx) - half) : int(cx) + half]
            selfie = cv2.imencode(".jpg", cv2.resize(crop, (640, 640)))[1].tobytes()
            guest = client()
            phone = f"98765{k:05d}"
            await guest.post(f"/api/v1/guest/{code}/otp", json={"phone": phone})
            otp = next(m for m in reversed(messaging.OUTBOX) if m.channel == "whatsapp").body.split()[-1]
            v = await guest.post(
                f"/api/v1/guest/{code}/verify", json={"phone": phone, "code": otp, "name": f"Guest {k}"}
            )
            assert v.status_code == 204, v.text
            await guest.post(f"/api/v1/guest/{code}/consent", json={"accept": True})
            t0 = time.perf_counter()
            m = await guest.post(
                f"/api/v1/guest/{code}/match",
                data={"liveness": "passed"},
                files={"selfie_front": ("s.jpg", selfie, "image/jpeg")},
            )
            match_ms.append((time.perf_counter() - t0) * 1000)
            if m.status_code != 200:
                print(f"  person {k:02d}: selfie rejected ({m.json().get('error', {}).get('code')})")
                targets += len(set(photos))
                await guest.aclose()
                continue
            res = (await guest.get(f"/api/v1/guest/{code}/photos")).json()
            yours = {path_of[p["id"]] for p in res["yours"]}
            maybe = {path_of[p["id"]] for p in res["maybe"]}
            want = set(photos)
            targets += len(want)
            s_tp += len(yours & want)
            s_n += len(yours)
            b_tp += len((yours | maybe) & want)
            b_n += len(yours | maybe)
            if example is None:
                example = (
                    k,
                    len(want),
                    len(yours & want),
                    len(yours - want),
                    len(maybe & want),
                    len(maybe - want),
                )
            await guest.aclose()

        totals.update(
            {
                f"{tag}_{x}": y
                for x, y in (("s_tp", s_tp), ("s_n", s_n), ("b_tp", b_tp), ("b_n", b_n), ("t", targets))
            }
        )
        print(f"\n{tag}: {len(files)} photos, {n_truth} faces in the answer key, {len(people)} people")
        print(
            f"  upload -> web copies -> faceprints: median {statistics.median(upload_ms):.0f} ms/photo, "
            f"p95 {pct(upload_ms, 0.95):.0f} ms (face engine alone: median "
            f"{statistics.median(detect_ms['event'][-len(files) :]):.0f} ms)"
        )
        print(
            f"  faces stored {len(rows)}: {found_truth}/{n_truth} true faces found "
            f"({100 * found_truth / n_truth:.1f}%), {false_faces} false detections, {matchable} matchable"
        )
        print(f"  event thresholds: sure {index.sure:.3f}, maybe {index.maybe:.3f}")
        print(
            f"  selfie search: median {statistics.median(match_ms):.0f} ms, p95 {pct(match_ms, 0.95):.0f} ms "
            f"(face engine on selfie: median {statistics.median(detect_ms['selfie'][-len(people) :]):.0f} ms)"
        )
        print(
            f"  'Your photos': precision {100 * s_tp / max(s_n, 1):.1f}%, "
            f"recall {100 * s_tp / max(targets, 1):.1f}%"
        )
        print(
            f"  + 'Maybe you': precision {100 * b_tp / max(b_n, 1):.1f}%, "
            f"recall {100 * b_tp / max(targets, 1):.1f}%"
        )
        if example:
            k, n, ok, wrong, mok, mwrong = example
            print(
                f"  example, person {k:02d}: in {n} photos -> Your photos {ok} right + {wrong} wrong, "
                f"Maybe you {mok} right + {mwrong} wrong"
            )
    storage = Path(os.environ["STORAGE_LOCAL_DIR"])
    leftovers = [p for p in storage.rglob("*") if p.is_file() and "selfie" in p.as_posix().lower()]
    print(f"\nselfie files left in storage: {len(leftovers)}")
    await owner.aclose()


if __name__ == "__main__":
    if not (ML / "data" / "fake_weddings" / "truth.json").exists():
        sys.exit("ml/data/fake_weddings is missing: run ml/src/make_fake_weddings.py first.")
    rebuild_database()
    asyncio.run(run(["Wedding_A", "Wedding_B"] if "--both" in sys.argv else ["Wedding_A"]))
