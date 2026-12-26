"""Folder Audit desktop interface, in English and Arabic."""

import ctypes
import locale
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from audit_report import format_size, save_report
from folder_audit import Cancelled, __version__, audit, similar_images
from organize import LOG_NAME, LEGACY_LOG, preview, choose_keeper, move_copies, review_folder, undo


BACKGROUND = "#edf2ed"
PANEL = "#ffffff"
INK = "#1e2d2a"
MUTED = "#475f55"
ACCENT = "#235b48"

STRINGS = {
    "en": {
        "tagline": "Find exact copies in a folder and set the extras aside safely.",
        "choose": "Choose folder…", "cancel": "Cancel", "save": "Save report…", "language": "العربية",
        "none": "No folder selected", "start": "Choose a folder to start. Scanning only reads your files.",
        "files": "Files scanned", "size": "Total size", "groups": "Duplicate groups", "extra": "Extra bytes in copies",
        "tab_copies": "Exact duplicates", "tab_types": "File types", "tab_skipped": "Skipped items",
        "path": "Path", "role": "Plan", "file_size": "File size", "extension": "Extension", "count": "Files",
        "reason": "Reason", "filter": "Filter by name or type:", "keep_rule": "In each group keep:",
        "shortest": "The shortest path", "newest": "The newest copy", "oldest": "The oldest copy",
        "keep": "stays", "move": "extra copy", "group": "Group {n} · {count} matching files",
        "move_button": "Move extra copies to a review folder…", "undo_button": "Undo a move…",
        "open": "Open", "show": "Show in folder", "keep_this": "Keep this copy",
        "listing": "Listing files… {done}", "comparing": "Comparing files… {done} of {total}",
        "verifying": "Checking contents byte for byte… {done} of {total}",
        "done": "Scan complete. {skipped} skipped.", "cancelled": "Scan cancelled.",
        "failed": "Folder could not be scanned. {error}",
        "saved": "Report saved: {path}", "not_saved": "Report not saved",
        "pick_parent": "Where should the review folder be created? (outside the scanned folder)",
        "confirm": "Move {count} extra copies ({size}) to a review folder?\n\n{folder}\n\n"
                   "One copy of every file stays where it is. Nothing is deleted, and you can undo this.",
        "moving": "Moving…", "moved": "Moved {count} copies to {folder}", "kept_back": "{count} were left in place:",
        "pick_review": "Choose the review folder to undo", "restored": "Put back {count} files.",
        "no_log": "That folder has no Folder Audit move log.", "nothing": "There are no extra copies to move.",
        "preview": "Double-click a file to see it in its folder.",
    },
    "ar": {
        "tagline": "لاقي الملفات المكررة بأي مجلد، وحط النسخ الزيادة على جنب بأمان.",
        "choose": "اختار مجلد…", "cancel": "إلغاء", "save": "حفظ التقرير…", "language": "English",
        "none": "لسه ما اخترت مجلد", "start": "اختار مجلد لنبلّش. الفحص بس بيقرأ، وما بيغيّر اشي.",
        "files": "ملفات انفحصت", "size": "الحجم الكلي", "groups": "مجموعات مكررة", "extra": "حجم النسخ الزيادة",
        "tab_copies": "الملفات المكررة", "tab_types": "أنواع الملفات", "tab_skipped": "اللي ما انفحص",
        "path": "المسار", "role": "شو بيصير فيه", "file_size": "حجم الملف", "extension": "الامتداد", "count": "العدد",
        "reason": "السبب", "filter": "دوّر بالاسم أو النوع:", "keep_rule": "خلّي من كل مجموعة:",
        "shortest": "اللي مساره أقصر", "newest": "أحدث نسخة", "oldest": "أقدم نسخة",
        "keep": "بتضل", "move": "زيادة", "group": "مجموعة {n} · ملفات متطابقة: {count}",
        "move_button": "انقل النسخ الزيادة لمجلد مراجعة…", "undo_button": "تراجع عن نقل…",
        "open": "فتح", "show": "عرض بالمجلد", "keep_this": "خلّي هاي النسخة",
        "listing": "عم بعدّ الملفات… {done}", "comparing": "عم بقارن الملفات… {done} من {total}",
        "verifying": "عم بتأكد إن المحتوى نفسه بالزبط… {done} من {total}",
        "done": "خلص الفحص. ملفات ما انفحصت: {skipped}", "cancelled": "توقّف الفحص.",
        "failed": "ما قدرت أفحص المجلد. {error}",
        "saved": "انحفظ التقرير: {path}", "not_saved": "ما انحفظ التقرير",
        "pick_parent": "وين بدك نعمل مجلد المراجعة؟ (برّا المجلد اللي فحصته)",
        "confirm": "أنقل النسخ الزيادة ({count}، {size}) لمجلد مراجعة؟\n\n{folder}\n\n"
                   "بتضل نسخة وحدة من كل ملف بمكانها. ولا اشي بينحذف، وبتقدر ترجّع كل اشي.",
        "moving": "عم بنقل…", "moved": "النسخ اللي انتقلت: {count}\n{folder}", "kept_back": "ملفات ضلّت بمكانها: {count}",
        "pick_review": "اختار مجلد المراجعة لنرجّع ملفاته لمكانها", "restored": "الملفات اللي رجعت: {count}",
        "no_log": "هالمجلد ما فيه سجل نقل من Folder Audit.", "nothing": "ما في نسخ زيادة ننقلها.",
        "preview": "دبل كليك على الملف ليفتحلك مجلده.",
    },
}


