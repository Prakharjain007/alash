"""Builds the desktop app with PyInstaller. Run on the platform you're building for:
`.venv/Scripts/python.exe package_app.py` (Windows) or `.venv/bin/python package_app.py` (Mac)."""

import argparse
import subprocess
import sys
from pathlib import Path

from cull.release_check import check_models, fetch_sface


def main() -> None:
    parser = argparse.ArgumentParser(description="Package Studio Slate Cull for this platform.")
    parser.add_argument("--fetch-sface", action="store_true", help="Download and verify the SFace weight if absent.")
    args = parser.parse_args()
    if args.fetch_sface:
        fetch_sface()
    check_models()
    folder = Path(__file__).resolve().parent
    # PyInstaller's source:target form is supported on both platforms.
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--name", "Studio Slate Cull",
         "--add-data", "models:models", "--add-data", "cull/ui:cull/ui",
         "--collect-data", "mediapipe", "run.py"],
        cwd=folder, check=True,
    )
    executable = "Studio Slate Cull" + (".exe" if sys.platform == "win32" else "")
    subprocess.run([str(folder / "dist" / "Studio Slate Cull" / executable), "--self-check"],
                   cwd=folder, check=True)


if __name__ == "__main__":
    main()
