"""Native folder selection. Run on the main thread of a separate process."""

import tkinter
from tkinter import filedialog


def pick_folder() -> str:
    root = tkinter.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
        return filedialog.askdirectory(parent=root, mustexist=True)
    finally:
        root.destroy()
