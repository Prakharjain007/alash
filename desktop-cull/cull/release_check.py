"""Release validation for the offline model files and packaged runtime."""

import hashlib
from pathlib import Path
import tempfile
import urllib.request

MODELS = Path(__file__).resolve().parents[1] / "models"
MODEL_HASHES = {
    "yunet.onnx": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "face_landmarker.task": "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    "sface.onnx": "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
}
SFACE_URL = (
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/"
    "models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
)


def check_model(path: Path) -> None:
    if not path.is_file():
        raise RuntimeError(f"Missing release model: {path.name}")
    with path.open("rb") as file:
        actual = hashlib.file_digest(file, "sha256").hexdigest()
    if actual != MODEL_HASHES[path.name]:
        raise RuntimeError(f"SHA-256 verification failed: {path.name}")


def check_models() -> None:
    for file in MODEL_HASHES:
        check_model(MODELS / file)


def fetch_sface() -> None:
    """Fetch an absent SFace asset during setup. The app never downloads models at runtime."""
    target = MODELS / "sface.onnx"
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=MODELS) as folder:
            downloaded = Path(folder) / target.name
            with urllib.request.urlopen(SFACE_URL, timeout=30) as remote, downloaded.open("wb") as out:
                remaining = 40_000_000
                for part in iter(lambda: remote.read(512 * 1024), b""):
                    remaining -= len(part)
                    if remaining < 0:
                        raise RuntimeError("SFace download exceeded its expected size.")
                    out.write(part)
            check_model(downloaded)
            downloaded.replace(target)
    check_model(target)


def check_runtime() -> None:
    import tkinter

    import rawpy  # noqa: F401

    from cull import analysis, server

    check_models()
    tkinter.Tcl()
    analysis.init_worker()
    missing = {"yunet", "landmarker", "sface"} - analysis._models.keys()
    if missing:
        issues = analysis._models["problems"]
        raise RuntimeError(f"Could not load release models {sorted(missing)}: {issues}")
    for file in ("index.html", "app.js", "app.css"):
        if not (server.STATIC / file).is_file():
            raise RuntimeError(f"Missing release UI asset: {file}")

def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-sface", action="store_true")
    args = parser.parse_args()
    if args.fetch_sface:
        fetch_sface()
    check_models()
    print("Cull model hashes verified.")


if __name__ == "__main__":
    main()