def system_language():
    code = ""
    if sys.platform == "win32":
        try:
            code = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
        except (AttributeError, OSError):
            code = ""
    return "ar" if (code or locale.getlocale()[0] or "").lower().startswith("ar") else "en"


def open_path(path):
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["xdg-open", str(path)])


def show_in_folder(path):
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


class FolderAudit:
    def __init__(self, window, language=None):
        self.window = window
        self.language = language or system_language()
        self.folder = None
        self.findings = None
        self.keepers = []  # one kept path per duplicate group
        self.rows = {}     # tree item -> (group index, path)
        self.queue = Queue()
        self.cancelled = threading.Event()
        self.busy = False
        self.last_review = None
        self.rule = "shortest"
        self.filter = tk.StringVar()
        window.title("Folder Audit")
        scale = window.winfo_fpixels("1i") / 96
        self.px = lambda n: round(n * scale)
        width = min(self.px(940), window.winfo_screenwidth() - self.px(40))
        height = min(self.px(720), window.winfo_screenheight() - self.px(90))
        window.geometry(f"{width}x{height}")
        window.minsize(min(self.px(760), width), min(self.px(560), height))
        window.configure(background=BACKGROUND)
        self.style()
        self.body = None
        self.build()
        self.filter.trace_add("write", lambda *_: self.fill_groups())

    # ------------------------------------------------------------ text and layout
    def t(self, key, **values):
        text = STRINGS[self.language][key].format(**values)
        if self.language == "ar":  # Tk lays lines out left to right; embed each Arabic line
            text = "\n".join("\u202b" + line + "\u202c" if any("\u0600" <= c <= "\u06ff" for c in line) else line
                             for line in text.split("\n"))
        return text

    def build(self):
        if self.body is not None:
            self.body.destroy()
        rtl = self.language == "ar"
        start, end = ("right", "left") if rtl else ("left", "right")
        side = "e" if rtl else "w"
        body = self.body = ttk.Frame(self.window, padding=(24, 16))
        body.pack(expand=True, fill="both")

        header = ttk.Frame(body)
        header.pack(fill="x")
        ttk.Label(header, text="Folder Audit", style="Title.TLabel").pack(side=start)
        ttk.Button(header, text=self.t("language"), command=self.switch_language).pack(side=end)
        ttk.Label(body, text=self.t("tagline"), style="Note.TLabel").pack(anchor=side, pady=(1, 10))

        toolbar = ttk.Frame(body)
        toolbar.pack(fill="x", pady=(0, 8))
        self.choose = ttk.Button(toolbar, text=self.t("choose"), command=self.choose_folder, style="Primary.TButton")
        self.choose.pack(side=start)
        self.cancel = ttk.Button(toolbar, text=self.t("cancel"), command=self.cancelled.set)
        self.save = ttk.Button(toolbar, text=self.t("save"), command=self.save_report)
        self.save.pack(side=end)
        self.location = ttk.Label(body, text=str(self.folder or self.t("none")), style="Note.TLabel", wraplength=self.px(860))
        self.location.pack(anchor=side)
        self.progress = ttk.Progressbar(body, mode="determinate")

        self.summary = ttk.Frame(body, style="Summary.TFrame", padding=(13, 8))
        self.summary.pack(fill="x", pady=(8, 10))
        self.metrics = []
        for column, key in enumerate(("files", "size", "groups", "extra")):
            column = 3 - column if rtl else column
            self.summary.columnconfigure(column, weight=1, uniform="metrics")
            stat = ttk.Frame(self.summary, style="Summary.TFrame", padding=(4, 0))
            stat.grid(row=0, column=column, sticky="ew")
            ttk.Label(stat, text=self.t(key), style="StatLabel.TLabel").pack(anchor=side)
            value = ttk.Label(stat, text="—", style="StatValue.TLabel")
            value.pack(anchor=side)
            self.metrics.append(value)

        self.status = ttk.Label(body, text=self.t("start"), style="Note.TLabel", wraplength=self.px(860))
        self.status.pack(side="bottom", anchor=side, pady=(8, 0))
        notebook = ttk.Notebook(body)
        notebook.pack(expand=True, fill="both")

        copies = ttk.Frame(notebook, padding=(0, 6, 0, 0))
        notebook.add(copies, text=self.t("tab_copies"))
        options = ttk.Frame(copies)
        options.pack(fill="x", pady=(0, 6))
        ttk.Label(options, text=self.t("filter")).pack(side=start)
        ttk.Entry(options, textvariable=self.filter, width=22).pack(side=start, padx=8)
        rules = ("shortest", "newest", "oldest")
        labels = [self.t(rule) for rule in rules]
        picker = ttk.Combobox(options, values=labels, state="readonly", width=20)
        picker.current(rules.index(self.rule))
        picker.pack(side=end)
        picker.bind("<<ComboboxSelected>>", lambda e: self.set_rule(rules[picker.current()]))
        ttk.Label(options, text=self.t("keep_rule")).pack(side=end, padx=8)

        actions = ttk.Frame(copies)
        actions.pack(side="bottom", fill="x", pady=(6, 0))
        self.move = ttk.Button(actions, text=self.t("move_button"), command=self.move_extras,
                               style="Primary.TButton")
        self.move.pack(side=start)
        self.undo = ttk.Button(actions, text=self.t("undo_button"), command=self.undo_move)
        self.undo.pack(side=end)
        self.similar = ttk.Button(actions, text="صور متشابهة" if rtl else "Similar photos", command=self.photos)
        self.similar.pack(side=end, padx=6)
        ttk.Label(actions, text=self.t("preview"), style="Note.TLabel").pack(side=start, padx=10)

        self.groups = self.table(copies, (("path", 520), ("role", 130), ("file_size", 110)), nested=True)
        self.groups.tag_configure("keep", foreground=ACCENT)
        self.groups.bind("<Double-1>", lambda e: self.act(show_in_folder))
        self.groups.bind("<Button-3>", self.menu)

        types = ttk.Frame(notebook)
        notebook.add(types, text=self.t("tab_types"))
        self.types = self.table(types, (("extension", 260), ("count", 100), ("size", 120)))
        skipped = ttk.Frame(notebook)
        notebook.add(skipped, text=self.t("tab_skipped"))
        self.skips = self.table(skipped, (("path", 480), ("reason", 300)))
        self.show_findings()
        self.set_busy(self.busy)

    def style(self):
        style = ttk.Style(self.window)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground=INK)
        style.configure("TFrame", background=BACKGROUND)
        style.configure("TLabel", background=BACKGROUND)
        style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        style.configure("Note.TLabel", foreground=MUTED)
        style.configure("Summary.TFrame", background="#dcebe1")
        style.configure("StatLabel.TLabel", background="#dcebe1", foreground=MUTED)
        style.configure("StatValue.TLabel", background="#dcebe1", font=("Segoe UI", 16, "bold"))
        style.configure("TButton", padding=(13, 6))
        style.configure("Primary.TButton", background=ACCENT, foreground=PANEL)
        style.map("Primary.TButton", background=[("disabled", "#8aa298"), ("active", "#194536")],
                  foreground=[("disabled", PANEL), ("active", PANEL)])
        style.configure("TNotebook", background=BACKGROUND, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(12, 6))
        style.configure("Treeview", rowheight=round(self.window.winfo_fpixels("1i") / 96 * 26),
                        background=PANEL, fieldbackground=PANEL)
        style.configure("Treeview.Heading", background="#e6eee7", font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", PANEL)])

    def table(self, parent, headings, nested=False):
        frame = ttk.Frame(parent)
        frame.pack(expand=True, fill="both")
        columns = headings[1:] if nested else headings
        ids = tuple(f"col{index}" for index in range(len(columns)))
        tree = ttk.Treeview(frame, columns=ids, show="tree headings" if nested else "headings", height=5)
        if nested:
            key, width = headings[0]
            tree.heading("#0", text=self.t(key), anchor="w")
            tree.column("#0", width=self.px(width), minwidth=self.px(220))
        for index, (key, width) in enumerate(columns):
            tree.heading(ids[index], text=self.t(key), anchor="w")
            tree.column(ids[index], width=self.px(width), minwidth=self.px(80), stretch=not nested and index == 0)
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vertical.set)
        vertical.pack(side="right", fill="y")
        tree.pack(side="left", expand=True, fill="both")
        return tree

    def switch_language(self):
        self.language = "en" if self.language == "ar" else "ar"
        self.build()

    # ------------------------------------------------------------ scanning
    def set_busy(self, busy):
        self.busy = busy
        rtl = self.language == "ar"
        self.choose.configure(state="disabled" if busy else "normal")
        ready = "normal" if self.findings is not None and not busy else "disabled"
        self.save.configure(state=ready)
        self.similar.configure(state=ready)
        self.move.configure(state=ready if self.keepers else "disabled")
        self.undo.configure(state="disabled" if busy else "normal")
        if busy:
            self.cancel.pack(side="right" if rtl else "left", padx=8)
            self.progress.pack(fill="x", pady=(6, 0), before=self.summary)
        else:
            self.cancel.pack_forget()
            self.progress.pack_forget()

    def choose_folder(self):
        selected = filedialog.askdirectory(parent=self.window, mustexist=True)
        if selected:
            self.scan(Path(selected))

    def scan(self, folder):
        self.folder = folder
        self.findings = None
        self.keepers = []
        self.cancelled.clear()
        self.location.configure(text=str(folder))
        self.show_findings()
        self.set_busy(True)

        def work():
            root = folder.resolve(strict=True)
            last = [0.0]

            def report(stage, done, total):
                import time
                if time.monotonic() - last[0] > 0.08 or done == total:
                    last[0] = time.monotonic()
                    self.queue.put(("progress", (stage, done, total)))

            self.images = []
            findings = audit(root, report, self.cancelled, self.images)
            return root, findings

        self.run(work, self.scanned)

    def run(self, work, then):
        """work() on a thread, then then(result, error) back on the window's thread."""
        def worker():
            try:
                self.queue.put(("done", (work(), None)))
            except Exception as error:  # noqa: BLE001 - shown to the person
                self.queue.put(("done", (None, error)))

        threading.Thread(target=worker, daemon=True).start()

        def receive():
            try:
                while True:
                    kind, value = self.queue.get_nowait()
                    if kind == "done":
                        then(*value)
                        return
                    stage, done, total = value
                    self.status.configure(text=self.t(stage, done=f"{done:,}", total=f"{total:,}"))
                    self.progress.configure(maximum=max(total, 1), value=done if total else 0)
            except Empty:
                pass
            self.window.after(75, receive)

        self.window.after(75, receive)

    def scanned(self, result, error):
        if error is None:
            self.folder, self.findings = result
            self.choose_keepers()
        self.set_busy(False)
        self.show_findings()
        self.set_busy(False)
        if isinstance(error, Cancelled):
            self.status.configure(text=self.t("cancelled"))
        elif error is not None:
            self.status.configure(text=self.t("failed", error=error))
        else:
            self.status.configure(text=self.t("done", skipped=f"{len(self.findings['skipped']):,}"))

    # ------------------------------------------------------------ results
    def choose_keepers(self):
        self.keepers = []
        for group in self.findings["duplicate_groups"]:
            try:
                self.keepers.append(choose_keeper(self.folder, group["paths"], self.rule))
            except OSError:
                self.keepers.append(group["paths"][0])

    def set_rule(self, rule):
        self.rule = rule
        if self.findings:
            self.choose_keepers()
            self.fill_groups()

    def shown_groups(self):
        wanted = self.filter.get().strip().casefold()
        if not self.findings:
            return []
        return [(i, g) for i, g in enumerate(self.findings["duplicate_groups"])
                if not wanted or any(wanted in path.casefold() for path in g["paths"])]

    def fill_groups(self):
        self.groups.delete(*self.groups.get_children())
        self.rows = {}
        for index, group in self.shown_groups():
            parent = self.groups.insert("", "end", open=True, text=self.t("group", n=index + 1, count=len(group["paths"])),
                                        values=("", format_size(group["bytes_per_file"])))
            self.rows[parent] = (index, None)
            for path in group["paths"]:
                kept = path == self.keepers[index]
                item = self.groups.insert(parent, "end", text=path, tags=("keep",) if kept else (),
                                          values=(self.t("keep" if kept else "move"), ""))
                self.rows[item] = (index, path)

    def show_findings(self):
        self.fill_groups()
        self.types.delete(*self.types.get_children())
        self.skips.delete(*self.skips.get_children())
        result = self.findings
        if result is None:
            for metric in self.metrics:
                metric.configure(text="—")
            return
        values = (f'{result["files"]:,}', format_size(result["bytes"]), f'{len(result["duplicate_groups"]):,}',
                  format_size(result["duplicate_extra_bytes"]))
        for metric, value in zip(self.metrics, values):
            metric.configure(text=value)
        for extension, item in sorted(result["by_extension"].items(), key=lambda pair: -pair[1]["bytes"]):
            self.types.insert("", "end", values=(extension, f'{item["files"]:,}', format_size(item["bytes"])))
        for item in result["skipped"]:
            self.skips.insert("", "end", values=(item["path"], item["reason"]))

    def selected_file(self):
        for item in self.groups.selection():
            index, path = self.rows.get(item, (None, None))
            if path:
                return index, path
        return None, None

    def act(self, action):
        _, path = self.selected_file()
        if path:
            try:
                action(str(self.folder / path))
            except OSError as error:
                self.status.configure(text=str(error))

    def keep_selected(self):
        index, path = self.selected_file()
        if path:
            self.keepers[index] = path
            self.fill_groups()

    def menu(self, event):
        item = self.groups.identify_row(event.y)
        if not item or not self.rows.get(item, (None, None))[1]:
            return
        self.groups.selection_set(item)
        menu = tk.Menu(self.window, tearoff=False)
        menu.add_command(label=self.t("open"), command=lambda: self.act(open_path))
        menu.add_command(label=self.t("show"), command=lambda: self.act(show_in_folder))
        menu.add_command(label=self.t("keep_this"), command=self.keep_selected)
        menu.tk_popup(event.x_root, event.y_root)

    # ------------------------------------------------------------ moving and saving
    def plan(self):
        """(kept, extras) for the selected groups, or for every group shown when none is selected."""
        chosen = {self.rows[item][0] for item in self.groups.selection() if item in self.rows}
        return [(self.keepers[i], [p for p in g["paths"] if p != self.keepers[i]])
                for i, g in self.shown_groups() if not chosen or i in chosen], chosen

    def photos(self):
        from itertools import islice
        arabic = self.language == "ar"
        title = "معاينة فقط · حتى 50 زوجًا" if arabic else "Preview only · up to 50 pairs"
        self.cancelled.clear()
        self.set_busy(True)

        def done(pairs, error):
            self.set_busy(False)
            if isinstance(error, Cancelled):
                return
            if error or not pairs:
                messagebox.showinfo(title, str(error) if error else ("لا توجد اقتراحات" if arabic else "No matches"),
                                    parent=self.window)
                return
            from PIL import ImageTk
            win = tk.Toplevel(self.window)
            win.title(title)
            labels = [ttk.Label(win, compound="top", wraplength=230) for _ in range(2)]
            for i, label in enumerate(labels):
                label.grid(row=0, column=i, padx=10, pady=10)

            def show(n):
                a, left, b, right = pairs[n]
                for label, path, image in zip(labels, (a, b), (left, right)):
                    label.photo = ImageTk.PhotoImage(image)
                    label.configure(text=str(path.relative_to(self.folder)), image=label.photo)
                next_pair.configure(text=f"{n + 1} / {len(pairs)}  →",
                                    command=lambda: show((n + 1) % len(pairs)))

            next_pair = ttk.Button(win)
            next_pair.grid(row=1, columnspan=2, pady=8)
            win.transient(self.window)
            win.grab_set()
            show(0)

        self.run(lambda: list(islice(similar_images(self.images, self.cancelled), 50)), done)

    def move_extras(self):
        groups, chosen = self.plan()
        count = sum(len(extras) for _, extras in groups)
        if not count:
            messagebox.showinfo("Folder Audit", self.t("nothing"), parent=self.window)
            return
        parent = filedialog.askdirectory(parent=self.window, title=self.t("pick_parent"),
                                         initialdir=str(self.folder.parent))
        if not parent:
            return
        destination = review_folder(parent)
        sizes = {keeper: g["bytes_per_file"] for g in self.findings["duplicate_groups"]
                 for keeper in g["paths"]}
        total = sum(sizes[keeper] * len(extras) for keeper, extras in groups)
        if not messagebox.askyesno("Folder Audit", self.t("confirm", count=count, size=format_size(total),
                                                          folder=destination), parent=self.window):
            return
        folder = self.folder
        self.set_busy(True)
        self.cancel.pack_forget()  # a move is never left half done
        self.status.configure(text=self.t("moving"))

        def moved(result, error):
            self.set_busy(False)
            if error is not None:
                messagebox.showerror("Folder Audit", str(error), parent=self.window)
                return
            count, problems = result
            self.last_review = destination
            message = self.t("moved", count=count, folder=destination)
            if problems:
                message += "\n\n" + self.t("kept_back", count=len(problems)) + "\n" + "\n".join(
                    f"{name}: {why}" for name, why in problems[:12])
            messagebox.showinfo("Folder Audit", message, parent=self.window)
            self.scan(folder)

        self.run(lambda: move_copies(folder, groups, destination), moved)

    def undo_move(self):
        chosen = filedialog.askdirectory(parent=self.window, title=self.t("pick_review"), mustexist=True,
                                         initialdir=str(self.last_review or (self.folder.parent if self.folder else "")))
        if not chosen:
            return
        if not any((Path(chosen) / name).is_file() for name in (LOG_NAME, LEGACY_LOG)):
            messagebox.showerror("Folder Audit", self.t("no_log"), parent=self.window)
            return
        try:
            arabic = self.language == "ar"
            original = filedialog.askdirectory(parent=self.window, mustexist=True,
                title="اختر المجلد الأصلي" if arabic else "Select the original folder",
                initialdir=str(self.folder or Path(chosen).parent))
            if not original:
                return
            names = list(preview(chosen, original))
            label = "استعادة الملفات" if arabic else "Restore files"
            summary = f"{label} ({len(names)})\n{original}\n\n" + "\n".join(names[:12])
            if not names or not messagebox.askyesno("Folder Audit", summary, parent=self.window):
                return
            self.set_busy(True)
            self.cancel.pack_forget()
            self.run(lambda: undo(chosen, original), self.restored)
        except (OSError, ValueError, KeyError) as error:
            messagebox.showerror("Folder Audit", str(error), parent=self.window)
            return

    def restored(self, result, error):
        self.set_busy(False)
        if error is not None:
            messagebox.showerror("Folder Audit", str(error), parent=self.window)
            return
        restored, problems = result
        message = self.t("restored", count=restored)
        if problems:
            message += "\n\n" + "\n".join(f"{name}: {why}" for name, why in problems[:12])
        messagebox.showinfo("Folder Audit", message, parent=self.window)
        if self.folder:
            self.scan(self.folder)

    def save_report(self):
        if self.findings is None:
            return
        path = filedialog.asksaveasfilename(parent=self.window, initialfile="folder-audit.html",
                                            defaultextension=".html",
                                            filetypes=(("HTML report", "*.html"), ("JSON report", "*.json")))
        if not path:
            return
        try:
            saved = save_report(self.folder, Path(path), self.findings)
        except (OSError, ValueError) as error:
            messagebox.showerror(self.t("not_saved"), str(error), parent=self.window)
        else:
            self.status.configure(text=self.t("saved", path=saved))


def main():
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    window = tk.Tk()
    app = FolderAudit(window)
    if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):  # a folder dropped on the .exe
        window.after(200, app.scan, Path(sys.argv[1]))
    window.mainloop()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--self-test"]:
        from release_check import run
        sys.exit(run(FolderAudit))
    main()
