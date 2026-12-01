"""Studio Slate Cull. Start with python app.py."""
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

from engine import preview, scan
from export import export_picks


class CullingApp:
    def __init__(self, root):
        self.root = root
        root.title("Studio Slate Cull")
        root.geometry("1120x720")
        root.minsize(750, 520)
        self.photos = []
        self.events = queue.Queue()
        self.cancelled = threading.Event()
        self.folder = None
        self.image = None
        toolbar = ttk.Frame(root, padding=12)
        toolbar.pack(fill="x")
        self.open = ttk.Button(toolbar, text="Open photo folder", command=self.choose)
        self.open.pack(side="left")
        self.profile = ttk.Combobox(toolbar, values=("Conservative", "Balanced", "Aggressive"),
                                    state="readonly", width=15)
        self.profile.set("Balanced")
        self.profile.pack(side="left", padx=8)
        self.stop = ttk.Button(toolbar, text="Cancel scan", command=self.cancelled.set, state="disabled")
        self.stop.pack(side="left")
        self.save = ttk.Button(toolbar, text="Export picks", command=self.export, state="disabled")
        self.save.pack(side="right")
        self.status = tk.StringVar(value="Open a folder to start. P keeps a photo and X rejects it.")
        ttk.Label(root, textvariable=self.status, padding=12).pack(fill="x", side="bottom")
        content = ttk.Panedwindow(root)
        content.pack(fill="both", expand=True, padx=12)
        left = ttk.Frame(content)
        content.add(left, weight=1)
        self.tree = ttk.Treeview(left, columns=("group", "pick"), selectmode="browse")
        self.tree.heading("#0", text="Photo")
        self.tree.heading("group", text="Burst")
        self.tree.heading("pick", text="Review")
        self.tree.column("#0", width=230)
        self.tree.column("group", width=52, anchor="e")
        self.tree.column("pick", width=65)
        scroll = ttk.Scrollbar(left, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        right = ttk.Frame(content, padding=12)
        content.add(right, weight=2)
        self.meta = ttk.Label(right, wraplength=460)
        self.meta.pack(fill="x")
        self.preview = ttk.Label(right, anchor="center")
        self.preview.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.show)
        root.bind("<KeyPress-p>", lambda _: self.mark(True))
        root.bind("<KeyPress-x>", lambda _: self.mark(False))
        right.bind("<Configure>", self.schedule_preview)
        self.preview_job = None
        root.after(60, self.poll)

    def choose(self):
        name = filedialog.askdirectory(title="Open photo folder")
        if not name:
            return
        self.folder = Path(name).resolve()
        self.photos = []
        self.tree.delete(*self.tree.get_children())
        self.preview.configure(image="")
        self.meta.configure(text="")
        self.cancelled.clear()
        self.open.configure(state="disabled")
        self.stop.configure(state="normal")
        self.save.configure(state="disabled")
        profile = self.profile.get()
        self.status.set("Finding photos…")
        threading.Thread(target=self.run_scan, args=(self.folder, profile), daemon=True).start()

    def run_scan(self, folder, profile):
        try:
            photos, errors = scan(folder, lambda i, n: self.events.put(("progress", (i, n))),
                                  self.cancelled.is_set, profile)
            self.events.put(("results", (photos, errors)))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def poll(self):
        while not self.events.empty():
            event, value = self.events.get_nowait()
            if event == "progress":
                self.status.set(f"Scored {value[0]:,} of {value[1]:,} photos")
                continue
            if event == "export":
                self.open.configure(state="normal")
                self.save.configure(state="normal")
                if isinstance(value, Exception):
                    self.status.set("Export failed")
                    messagebox.showerror("Export failed", str(value))
                else:
                    destination, copied, failed = value
                    self.status.set(f"Copied {copied} files · {failed} skipped · {destination}")
                continue
            self.open.configure(state="normal")
            self.stop.configure(state="disabled")
            if event == "error":
                self.status.set("Scan failed")
                messagebox.showerror("Scan failed", value)
                continue
            self.photos, errors = value
            for i, photo in enumerate(self.photos):
                self.tree.insert("", "end", iid=str(i), text=photo.path.name,
                                 values=(photo.group, "Pick" if photo.pick else "Review"))
            if self.photos:
                self.tree.selection_set("0")
                self.tree.focus("0")
                self.tree.focus_set()
                self.save.configure(state="normal")
            self.status.set("Scan cancelled" if self.cancelled.is_set() else
                            f"{len(self.photos):,} photos · {len(errors)} skipped · P pick / X reject")
            if errors and not self.cancelled.is_set():
                messagebox.showwarning("Some photos could not be read", "\n".join(errors[:6]))
        self.root.after(60, self.poll)

    def schedule_preview(self, _):
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
        self.preview_job = self.root.after(140, self.show)

    def show(self, _=None):
        if not self.tree.selection():
            return
        photo = self.photos[int(self.tree.selection()[0])]
        try:
            image, _ = preview(photo.path)
            image.thumbnail((max(200, self.preview.master.winfo_width() - 30),
                             max(200, self.preview.master.winfo_height() - 85)))
            self.image = ImageTk.PhotoImage(image)
            self.preview.configure(image=self.image)
            self.meta.configure(text=f"{photo.path.relative_to(self.folder)}\n"
                                f"Focus {photo.focus:.1f} · Clipping {photo.clipped:.0%} · "
                                f"Face regions scored {photo.faces}")
        except (OSError, ValueError, RuntimeError) as exc:
            self.preview.configure(image="")
            self.meta.configure(text=str(exc))

    def mark(self, pick):
        if str(self.save["state"]) == "normal" and self.tree.selection():
            row = self.tree.selection()[0]
            photo = self.photos[int(row)]
            photo.pick = pick
            self.tree.set(row, "pick", "Pick" if pick else "Reject")

    def export(self):
        if not any(photo.pick for photo in self.photos):
            messagebox.showinfo("Export picks", "Choose at least one photo.")
            return
        parent = filedialog.askdirectory(title="Choose where to save a copy of your picks")
        if not parent:
            return
        destination = Path(parent).resolve() / f"{self.folder.name} - Slate picks"
        self.open.configure(state="disabled")
        self.save.configure(state="disabled")
        self.status.set("Copying picked files…")
        threading.Thread(target=self.run_export, args=(destination,), daemon=True).start()

    def run_export(self, destination):
        try:
            copied, failed = export_picks(self.photos, self.folder, destination)
        except (ValueError, OSError) as exc:
            self.events.put(("export", exc))
        else:
            self.events.put(("export", (destination, copied, failed)))


if __name__ == "__main__":
    window = tk.Tk()
    CullingApp(window)
    window.mainloop()
