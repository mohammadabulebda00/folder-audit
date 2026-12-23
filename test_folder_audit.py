import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from audit_report import save_report
from folder_audit import audit


class FolderAuditTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.parent = Path(temporary.name).resolve()
        self.root = self.parent / "source"
        self.root.mkdir()
        (self.root / "nested").mkdir()
        self.files = {"A & B.txt": b"same", "nested/copy.txt": b"same", "different.txt": b"else", "empty.txt": b""}
        for name, content in self.files.items():
            (self.root / name).write_bytes(content)

    def test_groups_only_matching_contents_without_writing_to_source(self):
        findings = audit(self.root)
        self.assertEqual(findings["files"], 4)
        self.assertEqual(findings["empty_files"], 1)
        self.assertEqual(findings["duplicate_extra_bytes"], 4)
        self.assertEqual([group["paths"] for group in findings["duplicate_groups"]], [["A & B.txt", "nested/copy.txt"]])
        after = {path.relative_to(self.root).as_posix(): path.read_bytes()
                 for path in self.root.rglob("*") if path.is_file()}
        self.assertEqual(after, self.files)

    def test_exports_escaped_html_and_protects_existing_or_source_files(self):
        findings = audit(self.root)
        report = self.parent / "audit.html"
        save_report(self.root, report, findings)
        original = report.read_text(encoding="utf-8")
        self.assertIn("A &amp; B.txt", original)
        with self.assertRaises(ValueError):
            save_report(self.root, report, findings)
        self.assertEqual(report.read_text(encoding="utf-8"), original)
        with self.assertRaises(ValueError):
            save_report(self.root, self.root / "report.json", findings)
        self.assertFalse((self.root / "report.json").exists())
        data = save_report(self.root, self.parent / "audit.json", findings)
        self.assertEqual(json.loads(data.read_text(encoding="utf-8")), findings)


if __name__ == "__main__":
    unittest.main()
