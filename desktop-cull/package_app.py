from pathlib import Path
import subprocess
import sys

folder = Path(__file__).resolve().parent
subprocess.run(
    [sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed",
     "--name", "Studio Slate Cull", "--add-data", "models:models", "app.py"],
    cwd=folder, check=True,
)
