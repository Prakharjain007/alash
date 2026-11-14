# ruff: noqa: S603  (a one-off CLI script: blocking file reads and a child server are fine here)
"""Upload-pipeline timing check on generated images (never real photos).

Starts its own API server (uvicorn, own database `studio_upload_test`, throwaway storage folder),
then drives the browser's upload flow over real HTTP: ask for upload tickets, PUT each file to its
signed URL, confirm it. Prints wall time, per-call timings and every non-2xx status. Numbers only.

    uv run python scripts/upload_check.py                 # 24 photos, 3 at a time
    uv run python scripts/upload_check.py --photos 40 --concurrency 4 --background
"""

import argparse
import asyncio
import io
import os
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ML = BACKEND.parent / "ml"
DB = "postgresql+asyncpg://studio@localhost:5433/studio_upload_test"
PORT = 8123


def server_env(faces: str) -> dict[str, str]:
    env = {
        **os.environ,
        "ENV": "development",
        "DATABASE_URL": DB,
        "SECRET_KEY": "upload-check-secret-key-that-is-long-enough-0123456789",
        "COOKIE_SECURE": "false",
        "EMAIL_PROVIDER": "console",
        "SMS_PROVIDER": "console",
        "WHATSAPP_PROVIDER": "console",
        "STORAGE_PROVIDER": "local",
        "STORAGE_LOCAL_DIR": tempfile.mkdtemp(prefix="upload-check-"),
        "FRONTEND_URL": "http://localhost:3000",
        "API_PUBLIC_URL": f"http://127.0.0.1:{PORT}",
        "CORS_ORIGINS": '["http://localhost:3000"]',
        "LOG_LEVEL": "WARNING",
        "LOG_JSON": "false",
        "RATE_LIMIT_ENABLED": "true",
        "JOBS_EAGER": "true",
        "JOBS_EAGER_BACKGROUND": "false",
        "STORAGE_LOCAL_UPLOAD_URL": "",
        "GOOGLE_CLIENT_ID": "",
        "GOOGLE_CLIENT_SECRET": "",
        "RAZORPAY_KEY_ID": "",
        "RAZORPAY_KEY_SECRET": "",
        "FACE_PROVIDER": faces,
    }
    if faces == "onnx":
        env |= {
            "FACE_DETECTOR_MODEL": str(ML / "models" / "yunet.onnx"),
            "FACE_EMBEDDER_MODEL": str(ML / "runs" / "round2" / "finetuned.onnx"),
            "FACE_MODEL_VERSION": "alash-face-r2",
        }
    return env


