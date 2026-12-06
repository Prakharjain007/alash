"""Studio Slate Cull. Start with `python run.py` (or `python run.py <event folder>`).

Opens the review app in your browser. Everything stays on this computer: the server listens on
127.0.0.1 only and every request needs this launch's secret token.
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import socket
import threading
import webbrowser


def main() -> None:
    parser = argparse.ArgumentParser(description="Studio Slate Cull")
    parser.add_argument("event", nargs="?")
    parser.add_argument("--engine", choices=("classic", "models", "hybrid"))
    parser.add_argument("--face-model", choices=("sface", "auraface"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--self-check", action="store_true", help="Validate bundled models and runtime")
    mode.add_argument("--pick-folder", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.engine:
        os.environ["CULL_ENGINE"] = args.engine

    if not os.environ.get("CULL_ENGINE") and not (args.self_check or args.pick_folder):
        from cull import deep

        if deep.available():
            os.environ["CULL_ENGINE"] = "hybrid"

    if args.face_model:
        os.environ["CULL_FACE_MODEL"] = args.face_model
    if os.environ.get("CULL_FACE_MODEL") == "auraface" and os.environ.get("CULL_ENGINE") not in {"models", "hybrid"}:
        parser.error("AuraFace requires --engine hybrid or --engine models.")

    if args.pick_folder:
        from cull.dialog import pick_folder

        print(pick_folder())
        return

    if args.self_check:
        from cull.release_check import check_runtime

        check_runtime()
        print("Studio Slate Cull runtime and models verified.")
        return

    import uvicorn

    from cull import server
    from cull.release_check import check_models

    try:
        check_models()
    except RuntimeError as exc:
        parser.error(str(exc))

    if args.event:
        server.open_event(server.OpenIn(path=args.event))
    # Hold the selected port until Uvicorn takes over, so another process cannot claim it.
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", int(os.environ.get("CULL_PORT", "0"))))
        port = listener.getsockname()[1]
        config = uvicorn.Config(server.app, host="127.0.0.1", port=port, log_level="warning")
        uvicorn_server = uvicorn.Server(config)
        url = f"http://127.0.0.1:{port}/?t={server.TOKEN}"
        print(f"Studio Slate Cull is running at {url}\nClose this window to quit.", flush=True)
        if not os.environ.get("CULL_NO_BROWSER"):
            def open_when_ready() -> None:
                import time

                for _ in range(100):
                    if uvicorn_server.started:
                        webbrowser.open(url)
                        return
                    time.sleep(0.1)

            threading.Thread(target=open_when_ready, daemon=True).start()
        uvicorn_server.run(sockets=[listener])


if __name__ == "__main__":
    multiprocessing.freeze_support()  # analysis workers in a packaged app
    main()
