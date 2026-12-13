"""Builds the desktop app with PyInstaller. Run on the platform you're building for:
`.venv/Scripts/python.exe package_app.py` (Windows) or `.venv/bin/python package_app.py` (Mac)."""

import argparse
import subprocess
import sys
from pathlib import Path

from cull.release_check import MODELS, MODEL_HASHES, SKIN_HASH, SKIN_MODEL, check_model, check_models, fetch_sface, fetch_skin_model
from cull.updates import load_config


def main() -> None:
    parser = argparse.ArgumentParser(description="Package Studio Slate Cull for this platform.")
    parser.add_argument("--fetch-sface", action="store_true", help="Download and verify the SFace weight if absent.")
    parser.add_argument("--include-enhanced", action="store_true", help="Bundle DINOv2 and SigLIP 2 exports.")
    parser.add_argument("--fetch-skin-model", action="store_true", help="Download and bundle the skin masking model.")
    parser.add_argument("--update-settings", type=Path, help="Bundle release version, HTTPS feed and update public key.")
    args = parser.parse_args()
    if args.fetch_sface:
        fetch_sface()
    check_models()
    folder = Path(__file__).resolve().parent
    assets = [*MODEL_HASHES, "README.md", "LICENSE", "LICENSE-APACHE-2.0.txt"]
    if args.fetch_skin_model:
        fetch_skin_model()
    if (MODELS / SKIN_MODEL).is_file():
        check_model(MODELS / SKIN_MODEL, SKIN_HASH)
        assets.append(SKIN_MODEL)
    if args.include_enhanced:
        assets.extend(["deep_models.json", "dinov2_small.onnx", "siglip2_vision.onnx", "siglip2_text.npz"])
    data_args = []
    for asset in assets:
        if not (folder / "models" / asset).is_file():
            parser.error(f"Missing requested model asset: {asset}")
        data_args.extend(["--add-data", f"models/{asset}:models"])
    if args.update_settings:
        settings = args.update_settings.resolve()
        if settings.name != "slate-update.json" or not load_config(settings):
            parser.error("Update settings must be a valid slate-update.json file.")
        data_args.extend(["--add-data", f"{settings}:."])
    # PyInstaller's source:target form is supported on both platforms.
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--name", "Studio Slate Cull",
         *data_args, "--add-data", "cull/ui:cull/ui",
         "--collect-data", "mediapipe",
         # Uvicorn loads these namespace modules by name at server startup.
         "--hidden-import", "uvicorn.loops.auto",
         "--hidden-import", "uvicorn.protocols.http.auto",
         "--hidden-import", "uvicorn.protocols.websockets.auto",
         "--hidden-import", "uvicorn.lifespan.on", "run.py"],
        cwd=folder, check=True,
    )
    executable = "Studio Slate Cull" + (".exe" if sys.platform == "win32" else "")
    subprocess.run([str(folder / "dist" / "Studio Slate Cull" / executable), "--self-check"],
                   cwd=folder, check=True)


if __name__ == "__main__":
    main()
