"""job-hunt-copilot

  python -m copilot score examples/post_automation_latam.txt          # fit score + reasons
  python -m copilot score post.txt --letter                           # + cover letter (Claude)
  python -m copilot track "Acme" "Ops Manager" --fit 8 --link https://...
  python -m copilot list --status applied
  python -m copilot stats
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import tracker
from .facts import extract_heuristic, extract_with_claude
from .letter import write_letter
from .profile import load_profile
from .scoring import score


def _has_claude() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or os.path.isdir(os.path.expanduser("~/.config/anthropic")))


def _profile_path(arg: str | None) -> Path:
    for cand in [arg, os.environ.get("JHC_PROFILE"), "profile.toml", "profile.example.toml"]:
        if cand and Path(cand).exists():
            return Path(cand)
    sys.exit("error: no profile found. Copy profile.example.toml to profile.toml")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="copilot", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", help="profile TOML (default: profile.toml)")
    ap.add_argument("--tracker", type=Path, default=Path(os.environ.get("JHC_TRACKER", "applications.csv")))
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("score", help="score a job post (text file, or - for stdin)")
    s.add_argument("post")
    s.add_argument("--offline", action="store_true", help="heuristic extraction, no Claude")
    s.add_argument("--letter", action="store_true", help="also write a cover letter")
    s.add_argument("--json", action="store_true")

    t = sub.add_parser("track", help="add an application")
    t.add_argument("company"); t.add_argument("role")
    t.add_argument("--fit", type=float, default=0); t.add_argument("--status", default="applied")
    t.add_argument("--link", default=""); t.add_argument("--notes", default="")

    u = sub.add_parser("status", help="update status for a company")
    u.add_argument("company"); u.add_argument("status", choices=tracker.STATUSES)

    l = sub.add_parser("list", help="list applications")
    l.add_argument("--status"); l.add_argument("--company")
    sub.add_parser("stats", help="pipeline stats")

    args = ap.parse_args(argv)

    if args.cmd == "score":
        prof = load_profile(_profile_path(args.profile))
        post = sys.stdin.read() if args.post == "-" else Path(args.post).read_text(encoding="utf-8")
        use_claude = not args.offline and _has_claude()
        facts = extract_with_claude(post) if use_claude else extract_heuristic(post, prof.tools)
        v = score(facts, prof)
        if args.json:
            print(json.dumps({"facts": facts.model_dump(), "score": v.score, "label": v.label,
                              "reasons": v.reasons, "blockers": v.blockers}, indent=2))
        else:
            print(f"{facts.title} @ {facts.company}  [{'Claude' if use_claude else 'heuristic'} extraction]")
            print(f"Fit {v.score:g}/10 -> {v.label}")
            for b in v.blockers:
                print(f"  x {b}")
            for r in v.reasons:
                print(f"  {r}")
        if args.letter:
            if v.skip:
                print("\n(no letter: this role hits a hard filter)")
            elif not _has_claude():
                print("\n(no letter: sign in with `ant auth login` or set ANTHROPIC_API_KEY)")
            else:
                print("\n--- Cover letter ---\n" + write_letter(post, facts, prof))
        return 0

    try:
        if args.cmd == "track":
            row = tracker.add(args.tracker, args.company, args.role, args.fit, args.status, args.link, args.notes)
            print(f"tracked: {row['company']} / {row['role']} ({row['status']})")
        elif args.cmd == "status":
            print(f"updated {tracker.update_status(args.tracker, args.company, args.status)} row(s)")
        elif args.cmd == "list":
            for r in tracker.list_rows(args.tracker, args.status, args.company):
                print(f"{r['date']}  {r['status']:<10} {r['fit']:>4}  {r['company']} / {r['role']}")
        elif args.cmd == "stats":
            print(json.dumps(tracker.stats(args.tracker), indent=2))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0
