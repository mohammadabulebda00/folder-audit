"""Set extra copies aside in a review folder, and put them back. Nothing is ever deleted.

Every move is written to a log inside the review folder before it happens, so it can be undone
even if the computer stops halfway.
"""

from datetime import datetime
import json
import os
from pathlib import Path
import shutil

from folder_audit import fingerprint

LOG_NAME = "folder-audit-moves.json"


def choose_keeper(root, paths, rule="shortest"):
    """Which copy stays: the shortest path, the newest file or the oldest file."""
    if rule in ("newest", "oldest"):
        pick = max if rule == "newest" else min
        return pick(paths, key=lambda name: (root / name).stat().st_mtime)
    return min(paths, key=lambda name: (name.count("/"), len(name), name))


def _digest(path):
    info = path.stat()
    return fingerprint(path, (info.st_size, info.st_mtime_ns))


def _write_log(log, entries):
    temporary = log.with_suffix(".tmp")
    temporary.write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporary, log)


def review_folder(parent):
    """A new, dated folder for one round of moves."""
    base = Path(parent) / f"Folder Audit review {datetime.now():%Y-%m-%d %H-%M-%S}"
    folder, number = base, 1
    while folder.exists():
        number += 1
        folder = Path(f"{base} ({number})")
    return folder


def move_copies(root, groups, destination):
    """Move copies out of root into destination, keeping one file of every group in place.

    groups: [(kept relative path, [relative paths to move])]. Each file is compared with the kept
    one again right before it moves, and is left alone when they no longer match.
    Returns (moved count, [(path, why it stayed)]).
    """
    root, destination = Path(root).resolve(), Path(destination).resolve()
    if destination.is_relative_to(root):
        raise ValueError("choose a review folder outside the scanned folder")
    destination.mkdir(parents=True, exist_ok=True)
    log = destination / LOG_NAME
    entries = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
    moved, problems = 0, []
    for keeper, copies in groups:
        try:
            wanted = _digest(root / keeper)
        except OSError as error:
            problems += [(name, f"the kept copy could not be read: {error}") for name in copies]
            continue
        for name in copies:
            source, target = root / name, destination / name
            try:
                if os.path.samefile(source, root / keeper):
                    problems.append((name, "it is the kept file itself"))
                elif _digest(source) != wanted:
                    problems.append((name, "it changed since the scan"))
                elif target.exists():
                    problems.append((name, "a file with this name is already in the review folder"))
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    entries.append({"from": str(source), "to": str(target)})
                    _write_log(log, entries)
                    shutil.move(str(source), str(target))
                    moved += 1
            except OSError as error:
                problems.append((name, error.strerror or str(error)))
    return moved, problems


def undo(destination):
    """Put every moved file back where it was. Never overwrites. Returns (restored, problems)."""
    log = Path(destination) / LOG_NAME
    entries = json.loads(log.read_text(encoding="utf-8"))
    restored, problems, left = 0, [], []
    for entry in entries:
        source, target = Path(entry["from"]), Path(entry["to"])
        if not target.exists():
            continue  # never moved, or already put back
        if source.exists():
            problems.append((str(source), "a file is already there"))
            left.append(entry)
            continue
        try:
            source.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(target), str(source))
            restored += 1
        except OSError as error:
            problems.append((str(source), error.strerror or str(error)))
            left.append(entry)
    _write_log(log, left)
    return restored, problems
