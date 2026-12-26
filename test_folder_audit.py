import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from audit_report import save_report
from folder_audit import audit
from organize import choose_keeper, move_copies, undo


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

    def test_visual_suggestions_are_not_duplicates(self):
        from PIL import Image
        from threading import Event
        from folder_audit import similar_images
        for size in (50, 100):
            Image.new("RGB", (size, size), "red").save(self.root / f"{size}.png")
        paths = []
        self.assertEqual(len(audit(self.root, images=paths)["duplicate_groups"]), 1)
        self.assertEqual(len(list(similar_images(paths, Event()))), 1)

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


class OrganizeTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.parent = Path(temporary.name).resolve()
        self.root = self.parent / "source"
        (self.root / "deep").mkdir(parents=True)
        for name in ("a.txt", "deep/a copy.txt", "deep/another.txt"):
            (self.root / name).write_bytes(b"same content")

    def test_moves_extras_and_puts_them_back(self):
        [group] = audit(self.root)["duplicate_groups"]
        keeper = choose_keeper(self.root, group["paths"])
        self.assertEqual(keeper, "a.txt")
        others = [p for p in group["paths"] if p != keeper]
        review = self.parent / "review"
        self.assertEqual(move_copies(self.root, [(keeper, others)], review), (2, []))
        self.assertTrue((self.root / "a.txt").exists())
        self.assertFalse((self.root / "deep/another.txt").exists())
        self.assertEqual(undo(review, self.root), (2, []))
        self.assertTrue((self.root / "deep/another.txt").exists())

    def test_a_changed_copy_stays_and_the_keeper_is_never_moved(self):
        (self.root / "deep/another.txt").write_bytes(b"edited since")
        moved, problems = move_copies(self.root, [("a.txt", ["a.txt", "deep/another.txt"])], self.parent / "review")
        self.assertEqual((moved, len(problems)), (0, 2))
        with self.assertRaises(ValueError):
            move_copies(self.root, [], self.root / "review")

    def test_untrusted_review(self):
        from organize import LOG_NAME
        review = self.parent / "review"
        name = "deep/another.txt"
        move_copies(self.root, [("a.txt", [name])], review)
        with self.assertRaises(ValueError):
            undo(review, self.root / "deep")
        target = review / "files" / name
        target.write_bytes(b"changed")
        self.assertTrue(undo(review, self.root)[1])
        target.unlink()
        self.assertTrue(undo(review, self.root)[1])
        with (review / LOG_NAME).open("a") as stream:
            stream.write(json.dumps(dict(name="../outside", state="moved", digest="")) + "\n")
        with self.assertRaises(ValueError):
            undo(review, self.root)

    def test_large_files_that_differ_only_in_the_middle(self):
        big = bytearray(400_000)
        (self.root / "big1.bin").write_bytes(big)
        big[200_000] = 1
        (self.root / "big2.bin").write_bytes(big)
        groups = audit(self.root)["duplicate_groups"]
        self.assertEqual([len(g["paths"]) for g in groups], [3])


if __name__ == "__main__":
    unittest.main()
