import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "devtools" / "dupefind"))
import dupefind


class DupefindTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return str(path)

    def groups(self, **options):
        return [g.files for g in dupefind.find_duplicates([self.root], **options).groups]

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = dupefind.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_same_content_in_different_folders(self):
        a = self.write("a.txt", b"same")
        b = self.write("deep/b.bin", b"same")
        self.write("c.txt", b"diff")
        self.assertEqual(self.groups(), [[a, b]])

    def test_same_size_and_head_but_different_tail(self):
        head = b"x" * dupefind.HEAD_BYTES
        self.write("a", head + b"1")
        self.write("b", head + b"2")
        self.assertEqual(self.groups(), [])

    def test_large_files_that_match_in_full(self):
        data = os.urandom(dupefind.CHUNK_BYTES + 7)
        a, b = self.write("a", data), self.write("b", data)
        self.assertEqual(self.groups(), [[a, b]])

    def test_exactly_head_sized_files(self):
        data = b"y" * dupefind.HEAD_BYTES
        a, b = self.write("a", data), self.write("b", data)
        self.assertEqual(self.groups(), [[a, b]])

    def test_hard_links_are_one_copy(self):
        a = self.write("a", b"data")
        os.link(a, self.root / "link")
        self.assertEqual(self.groups(), [])

    def test_symlinks_are_ignored(self):
        a = self.write("a", b"data")
        os.symlink(a, self.root / "link")
        self.assertEqual(self.groups(), [])

    def test_overlapping_roots_do_not_report_a_file_against_itself(self):
        self.write("sub/a", b"data")
        report = dupefind.find_duplicates([self.root, self.root / "sub"])
        self.assertEqual((report.groups, report.files_seen), ([], 1))

    def test_empty_files_are_ignored_unless_asked_for(self):
        a, b = self.write("a", b""), self.write("b", b"")
        self.assertEqual(self.groups(), [])
        self.assertEqual(self.groups(min_size=0), [[a, b]])

    def test_skipped_directories(self):
        self.write("a", b"data")
        self.write("node_modules/a", b"data")
        self.assertEqual(self.groups(skip=["node_modules"]), [])

    def test_biggest_saving_comes_first(self):
        for name in ("s1", "s2", "s3"):
            self.write(name, b"ab")
        self.write("l1", b"x" * 100)
        self.write("l2", b"x" * 100)
        report = dupefind.find_duplicates([self.root])
        self.assertEqual([g.reclaimable for g in report.groups], [100, 4])

    def test_unique_sizes_are_never_read(self):
        self.write("a", b"1")
        self.write("b", b"22")
        self.assertEqual(dupefind.find_duplicates([self.root]).bytes_read, 0)

    def test_cli_json_and_exit_codes(self):
        self.write("a", b"data")
        self.assertEqual(self.run_cli(str(self.root))[0], 0)
        self.write("b", b"data")
        code, out, _ = self.run_cli(str(self.root), "--json")
        self.assertEqual((code, json.loads(out)["reclaimable"]), (1, 4))

    def scan_while(self, change, after_reads):
        """Scan, running `change` once `after_reads` files have been hashed."""
        real, calls = dupefind._digest, 0

        def digest(*args):
            nonlocal calls
            if calls == after_reads:
                change()
            calls += 1
            return real(*args)

        with mock.patch.object(dupefind, "_digest", digest):
            return dupefind.find_duplicates([self.root])

    def test_file_edited_before_it_is_read(self):
        a, b, c = (self.write(name, b"data") for name in "abc")
        report = self.scan_while(lambda: Path(c).write_bytes(b"DATA"), after_reads=2)
        self.assertEqual([g.files for g in report.groups], [[a, b]])
        self.assertEqual(len(report.errors), 1)
        self.assertIn("changed during the scan", report.errors[0])

    def test_file_edited_after_it_was_read(self):
        a, b, c = (self.write(name, b"data") for name in "abc")
        report = self.scan_while(lambda: Path(a).write_bytes(b"DATA"), after_reads=2)
        self.assertEqual([g.files for g in report.groups], [[b, c]])
        self.assertIn("changed during the scan", report.errors[0])

    def test_edit_that_restores_the_modified_time_is_still_caught(self):
        a, _ = self.write("a", b"data"), self.write("b", b"data")
        before = os.stat(a)

        def edit():
            Path(a).write_bytes(b"DATA")
            os.utime(a, ns=(before.st_atime_ns, before.st_mtime_ns))

        report = self.scan_while(edit, after_reads=1)
        self.assertEqual(report.groups, [])
        self.assertEqual(len(report.errors), 1)

    def test_file_deleted_after_it_was_read(self):
        a, _ = self.write("a", b"data"), self.write("b", b"data")
        report = self.scan_while(lambda: os.unlink(a), after_reads=1)
        self.assertEqual(report.groups, [])
        self.assertEqual(len(report.errors), 1)

    def test_missing_path_is_an_error(self):
        code, _, err = self.run_cli(str(self.root / "nope"))
        self.assertEqual(code, 2)
        self.assertIn("nope", err)


if __name__ == "__main__":
    unittest.main()
