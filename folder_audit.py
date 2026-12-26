"""Inventory a folder and report exact duplicates without changing its files."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import stat
import sys

from audit_report import json_report, report_path, save_report


__version__ = "0.2.0"
CHUNK_SIZE = 1024 * 1024
SAMPLE_SIZE = 64 * 1024
THREADS = 8
WINDOWS_REMOTE_ATTRIBUTES = 0x1000 | 0x40000 | 0x400000
WINDOWS_JUNCTION_TAG = 0xA0000003


def is_remote_placeholder(info):
    return bool(getattr(info, "st_file_attributes", 0) & WINDOWS_REMOTE_ATTRIBUTES)


class Cancelled(Exception):
    """The person pressed Cancel."""


def sample(path, size):
    """A cheap first look: the start and the end of a file. Different samples mean different files."""
    with path.open("rb") as source:
        digest = hashlib.sha256(source.read(SAMPLE_SIZE))
        if size > SAMPLE_SIZE:
            source.seek(max(SAMPLE_SIZE, size - SAMPLE_SIZE))
            digest.update(source.read(SAMPLE_SIZE))
    return digest.hexdigest()


def fingerprint(path, expected, cancelled=None):
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        if (before.st_size, before.st_mtime_ns) != expected:
            raise OSError("file changed after inventory")
        digest = hashlib.sha256()
        for chunk in iter(lambda: source.read(CHUNK_SIZE), b""):
            if cancelled is not None and cancelled.is_set():
                raise Cancelled
            digest.update(chunk)
        after = os.fstat(source.fileno())
        if (after.st_size, after.st_mtime_ns) != expected:
            raise OSError("file changed while reading")
        return digest.hexdigest()


def audit(root, progress=None, cancelled=None, images=None):
    """Inventory root. progress(stage, done, total) is called while working; cancelled is a threading.Event."""
    sizes = defaultdict(list)
    extensions = defaultdict(lambda: {"files": 0, "bytes": 0})
    skipped = []
    directories = [root]
    file_count = 0
    total_bytes = 0
    empty_files = 0

    def record(path, reason):
        skipped.append({"path": path.relative_to(root).as_posix(), "reason": reason})

    def step(stage, done, total=0):
        if cancelled is not None and cancelled.is_set():
            raise Cancelled
        if progress is not None:
            progress(stage, done, total)

    while directories:
        step("listing", file_count)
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
                if images is not None and extension in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
                    images.append(path)
                extensions[extension]["files"] += 1
                extensions[extension]["bytes"] += info.st_size
                if info.st_size:
                    sizes[info.st_size].append((path, info.st_mtime_ns))
                else:
                    empty_files += 1
            else:
                record(path, "not a regular file")

    def read_all(stage, items, work):
        """work(item) for every item, a few at a time. Yields (item, result) for those that could be read."""
        def safe(item):
            if cancelled is not None and cancelled.is_set():
                return None, Cancelled()
            try:
                return work(item), None
            except (OSError, Cancelled) as error:
                return None, error

        with ThreadPoolExecutor(max_workers=THREADS) as pool:
            for number, (item, (result, error)) in enumerate(zip(items, pool.map(safe, items)), 1):
                step(stage, number, len(items))
                if error is None:
                    yield item, result
                elif isinstance(error, Cancelled):
                    raise error
                else:
                    record(item[1], error.strerror or str(error))

    candidates = []
    for size, same_size in sizes.items():
        if len(same_size) < 2:
            continue
        seen_files = {}
        for path, modified in sorted(same_size):
            try:
                info = os.stat(path)
            except OSError as error:
                record(path, error.strerror or str(error))
                continue
            identity = (info.st_dev, info.st_ino)
            if info.st_ino and identity in seen_files:  # one file with two names takes space only once
                record(path, "hard link to " + seen_files[identity].relative_to(root).as_posix())
                continue
            seen_files[identity] = path
            candidates.append((size, path, modified))

    by_sample = defaultdict(list)
    for item, digest in read_all("comparing", candidates, lambda item: sample(item[1], item[0])):
        by_sample[(item[0], digest)].append(item)
    likely = [item for group in by_sample.values() if len(group) > 1 for item in group]

    by_digest = defaultdict(list)
    for item, digest in read_all("verifying", likely,
                                 lambda item: fingerprint(item[1], (item[0], item[2]), cancelled)):
        by_digest[(item[0], digest)].append(item[1].relative_to(root).as_posix())
    duplicates = [{"bytes_per_file": size, "extra_bytes": size * (len(names) - 1), "paths": sorted(names)}
                  for (size, _), names in by_digest.items() if len(names) > 1]

    return {
        "files": file_count,
        "bytes": total_bytes,
        "empty_files": empty_files,
        "by_extension": dict(sorted(extensions.items())),
        "duplicate_groups": sorted(duplicates, key=lambda group: (-group["extra_bytes"], group["paths"])),
        "duplicate_extra_bytes": sum(group["extra_bytes"] for group in duplicates),
        "skipped": sorted(skipped, key=lambda item: item["path"]),
    }


def similar_images(paths, cancelled):
    """Read-only suggestions. These never enter the duplicate move plan."""
    from PIL import Image, ImageOps
    buckets = defaultdict(list)
    for path in paths:
        if cancelled.is_set():
            raise Cancelled
        try:
            info = path.stat(follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or is_remote_placeholder(info) or path.resolve() != path:
                continue
            with Image.open(path) as image:
                if image.width * image.height > 40_000_000:
                    continue
                image.draft("RGB", (256, 256))
                thumb = ImageOps.exif_transpose(image)
                thumb.thumbnail((220, 150))
                small = thumb.convert("RGB").resize((8, 8))
                pixels = small.tobytes()
                average = tuple(v // 32 for v in small.resize((1, 1)).getpixel((0, 0)))
                bucket = buckets[average]
                for other, previous in bucket:
                    if sum(abs(a - b) for a, b in zip(pixels, previous)) <= len(pixels) * 10:
                        if other.resolve() != other or is_remote_placeholder(other.stat()):
                            continue
                        with Image.open(other) as prior:
                            if prior.width * prior.height > 40_000_000:
                                continue
                            prior.draft("RGB", (256, 256))
                            preview = ImageOps.exif_transpose(prior)
                            preview.thumbnail((220, 150))
                            yield other, preview, path, thumb
                        break
                else:
                    if len(bucket) < 12:
                        bucket.append((path, pixels))
        except (OSError, ValueError, Image.DecompressionBombError):
            continue


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Folder to scan recursively")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--report", type=Path, help="Save a new HTML (.html) or JSON report")
    output.add_argument("--json", action="store_true", help="Write the JSON report to stdout")
    args = parser.parse_args()
    try:
        root = args.folder.resolve(strict=True)
        if not root.is_dir():
            parser.error("folder must be a directory")
        if args.report:
            try:
                report = report_path(root, args.report)
            except ValueError as error:
                parser.error(str(error))
        findings = audit(root)
        if args.json:
            sys.stdout.buffer.write(json_report(findings).encode("utf-8"))
        else:
            if args.report:
                save_report(root, report, findings)
            print(f"Files: {findings['files']:,}")
            print(f"Bytes: {findings['bytes']:,}")
            print(f"Duplicate groups: {len(findings['duplicate_groups']):,}")
            print(f"Extra bytes in duplicate groups: {findings['duplicate_extra_bytes']:,}")
            print(f"Skipped: {len(findings['skipped']):,}")
    except (OSError, ValueError) as error:
        parser.exit(1, f"folder-audit: {error}\n")


if __name__ == "__main__":
    main()
