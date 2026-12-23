# Folder Audit

Folder Audit scans a directory and lists exact duplicate files before you decide how to organize it. The scan reads local files and reports their relative paths. It skips symlinks, Windows junctions, and files marked as online-only.

## Run

Requires Python 3.10 or later. It uses the standard library.

```sh
python folder_audit.py "path/to/folder"
python folder_audit.py "path/to/folder" --report "folder-report.json"
python folder_audit.py "path/to/folder" --json
```

Run from outside the scanned folder if you use the relative report path above. Reports go outside the scanned folder and an existing report is never overwritten.

## Read the report

- `by_extension` gives file counts and bytes for each extension.
- `duplicate_groups` lists matching, non-empty files. The tool checks file sizes first and reads only files with another candidate of the same size.
- `duplicate_extra_bytes` is the logical byte count if all but one path in each group were removed. Actual space reclaimed may differ for hard links and compressed or deduplicated storage.
- `skipped` lists items the program could not read or intentionally did not follow.

It does not rename, move, delete, or upload the files it scans. Keep a report local if the filenames in it are private.
