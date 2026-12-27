"""Command line: py -3 -m pm_code_answers --repo PATH "question"."""

import argparse
import json
import sys

from . import utf8_output
from .ask import ask
from .snapshot import not_searched


def main() -> int:
    p = argparse.ArgumentParser(prog="pm_code_answers")
    p.add_argument("question")
    p.add_argument("--repo", required=True)
    p.add_argument("--commit", default="HEAD")
    p.add_argument("--json", action="store_true", help="print the saved record")
    a = p.parse_args()
    utf8_output()
    try:
        rec = ask(a.repo, a.question, a.commit)
    except (RuntimeError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(rec, indent=2))
        return 0
    print(f"{rec['verdict']}  (commit {rec['sha'][:7]}, {rec['seconds']}s)")
    for line in rec["lines"]:
        cites = ", ".join(f"{c['path']}:{c['start_line']}" for c in line["citations"])
        print(f"- {line['text']}  [{cites}]")
    if not rec["lines"] and rec["verdict"] != "no":
        print("Not in the code.")
    if rec["searched"]:
        print(f"Searched {rec['files_searched']} files:")
        for t in rec["searched"]:
            where = ", ".join(f"{h['path']}:{h['line']}" for h in t["hits"][:3])
            print(f"  {t['term']!r}: {t['matches']} matches" + (f" ({where})" if where else ""))
    if rec.get("not_copied"):
        print(not_searched(rec["not_copied"]))
    if rec["dropped"]:
        print(f"({len(rec['dropped'])} line(s) dropped: citation did not hold up)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
