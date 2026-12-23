"""Render Folder Audit findings without including the absolute source path."""

import json
from html import escape


def json_report(findings):
    return json.dumps(findings, ensure_ascii=False, indent=2) + "\n"


def format_size(size):
    if size >= 1024 ** 3:
        return f"{size / 1024 ** 3:,.2f} GiB"
    if size >= 1024 ** 2:
        return f"{size / 1024 ** 2:,.2f} MiB"
    if size >= 1024:
        return f"{size / 1024:,.2f} KiB"
    return f"{size:,} B"


def report_path(root, path):
    destination = path.resolve()
    if destination.is_relative_to(root):
        raise ValueError("choose a report path outside the scanned folder")
    if destination.exists():
        raise ValueError("the report already exists; choose a new filename")
    return destination


def html_report(findings):
    groups = []
    for group in findings["duplicate_groups"]:
        paths = "".join(f'<li><bdi>{escape(path)}</bdi></li>' for path in group["paths"])
        groups.append(f'<div class="group"><ul>{paths}</ul><span>{format_size(group["bytes_per_file"])} each · '
                      f'{format_size(group["extra_bytes"])} extra</span></div>')
    types = "".join(f'<tr><th scope="row"><bdi>{escape(ext)}</bdi></th><td>{row["files"]:,}</td>'
                    f'<td>{format_size(row["bytes"])}</td></tr>' for ext, row in findings["by_extension"].items())
    skips = "".join(f'<li><bdi>{escape(item["path"])}</bdi> — {escape(item["reason"])}</li>'
                    for item in findings["skipped"])
    duplicates = "".join(groups) or "<p>No exact duplicates found.</p>"
    skipped = f"<ul>{skips}</ul>" if skips else "<p>No items skipped.</p>"
    metrics = (
        (f'{findings["files"]:,}', "Files scanned"),
        (format_size(findings["bytes"]), "Total size"),
        (f'{len(groups):,}', "Duplicate groups"),
        (format_size(findings["duplicate_extra_bytes"]), "Extra bytes in copies"),
    )
    summary = "".join(f"<div><dt>{label}</dt><dd>{value}</dd></div>" for value, label in metrics)
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Folder Audit report</title>
<style>
:root{{color-scheme:light;font:16px/1.6 system-ui,sans-serif;color:#1e2d2a;background:#f2f5f0}}
*{{box-sizing:border-box}}body{{margin:0}}main{{max-width:960px;margin:auto;padding:28px 20px 56px}}
header{{background:#18332e;color:white;padding:30px;border-radius:12px 12px 0 0}}
h1,h2,p{{margin:0}}h1{{font-size:clamp(25px,6vw,38px);line-height:1.2}}
header p{{color:#d6e6de;margin-top:8px}}section{{padding:22px 26px;background:#fff;border:1px solid #d7dfd7;border-top:0}}
dl{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:16px;margin:0}}
dt,.group span{{color:#465d53;font-size:14px}}dd{{margin:0;font-weight:700;font-size:22px}}
h2{{font-size:20px}}ul{{padding-inline-start:22px;margin:8px 0}}li{{overflow-wrap:anywhere}}
.group{{padding-block:10px;border-bottom:1px solid #d7dfd7}}.group:last-of-type{{border-bottom:0}}
table{{width:100%;border-collapse:collapse;margin-top:10px}}th,td{{text-align:start;padding:7px;border-bottom:1px solid #d7dfd7}}
td{{font-variant-numeric:tabular-nums}}footer{{padding-top:15px;color:#465d53;font-size:14px}}
</style>
<main>
<header><h1>Folder Audit report</h1><p>Read-only inventory and exact duplicate check</p></header>
<section aria-label="Summary"><dl>{summary}</dl></section>
<section><h2>Exact duplicates</h2>{duplicates}</section>
<section><h2>File types</h2><table><thead><tr><th>Extension</th><th>Files</th><th>Size</th></tr></thead><tbody>{types}</tbody></table></section>
<section><h2>Skipped items</h2>{skipped}</section>
<footer>File paths are relative to the scanned folder. Extra bytes are a logical estimate. Empty files: {findings["empty_files"]:,}.</footer>
</main></html>
"""


def save_report(root, path, findings):
    destination = report_path(root, path)
    render = html_report if destination.suffix.lower() == ".html" else json_report
    with destination.open("x", encoding="utf-8") as stream:
        stream.write(render(findings))
    return destination
