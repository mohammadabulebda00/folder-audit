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

LOG_NAME = "folder-audit-moves.jsonl"
LEGACY_LOG = "folder-audit-moves.json"


def choose_keeper(root, paths, rule="shortest"):
    """Which copy stays: the shortest path, the newest file or the oldest file."""
    if rule in ("newest", "oldest"):
        pick = max if rule == "newest" else min
        return pick(paths, key=lambda name: (root / name).stat().st_mtime)
    return min(paths, key=lambda name: (name.count("/"), len(name), name))


def _digest(path):
    info = path.stat()
    return fingerprint(path, (info.st_size, info.st_mtime_ns))


def _inside(base, name):
    if not isinstance(name, str) or not name or ":" in name or "\x00" in name:
        raise ValueError("invalid file name")
    rel = Path(name)
    if rel.anchor or not rel.parts or ".." in rel.parts or rel.is_reserved():
        raise ValueError("invalid relative path")
    path = base / rel
    if path.resolve() != path or path.is_symlink():
        raise ValueError("links cannot be moved")
    return path


def _record(stream, **entry):
    stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


def _transfer(source, target, digest):
    """Never overwrite an existing path, even if another process creates it."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
    except FileExistsError:
        raise
    except OSError:
        with source.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
            dst.flush()
            os.fsync(dst.fileno())
        shutil.copystat(source, target)
    if _digest(target) != digest or _digest(source) != digest:
        raise OSError("content changed, both paths retained")
    source.unlink()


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
    if root.is_relative_to(destination):
        raise ValueError("choose separate folders")
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ValueError("choose a new empty review folder")
    with (destination / LOG_NAME).open("x", encoding="utf-8") as stream:
        _record(stream, root=str(root), version=2)
        return _move(root, groups, destination, stream)


def _move(root, groups, destination, stream):
    moved, problems = 0, []
    for keeper, copies in groups:
        try:
            wanted = _digest(_inside(root, keeper))
        except OSError as error:
            problems += [(name, f"the kept copy could not be read: {error}") for name in copies]
            continue
        for name in copies:
            source, target = _inside(root, name), _inside(destination / "files", name)
            try:
                if os.path.samefile(source, root / keeper):
                    problems.append((name, "it is the kept file itself"))
                elif _digest(source) != wanted:
                    problems.append((name, "it changed since the scan"))
                elif target.exists():
                    problems.append((name, "a file with this name is already in the review folder"))
                else:
                    if _digest(root / keeper) != wanted:
                        raise OSError("kept copy changed")
                    _record(stream, name=name, digest=wanted, state="pending")
                    _transfer(source, target, wanted)
                    _record(stream, name=name, digest=wanted, state="moved")
                    moved += 1
            except OSError as error:
                problems.append((name, error.strerror or str(error)))
    return moved, problems


def preview(destination, root):
    destination, root = Path(destination).resolve(), Path(root).resolve()
    if not root.is_dir() or root.is_relative_to(destination) or destination.is_relative_to(root):
        raise ValueError("select the separate original folder")
    log = _inside(destination, LOG_NAME)
    if not log.exists():
        raise ValueError("Legacy log has no fingerprints. Review and restore the files manually.")
    if log.stat().st_nlink != 1:
        raise ValueError("linked log")
    pending = {}
    with log.open(encoding="utf-8") as stream:
        if json.loads(stream.readline()) != {"root": str(root), "version": 2}:
            raise ValueError("original folder does not match")
        for line in stream:
            row = json.loads(line)
            if not isinstance(row, dict) or row.get("state") not in ("pending", "moved", "restored"):
                raise ValueError("invalid review record")
            name = row["name"]
            source = _inside(root, name)
            target = _inside(destination / "files", name)
            if row["state"] == "restored":
                pending.pop(name, None)
            else:
                pending[name] = (source, target, row["digest"])
    return pending


def undo(destination, root):
    """The user supplies the trusted original root independently of the log."""
    pending = preview(destination, root)
    restored, problems = 0, []
    with (Path(destination) / LOG_NAME).open("a", encoding="utf-8") as stream:
        for name, (source, target, digest) in pending.items():
            try:
                if source.exists():
                    raise OSError("a file is already there")
                if not target.is_file() or _digest(target) != digest:
                    raise OSError("missing or changed review file")
                if source.resolve() != source or target.resolve() != target:
                    raise OSError("folder changed")
                _transfer(target, source, digest)
                _record(stream, name=name, state="restored")
                restored += 1
            except OSError as error:
                problems.append((str(source), str(error)))
    return restored, problems
