"""Command line: py -3 -m pm_code_answers --repo PATH "question"."""

import argparse
import json
import sys

from .ask import ask


def main() -> int:
    p = argparse.ArgumentParser(prog="pm_code_answers")
    p.add_argument("question")
    p.add_argument("--repo", required=True)
    p.add_argument("--commit", default="HEAD")
    p.add_argument("--json", action="store_true", help="print the saved record")
    a = p.parse_args()
    rec = ask(a.repo, a.question, a.commit)
    if a.json:
        print(json.dumps(rec, indent=2))
        return 0
    print(f"{rec['verdict']}  (commit {rec['sha'][:7]}, {rec['seconds']}s)")
    for line in rec["lines"]:
        cites = ", ".join(f"{c['path']}:{c['start_line']}" for c in line["citations"])
        print(f"- {line['text']}  [{cites}]")
    if not rec["lines"]:
        print("Not in the code.")
    if rec["dropped"]:
        print(f"({len(rec['dropped'])} line(s) dropped: citation did not hold up)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