def rebuild_database(env: dict[str, str]) -> None:
    from sqlalchemy import create_engine, text

    admin = create_engine("postgresql+psycopg://studio@localhost:5433/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        if not conn.scalar(text("select 1 from pg_database where datname = 'studio_upload_test'")):
            conn.execute(text("create database studio_upload_test"))
    admin.dispose()
    subprocess.run(
        [sys.executable, "scripts/reset_db.py"], cwd=BACKEND, env=env, check=True, capture_output=True
    )


def synthetic_jpeg(i: int, width: int, height: int) -> bytes:
    """A noisy gradient (compresses like a real photo: several MB at 24 MP). No people, no faces."""
    import numpy as np
    from PIL import Image

    rng = np.random.default_rng(i)
    y, x = np.mgrid[0:height, 0:width]
    base = np.stack([(x * 255 // width), (y * 255 // height), ((x + y + i * 37) % 256)], axis=-1)
    noise = rng.integers(0, 40, size=(height, width, 3))
    out = io.BytesIO()
    Image.fromarray(((base + noise) % 256).astype("uint8")).save(out, "JPEG", quality=90)
    return out.getvalue()


async def drive(args: argparse.Namespace, files: list[bytes]) -> None:
    import httpx

    base = f"http://127.0.0.1:{PORT}"

    class Api(httpx.AsyncClient):
        async def send(self, request, **kwargs):  # type: ignore[no-untyped-def]
            if request.method in {"POST", "PUT", "PATCH", "DELETE"} and (
                token := self.cookies.get("csrf_token")
            ):
                request.headers["X-CSRF-Token"] = token
            return await super().send(request, **kwargs)

    limits = httpx.Limits(max_connections=args.concurrency * 2 + 4)
    async with Api(base_url=base, timeout=args.timeout, limits=limits) as owner:
        r = await owner.post(
            "/api/v1/auth/register",
            json={"email": "owner@example.com", "password": "correct-horse-battery", "full_name": "Owner"},
        )
        assert r.status_code in (201, 202), r.text
        if r.status_code == 202:  # sign-up link goes to the dev outbox
            mail = (await owner.get("/api/v1/dev/outbox")).json()[0]["body"]
            token = mail.split("signup=", 1)[1].split()[0]
            r = await owner.post("/api/v1/auth/register/confirm", json={"token": token})
            assert r.status_code == 200, r.text
        assert (await owner.post("/api/v1/studios", json={"name": "Check Studio"})).status_code == 201
        cl = (
            await owner.post("/api/v1/clients", json={"full_name": "Client W01", "phone": "9812345678"})
        ).json()
        booking = (
            await owner.post(
                "/api/v1/bookings",
                json={
                    "client_id": cl["id"],
                    "title": "Event W01",
                    "total_amount_paise": 0,
                    "functions": [{"name": "Wedding", "event_date": "2026-12-10"}],
                },
            )
        ).json()
        if args.faces != "off":
            g = await owner.patch(f"/api/v1/galleries/orders/{booking['id']}", json={"ai_enabled": True})
            assert g.status_code == 200, g.text
        folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]

        statuses: Counter[str] = Counter()
        timings: dict[str, list[float]] = {"ticket": [], "put": [], "complete": []}
        pending = list(enumerate(files))

        async def timed(step: str, coro):  # type: ignore[no-untyped-def]
            t0 = time.perf_counter()
            try:
                resp = await coro
            except httpx.HTTPError as exc:
                statuses[f"{step}:{type(exc).__name__}"] += 1
                return None
            timings[step].append(time.perf_counter() - t0)
            statuses[f"{step}:{resp.status_code}"] += 1
            return resp

        async def one(i: int, data: bytes) -> None:
            body = {
                "files": [
                    {"filename": f"IMG_{i:04d}.jpg", "size_bytes": len(data), "content_type": "image/jpeg"}
                ]
            }
            r = await timed("ticket", owner.post(f"/api/v1/media/folders/{folder['id']}/uploads", json=body))
            if r is None or r.status_code != 200:
                return
            ticket = r.json()["tickets"][0]
            size = ticket["part_size"]
            for part in ticket["parts"]:  # parts of one file in order; files run in parallel
                n = part["part_number"]
                r = await timed("put", owner.put(part["url"], content=data[(n - 1) * size : n * size]))
                if r is None or r.status_code >= 300:
                    return
            body = {"upload_token": ticket["upload_token"]}
            await timed(
                "complete", owner.post(f"/api/v1/media/photos/{ticket['photo_id']}/complete", json=body)
            )

        async def worker() -> None:
            while pending:
                i, data = pending.pop(0)
                await one(i, data)

        t0 = time.perf_counter()
        await asyncio.gather(*(worker() for _ in range(args.concurrency)))
        uploaded = time.perf_counter() - t0

        # wait until every photo has its web copies (what the studio waits for)
        while True:
            page = (
                await owner.get(f"/api/v1/media/folders/{folder['id']}/photos", params={"limit": 500})
            ).json()
            if all(p["status"] != "processing" for p in page["items"]) or time.perf_counter() - t0 > 900:
                break
            await asyncio.sleep(0.5)
        ready_at = time.perf_counter() - t0
        ready = sum(p["status"] == "ready" for p in page["items"])

    mb = sum(len(f) for f in files) / 1e6
    print(
        f"photos={len(files)} total={mb:.0f}MB concurrency={args.concurrency} "
        f"faces={args.faces} background={args.background}"
    )
    print(
        f"uploads finished in {uploaded:.1f}s; all processed in {ready_at:.1f}s; ready={ready}/{len(files)}"
    )
    for step, xs in timings.items():
        if xs:
            print(f"  {step:9s} n={len(xs):3d} median={statistics.median(xs):6.2f}s max={max(xs):6.2f}s")
    print("  statuses:", dict(sorted(statuses.items())))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--photos", type=int, default=24)
    parser.add_argument("--concurrency", type=int, default=3)
    parser.add_argument("--width", type=int, default=6000)
    parser.add_argument("--height", type=int, default=4000)
    parser.add_argument("--faces", choices=["off", "mock", "onnx"], default="onnx")
    parser.add_argument(
        "--timeout", type=float, default=30.0, help="client timeout (Next's dev proxy gives up at 30 s)"
    )
    parser.add_argument(
        "--worker", action="store_true", help="run a Procrastinate worker instead of eager jobs"
    )
    parser.add_argument(
        "--background", action="store_true", help="eager jobs in the background (dev setting)"
    )
    args = parser.parse_args()

    env = server_env("mock" if args.faces == "off" else args.faces)
    if args.worker:
        env["JOBS_EAGER"] = "false"
    if args.background:
        env["JOBS_EAGER_BACKGROUND"] = "true"
    rebuild_database(env)
    print("generating images...", flush=True)
    files = [synthetic_jpeg(i, args.width, args.height) for i in range(args.photos)]
    log = Path(tempfile.gettempdir()) / "upload-check-server.log"
    with log.open("w") as out:
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT), "--log-level", "warning"],
            cwd=BACKEND,
            env=env,
            stdout=out,
            stderr=subprocess.STDOUT,
        )
        workers = []
        if args.worker:
            workers.append(
                subprocess.Popen(
                    [sys.executable, "-m", "procrastinate", "--app=app.jobs.app.job_app", "worker"],
                    cwd=BACKEND,
                    env=env,
                    stdout=out,
                    stderr=subprocess.STDOUT,
                )
            )
        try:
            import httpx

            for _ in range(120):
                try:
                    httpx.get(f"http://127.0.0.1:{PORT}/api/v1/auth/me", timeout=1)
                    break
                except httpx.HTTPError:
                    time.sleep(0.5)
            asyncio.run(drive(args, files))
        finally:
            for p in [server, *workers]:
                p.terminate()
                p.wait(10)
    errors = [
        line for line in log.read_text(errors="replace").splitlines() if "Error" in line or "500" in line
    ]
    print(f"server log: {log} ({len(errors)} error lines)")
    for line in errors[:15]:
        print("   ", line[:200])


if __name__ == "__main__":
    main()
