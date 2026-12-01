# Studio Slate Cull

Open a wedding folder, choose culling sensitivity, and review the suggested keeper in each burst. Select a photo and press P to keep it or X to reject it. Export copies to a new folder with a CSV log. The app requires no login, network connection or hosted inference at runtime.

## Run from source

Use Python 3.12 with Tk. On macOS use the python.org installer for the appropriate machine architecture. From this directory, create a virtual environment, install requirements, and run the app.

Windows PowerShell

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe app.py
```

macOS Terminal

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

To package, install PyInstaller in the same environment and run package_app.py with that Python. Build on the destination platform and architecture. The Windows executable and macOS app bundle are produced under dist. Initial dependency installation requires internet access. See the [research and validation report](../docs/research/offline-photo-culling.md).
