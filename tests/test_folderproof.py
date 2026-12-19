import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from folderproof import scan, compare, load_manifest, main


class FolderProofTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "root"
        self.root.mkdir()

    def test_binary_and_nested(self):
        (self.root / "sub").mkdir()
        (self.root / "sub" / "a").write_bytes(b"abc")
        self.assertEqual(scan(self.root)["files"]["sub/a"], {
            "bytes": 3, "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"})

    def test_added_removed_changed(self):
        (self.root / "a").write_text("old")
        (self.root / "b").write_text("bye")
        before = scan(self.root)
        (self.root / "a").write_text("new")
        (self.root / "b").unlink()
        (self.root / "c").write_text("hello")
        result = compare(before, scan(self.root))
        self.assertEqual((result["added"], result["removed"], result["changed"]), (["c"], ["b"], ["a"]))

    def test_mtime_alone_is_not_a_change(self):
        file = self.root / "a"
        file.write_text("same")
        before = scan(self.root)
        file.touch()
        self.assertEqual(compare(before, scan(self.root))["changed"], [])

    def test_symlink_is_skipped(self):
        path = self.root / "link"
        try:
            path.symlink_to(self.base, target_is_directory=True)
        except OSError:
            self.skipTest("symlinks are unavailable")
        result = scan(self.root)
        self.assertEqual(result["files"], {})
        self.assertEqual(result["skipped"], ["link"])

    def test_invalid_manifest(self):
        path = self.base / "m.json"
        path.write_text(json.dumps({"format": 1, "files": {"../outside": {"bytes": 0, "sha256": "a" * 64}}, "skipped": []}))
        with self.assertRaises(ValueError):
            load_manifest(path)

    def test_cli_statuses(self):
        file = self.root / "note"
        file.write_text("old")
        manifest = self.base / "manifest.json"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["snapshot", str(self.root), str(manifest)]), 0)
            self.assertEqual(main(["snapshot", str(self.root), str(manifest)]), 2)
            self.assertEqual(main(["snapshot", str(self.root), str(self.root / "m.json")]), 2)
            self.assertEqual(main(["check", str(self.root), str(manifest)]), 0)
            file.write_text("new")
            self.assertEqual(main(["check", str(self.root), str(manifest), "--json"]), 1)

    def test_empty_folder(self):
        self.assertEqual(scan(self.root)["files"], {})


if __name__ == "__main__":
    unittest.main()
