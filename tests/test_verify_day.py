import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "automation" / "verify_day"))
import verify_day

ME = "me@example.com"


class VerifyDayTest(unittest.TestCase):
    """Runs against real throwaway git repositories, not mocks of git."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.remote, self.work = Path(tmp.name) / "remote.git", Path(tmp.name) / "work"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.remote], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", self.work], check=True)
        self.git("remote", "add", "origin", str(self.remote))

    def git(self, *args, **env):
        subprocess.run(["git", "-C", self.work, *args], check=True, capture_output=True, env={**os.environ, **env})

    def commit(self, when, email=ME, push=True):
        self.git("commit", "-q", "--no-gpg-sign", "--allow-empty", "-m", "x",
                 GIT_AUTHOR_NAME="n", GIT_AUTHOR_EMAIL=email, GIT_AUTHOR_DATE=when,
                 GIT_COMMITTER_NAME="n", GIT_COMMITTER_EMAIL=email, GIT_COMMITTER_DATE=when)
        if push:
            self.git("push", "-q", "origin", "main")

    def verify(self, day):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = verify_day.main(["--author-email", ME, "--date", day, "--repo", str(self.work)])
        return code, json.loads(out.getvalue() or "null")

    def test_pushed_commit_passes_and_calendar_stays_unverified(self):
        self.commit("2027-01-01T07:00:00+05:45")
        code, result = self.verify("2027-01-01")
        self.assertEqual(code, 0)
        self.assertEqual(result["calendar"]["status"], "unverified")

    def test_local_only_commit_fails(self):
        self.commit("2027-01-01T07:00:00+05:45")
        self.commit("2027-01-02T07:00:00+05:45", push=False)
        self.assertEqual(self.verify("2027-01-02")[0], 1)

    def test_other_authors_do_not_count(self):
        self.commit("2027-01-01T07:00:00+05:45", email="bot@example.com")
        self.assertEqual(self.verify("2027-01-01")[0], 1)

    def test_day_comes_from_the_commit_time_zone(self):
        self.commit("2027-01-02T01:00:00+05:45")  # still 1 January in UTC
        self.assertEqual(self.verify("2027-01-02")[0], 0)
        self.assertEqual(self.verify("2027-01-01")[0], 1)

    def test_streak_stops_at_a_gap(self):
        for day in (1, 3, 4, 5):
            self.commit(f"2027-01-0{day}T07:00:00+05:45")
        self.assertEqual(self.verify("2027-01-05")[1]["streak"], 3)
        self.assertEqual(self.verify("2027-01-02")[1]["streak"], 0)

    def test_unreachable_remote_is_not_reported_as_a_missed_day(self):
        self.git("remote", "set-url", "origin", str(self.remote) + "-gone")
        with mock.patch.object(verify_day.fetch, "__defaults__", (2, lambda _: None)):
            self.assertEqual(self.verify("2027-01-01")[0], 2)

    def test_fetch_backs_off_exponentially(self):
        self.git("remote", "set-url", "origin", str(self.remote) + "-gone")
        waits = []
        with self.assertRaises(subprocess.CalledProcessError):
            verify_day.fetch(str(self.work), "main", sleep=waits.append)
        self.assertEqual(waits, [2, 4, 8])


if __name__ == "__main__":
    unittest.main()
