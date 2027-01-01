#!/usr/bin/env python3
"""Check that a day's work is really on the remote branch, and how long the run of days is.

Two separate questions, reported separately:
  remote    Is there a commit by this author, dated that day, on origin/<branch>?
  calendar  What does GitHub's contribution calendar say? (needs an authenticated gh;
            otherwise "unverified", which is never treated as a pass)

Exit codes: 0 commit is on the remote, 1 it is not, 2 the remote could not be checked.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

QUERY = """query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{
date contributionCount}}}}}}"""


def git(*args: str, repo: str = ".") -> str:
    done = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def fetch(repo: str, branch: str, attempts: int = 4, sleep=time.sleep) -> None:
    """Fetch with exponential backoff (2, 4, 8 s). A shallow clone would cut the streak short."""
    args = ["fetch", "--quiet", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}"]
    if git("rev-parse", "--is-shallow-repository", repo=repo) == "true":
        args.insert(1, "--unshallow")
    for attempt in range(1, attempts + 1):
        try:
            git(*args, repo=repo)
            return
        except subprocess.CalledProcessError:
            if attempt == attempts:
                raise
            sleep(2 ** attempt)


def commits_by_day(repo: str, branch: str, author_email: str) -> dict[dt.date, list[str]]:
    """Newest first. The day is read from the commit's own time zone, as GitHub's calendar does."""
    days: dict[dt.date, list[str]] = {}
    log = git("log", f"origin/{branch}", "--no-merges", "--format=%H %ae %aI", repo=repo)
    for line in log.splitlines():
        sha, email, when = line.split(" ")
        if email.lower() == author_email.lower():
            days.setdefault(dt.datetime.fromisoformat(when).date(), []).append(sha)
    return days


def streak(days, end: dt.date) -> int:
    count = 0
    while end - dt.timedelta(days=count) in days:
        count += 1
    return count


def calendar_count(login: str, day: dt.date) -> int | None:
    command = ["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={login}",
               "-f", f"from={day}T00:00:00Z", "-f", f"to={day}T23:59:59Z"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=30)
        calendar = json.loads(done.stdout)["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None
    for week in calendar["weeks"]:
        for entry in week["contributionDays"]:
            if entry["date"] == day.isoformat():
                return entry["contributionCount"]
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--author-email", required=True)
    parser.add_argument("--login", help="GitHub user name, to also read the contribution calendar")
    parser.add_argument("--date", type=dt.date.fromisoformat, help="YYYY-MM-DD (default: today in --tz)")
    parser.add_argument("--tz", type=ZoneInfo, default=ZoneInfo("Asia/Kathmandu"))
    parser.add_argument("--repo", default=".")
    parser.add_argument("--branch", default="main")
    args = parser.parse_args(argv)
    day = args.date or dt.datetime.now(args.tz).date()

    try:
        fetch(args.repo, args.branch)
        days = commits_by_day(args.repo, args.branch, args.author_email)
    except subprocess.CalledProcessError as err:
        print(f"verify_day: {err.stderr.strip()}", file=sys.stderr)
        return 2

    count = calendar_count(args.login, day) if args.login else None
    print(json.dumps({
        "date": day.isoformat(),
        "remote": {"verified": day in days, "commits": days.get(day, [])},
        "streak": streak(days, day),
        "calendar": {"status": "unverified" if count is None else "checked", "contributions": count},
    }, indent=2))
    return 0 if day in days else 1


if __name__ == "__main__":
    sys.exit(main())
