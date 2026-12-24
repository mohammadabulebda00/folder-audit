# Folder Audit

[![Tests](https://github.com/mohammadabulebda00/folder-audit/actions/workflows/tests.yml/badge.svg)](https://github.com/mohammadabulebda00/folder-audit/actions/workflows/tests.yml)

Folder Audit scans a directory and lists exact duplicate files before you decide how to organize it. The scan reads local files and reports their relative paths. It skips symlinks, Windows junctions, and files marked as online-only.

![Folder Audit scans a demo Downloads folder: 12 files, 4 duplicate groups, 13.05 MiB in extra copies, then the file types tab](docs/folder-audit.gif)

## Download

[Download Folder Audit v0.1.0](https://github.com/mohammadabulebda00/folder-audit/releases/tag/v0.1.0). Extract the ZIP, then follow the desktop or command-line instructions below.

![Folder Audit HTML report showing two duplicate groups and totals by file type](docs/example-report.webp)

Example report generated from a synthetic folder.

## Run

Requires Python 3.10 or later. The desktop interface uses Tkinter, included with the standard Windows Python installer.

### Desktop interface

Run `python folder_audit_gui.pyw`, or open the file directly on Windows if Python is associated with it. Select **Choose folder** to scan. Review exact duplicate groups, file types, and skipped items on separate tabs. **Save report** writes an HTML or JSON copy outside the scanned folder.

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
- `duplicate_groups` lists matching, non-empty files. The tool checks file sizes first and reads only files with another candidate of the same size.
- `duplicate_extra_bytes` is the logical byte count if all but one path in each group were removed. Actual space reclaimed may differ for hard links and compressed or deduplicated storage.
- `skipped` lists items the program could not read or intentionally did not follow.

It does not rename, move, delete, or upload the files it scans. Keep a report local if the filenames in it are private.

Run the read-only scan and export tests with `python -m unittest`.
