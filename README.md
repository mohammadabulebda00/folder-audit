# Folder Audit

[Windows x64 · FolderAudit.exe](https://github.com/mohammadabulebda00/folder-audit/releases/latest/download/FolderAudit.exe) · [Release notes](https://github.com/mohammadabulebda00/folder-audit/releases/latest) · [SHA-256](https://github.com/mohammadabulebda00/folder-audit/releases/latest/download/SHA256SUMS.txt)

[![Tests](https://github.com/mohammadabulebda00/folder-audit/actions/workflows/tests.yml/badge.svg)](https://github.com/mohammadabulebda00/folder-audit/actions/workflows/tests.yml)

Folder Audit finds exact duplicate files in a folder, and can move the extra copies to a review folder, with undo. Nothing is ever deleted. The scan only reads your files. It skips symlinks, Windows junctions, and files marked as online-only.

![Folder Audit scans a demo Downloads folder (12 files, 4 duplicate groups, 13.05 MiB in extra copies), changes which copy stays, then moves the extras to a review folder, leaving no duplicates](docs/folder-audit.gif)

## Download

**[Download FolderAudit.exe for Windows](https://github.com/mohammadabulebda00/folder-audit/releases/latest)**. One file, no installation, no Python. The EXE is unsigned. Verify its SHA-256 checksum before opening it.

![Folder Audit HTML report showing two duplicate groups and totals by file type](docs/example-report.webp)

Example report generated from a synthetic folder.

## Run

Requires Python 3.10 or later. The desktop interface uses Tkinter, included with the standard Windows Python installer.

### Desktop interface

Open **FolderAudit.exe** (or run `python folder_audit_gui.pyw`), in English or Arabic.

1. **Choose folder**. A progress bar shows the work, and **Cancel** stops it.
2. In each group one file is marked **stays**: the shortest path, the newest or the oldest, as you choose. Right-click any copy to keep that one instead. Filter by name or type (`.jpg`, `invoices/`).
3. **Move extra copies to a review folder** moves the others out of the folder, keeping their subfolders. Each file is compared with the kept one again just before it moves.
4. Check the review folder at your leisure. **Undo a move** puts everything back.

**Save report** writes an HTML or JSON copy outside the scanned folder.

### Command line

```sh
python folder_audit.py "path/to/folder"
python folder_audit.py "path/to/folder" --report "folder-report.json"
python folder_audit.py "path/to/folder" --report "folder-report.html"
python folder_audit.py "path/to/folder" --json
```

Run from outside the scanned folder if you use the relative report path above. Reports go outside the scanned folder and an existing report is never overwritten.

## Read the report

- `by_extension` gives file counts and bytes for each extension.
- `duplicate_groups` lists matching, non-empty files. Sizes are compared first, then the first and last 64 KB, and only files that still look alike are read in full, several at a time. Two names of one file (hard links) are not counted as copies.
- `duplicate_extra_bytes` is the logical byte count if all but one path in each group were removed. Actual space reclaimed may differ for hard links and compressed or deduplicated storage.
- `skipped` lists items the program could not read or intentionally did not follow.

Scanning never changes anything, and the app never deletes or uploads files. It moves files only when you press the move button and confirm. Keep a report local if the filenames in it are private.

Run the read-only scan and export tests with `python -m unittest`.

### Review and recovery

For the Similar photos preview install Pillow with `python -m pip install Pillow`.
The preview suggests up to 50 pairs based on a small color grid. It cannot mark files for moving.
Use a new, empty review directory. Files go inside its files/ subdirectory. Keep the JSONL journal.
Undo asks for the original folder, verifies each fingerprint and skips conflicts. Missing or changed
files remain pending for review. Old JSON logs lack fingerprints, so restore those copies manually.
