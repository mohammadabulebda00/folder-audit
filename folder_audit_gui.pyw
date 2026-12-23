"""Folder Audit desktop interface. Run with Python and Tkinter."""

from pathlib import Path
from queue import Empty, Queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from audit_report import format_size, save_report
from folder_audit import audit


BACKGROUND = "#edf2ed"
PANEL = "#ffffff"
INK = "#1e2d2a"
MUTED = "#475f55"
ACCENT = "#235b48"


class FolderAudit:
    def __init__(self, window):
        self.window = window
        self.folder = None
        self.findings = None
        self.queue = Queue()
        window.title("Folder Audit")
        window.geometry("940x620")
        window.minsize(670, 450)
        window.configure(background=BACKGROUND)
        self.style()

        body = ttk.Frame(window, padding=(24, 20))
        body.pack(expand=True, fill="both")
        ttk.Label(body, text="Folder Audit", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, text="Scan a folder and review exact copies before organizing it.",
                  style="Note.TLabel").pack(anchor="w", pady=(1, 15))

        toolbar = ttk.Frame(body)
        toolbar.pack(fill="x", pady=(0, 11))
        self.choose = ttk.Button(toolbar, text="Choose folder…", command=self.choose_folder, style="Primary.TButton")
        self.choose.pack(side="left")
        self.save = ttk.Button(toolbar, text="Save report…", command=self.save_report, state="disabled")
        self.save.pack(side="right")
        self.location = ttk.Label(body, text="No folder selected", style="Note.TLabel", wraplength=590)
        self.location.pack(anchor="w")

        summary = ttk.Frame(body, style="Summary.TFrame", padding=(13, 10))
        summary.pack(fill="x", pady=(11, 14))
        self.metrics = []
        for column, label in enumerate(("Files scanned", "Total size", "Duplicate groups", "Extra bytes in copies")):
            summary.columnconfigure(column, weight=1, uniform="metrics")
            stat = ttk.Frame(summary, style="Summary.TFrame", padding=(4, 0))
            stat.grid(row=0, column=column, sticky="ew")
            ttk.Label(stat, text=label, style="StatLabel.TLabel").pack(anchor="w")
            value = ttk.Label(stat, text="—", style="StatValue.TLabel")
            value.pack(anchor="w")
            self.metrics.append(value)

        notebook = ttk.Notebook(body)
        notebook.pack(expand=True, fill="both")
        self.groups = self.table(notebook, "Exact duplicates", (
            ("Path", 530), ("File size", 95), ("Extra bytes", 95),
        ), expand_first=True, nested=True)
        self.types = self.table(notebook, "File types", (("Extension", 260), ("Files", 100), ("Total size", 120)),
                                expand_first=True)
        self.skips = self.table(notebook, "Skipped items", (("Path", 480), ("Reason", 240)), expand_first=True)
        self.status = ttk.Label(body, text="Choose a folder to start a read-only scan.", style="Note.TLabel",
                                wraplength=610)
        self.status.pack(anchor="w", pady=(9, 0))

    def style(self):
        style = ttk.Style(self.window)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground=INK)
        style.configure("TFrame", background=BACKGROUND)
        style.configure("TLabel", background=BACKGROUND)
        style.configure("Title.TLabel", font=("Segoe UI", 25, "bold"))
        style.configure("Note.TLabel", foreground=MUTED)
        style.configure("Summary.TFrame", background="#dcebe1")
        style.configure("StatLabel.TLabel", background="#dcebe1", foreground=MUTED)
        style.configure("StatValue.TLabel", background="#dcebe1", font=("Segoe UI", 17, "bold"))
        style.configure("TButton", padding=(13, 7))
        style.configure("Primary.TButton", background=ACCENT, foreground=PANEL)
        style.map("Primary.TButton", background=[("disabled", "#557168"), ("active", "#194536")],
                  foreground=[("disabled", PANEL), ("active", PANEL)])
        style.configure("TNotebook", background=BACKGROUND, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(12, 7))
        style.configure("Treeview", rowheight=27, background=PANEL, fieldbackground=PANEL)
        style.configure("Treeview.Heading", background="#e6eee7", font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", PANEL)])

    def table(self, notebook, label, headings, expand_first=False, nested=False):
        frame = ttk.Frame(notebook)
        notebook.add(frame, text=label)
        columns = headings[1:] if nested else headings
        ids = tuple(f"col{index}" for index in range(len(columns)))
        tree = ttk.Treeview(frame, columns=ids, show="tree headings" if nested else "headings",
                            selectmode="browse")
        if nested:
            name, width = headings[0]
            tree.heading("#0", text=name, anchor="w")
            tree.column("#0", width=width, minwidth=220)
        for index, (name, width) in enumerate(columns):
            tree.heading(ids[index], text=name, anchor="w")
            tree.column(ids[index], width=width, minwidth=80, stretch=expand_first and index == 0 and not nested)
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return tree

    def choose_folder(self):
        selected = filedialog.askdirectory(parent=self.window, mustexist=True)
        if selected:
            self.scan(Path(selected))

    def scan(self, folder):
        self.folder = folder
        self.findings = None
        self.location.configure(text=str(folder))
        self.choose.configure(state="disabled")
        self.save.configure(state="disabled")
        for table in (self.groups, self.types, self.skips):
            table.delete(*table.get_children())
        for metric in self.metrics:
            metric.configure(text="—")
        self.status.configure(text="Scanning…")

        def worker():
            try:
                root = folder.resolve(strict=True)
                self.queue.put((root, audit(root), None))
            except OSError as error:
                self.queue.put((folder, None, error))

        threading.Thread(target=worker, daemon=True).start()
        self.window.after(75, self.receive)

    def receive(self):
        try:
            self.folder, self.findings, error = self.queue.get_nowait()
        except Empty:
            self.window.after(75, self.receive)
            return
        self.choose.configure(state="normal")
        if error:
            self.status.configure(text=f"Folder could not be scanned. {error}")
            return

        result = self.findings
        values = (f'{result["files"]:,}', format_size(result["bytes"]), f'{len(result["duplicate_groups"]):,}',
                  format_size(result["duplicate_extra_bytes"]))
        for metric, value in zip(self.metrics, values):
            metric.configure(text=value)
        for index, group in enumerate(result["duplicate_groups"], 1):
            parent = self.groups.insert("", "end", text=f'Group {index} · {len(group["paths"])} matching files',
                                        values=(format_size(group["bytes_per_file"]),
                                                format_size(group["extra_bytes"])), open=True)
            for path in group["paths"]:
                self.groups.insert(parent, "end", text=path)
        for extension, item in result["by_extension"].items():
            self.types.insert("", "end", values=(extension, f'{item["files"]:,}', format_size(item["bytes"])))
        for item in result["skipped"]:
            self.skips.insert("", "end", values=(item["path"], item["reason"]))
        self.status.configure(text=f'Scan complete. {len(result["skipped"]):,} skipped.')
        self.save.configure(state="normal")

    def save_report(self):
        if self.findings is None:
            return
        path = filedialog.asksaveasfilename(parent=self.window, title="Save a new report outside the scanned folder",
                                            initialfile="folder-audit.html", defaultextension=".html",
                                            filetypes=(("HTML report", "*.html"), ("JSON report", "*.json")))
        if not path:
            return
        try:
            saved = save_report(self.folder, Path(path), self.findings)
        except (OSError, ValueError) as error:
            messagebox.showerror("Report not saved", str(error), parent=self.window)
        else:
            self.status.configure(text=f"Report saved: {saved}")


if __name__ == "__main__":
    window = tk.Tk()
    FolderAudit(window)
    window.mainloop()
