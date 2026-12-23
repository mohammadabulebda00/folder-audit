"""Inventory a folder and report exact duplicates without changing its files."""

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import stat
import sys


CHUNK_SIZE = 1024 * 1024
WINDOWS_REMOTE_ATTRIBUTES = 0x1000 | 0x40000 | 0x400000
WINDOWS_JUNCTION_TAG = 0xA0000003


def is_remote_placeholder(info):
    return bool(getattr(info, "st_file_attributes", 0) & WINDOWS_REMOTE_ATTRIBUTES)


def fingerprint(path, expected):
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        if (before.st_size, before.st_mtime_ns) != expected:
            raise OSError("file changed after inventory")
        digest = hashlib.sha256()
        for chunk in iter(lambda: source.read(CHUNK_SIZE), b""):
            digest.update(chunk)
        after = os.fstat(source.fileno())
        if (after.st_size, after.st_mtime_ns) != expected:
            raise OSError("file changed while reading")
        return digest.hexdigest()


def audit(root):
    sizes = defaultdict(list)
    extensions = defaultdict(lambda: {"files": 0, "bytes": 0})
    skipped = []
    directories = [root]
    file_count = 0
    total_bytes = 0
    empty_files = 0

    def record(path, reason):
        skipped.append({"path": path.relative_to(root).as_posix(), "reason": reason})

    while directories:
        directory = directories.pop()
        try:
            with os.scandir(directory) as entries:
                children = sorted(entries, key=lambda entry: entry.name)
        except OSError as error:
            record(directory, error.strerror or str(error))
            continue
        for entry in children:
            path = Path(entry.path)
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError as error:
                record(path, error.strerror or str(error))
                continue
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_reparse_tag", 0) == WINDOWS_JUNCTION_TAG:
                record(path, "symbolic link or junction")
            elif is_remote_placeholder(info):
                record(path, "online-only file or folder")
            elif stat.S_ISDIR(info.st_mode):
                directories.append(path)
            elif stat.S_ISREG(info.st_mode):
                file_count += 1
                total_bytes += info.st_size
                extension = path.suffix.casefold() or "(none)"
                extensions[extension]["files"] += 1
                extensions[extension]["bytes"] += info.st_size
                if info.st_size:
                    sizes[info.st_size].append((path, info.st_mtime_ns))
                else:
                    empty_files += 1
            else:
                record(path, "not a regular file")

    duplicates = []
    for size, candidates in sizes.items():
        if len(candidates) < 2:
            continue
        by_digest = defaultdict(list)
        for path, modified in candidates:
            try:
                digest = fingerprint(path, (size, modified))
            except OSError as error:
                record(path, error.strerror or str(error))
                continue
            by_digest[digest].append(path.relative_to(root).as_posix())
        for names in by_digest.values():
            if len(names) > 1:
                duplicates.append({
                    "bytes_per_file": size,
                    "extra_bytes": size * (len(names) - 1),
                    "paths": sorted(names),
                })

    return {
        "files": file_count,
        "bytes": total_bytes,
        "empty_files": empty_files,
        "by_extension": dict(sorted(extensions.items())),
        "duplicate_groups": sorted(duplicates, key=lambda group: (-group["extra_bytes"], group["paths"])),
        "duplicate_extra_bytes": sum(group["extra_bytes"] for group in duplicates),
        "skipped": sorted(skipped, key=lambda item: item["path"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Folder to scan recursively")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--report", type=Path, help="Write a new JSON report to this path")
    output.add_argument("--json", action="store_true", help="Write the JSON report to stdout")
    args = parser.parse_args()
    try:
        root = args.folder.resolve(strict=True)
        if not root.is_dir():
            parser.error("folder must be a directory")
        if args.report:
            report = args.report.resolve()
            if report.is_relative_to(root):
                parser.error("choose a report path outside the scanned folder")
            if report.exists():
                parser.error("the report already exists; choose a new filename")
        findings = audit(root)
        payload = json.dumps(findings, ensure_ascii=False, indent=2) + "\n"
        if args.json:
            sys.stdout.buffer.write(payload.encode("utf-8"))
        else:
            if args.report:
                with report.open("x", encoding="utf-8") as stream:
                    stream.write(payload)
            print(f"Files: {findings['files']:,}")
            print(f"Bytes: {findings['bytes']:,}")
            print(f"Duplicate groups: {len(findings['duplicate_groups']):,}")
            print(f"Extra bytes in duplicate groups: {findings['duplicate_extra_bytes']:,}")
            print(f"Skipped: {len(findings['skipped']):,}")
    except OSError as error:
        parser.exit(1, f"folder-audit: {error}\n")


if __name__ == "__main__":
    main()
