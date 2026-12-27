"""Score the tool on questions with known answers.

py -3 eval/run_eval.py --repo PATH --questions questions.json --out results.json [--commit REF]

questions.json: [{"id": 1, "question": "...", "expected_verdict": "yes|no|partly",
                  "must_mention": ["facts a right answer contains"]}, ...]
must_mention is not part of the score: it is copied to the results, to read next to the answer.
Questions run one at a time. Results are written after each one, and a rerun skips
the ids already answered in --out, so a stopped run picks up where it left off.
Questions that ended in an error are asked again, which calls Claude again for each.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pm_code_answers import utf8_output  # noqa: E402
from pm_code_answers.ask import ask  # noqa: E402


def summarize(results: list[dict]) -> dict:
    n = len(results)
    exact = sum(r["verdict"] == r["expected_verdict"] for r in results)
    close = sum(r["verdict"] == r["expected_verdict"]
                or {r["verdict"], r["expected_verdict"]} == {"yes", "partly"} for r in results)
    lines = sum(len(r["lines"]) for r in results)
    dropped = sum(len(r["dropped"]) for r in results)
    errors = sum(1 for r in results if r["verdict"] == "error")
    return {"questions": n, "verdict_exact": exact, "verdict_yes_or_partly_close": close,
            "lines_kept": lines, "lines_dropped": dropped, "errors": errors}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True)
    p.add_argument("--questions", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--commit", default="HEAD")
    a = p.parse_args()
    utf8_output()
    try:
        questions = json.loads(Path(a.questions).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        sys.exit(f"error: {a.questions} is not a readable questions file: {e}")
    out = Path(a.out)
    results = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    done = {r["id"] for r in results if r["verdict"] != "error"}
    failed = {r["id"]: i for i, r in enumerate(results) if r["verdict"] == "error"}
    for q in questions:
        if q["id"] in done:
            continue
        try:
            rec = ask(a.repo, q["question"], a.commit)
        except Exception as e:  # keep going; the error is part of the score
            rec = {"verdict": "error", "lines": [], "dropped": [], "searched": [], "error": str(e)}
        row = {**rec, "answer_id": rec.get("id"), "id": q["id"],
               "question": q["question"], "expected_verdict": q["expected_verdict"],
               "must_mention": q.get("must_mention", [])}
        if q["id"] in failed:
            results[failed.pop(q["id"])] = row
        else:
            results.append(row)
        out.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"{q['id']:>3}  expected {q['expected_verdict']:<7} got {rec['verdict']:<11} {q['question'][:70]}",
              flush=True)
    print(json.dumps(summarize(results), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
