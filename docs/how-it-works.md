# How it works

1. The repo's files at the chosen commit are copied once into a separate folder, so later changes to the repo don't touch the answer. Code in a git submodule is not in the commit: the answer names each one as "Not searched"
2. Claude Code runs on that folder with only its read and search tools, and returns each answer line with its citations
3. The check opens every cited file, confirms the lines exist (80 at most per citation) and finds the quote within 2 lines of them; lines that fail are dropped
4. For a "no" about a missing feature, the check runs each listed search over every text file and counts the matches; a "no" with no cited line and no search that came back empty becomes "Not in the code"
5. The answer is saved with its commit, so later visits show it and flag it once the code moves on

Copies and answers live in `~/.pm-code-answers`. Set `PM_CODE_ANSWERS_HOME` to keep them somewhere else, such as a bigger drive. Each commit you ask about gets its own copy; delete `snapshots/` inside it to free space, and answers stay.

## Score it on your own code

Write questions you already know the answers to, then run them all:

```bash
python3 eval/run_eval.py --repo /path/to/repo --questions questions.json --out results.json
```

Each question is `{"id": 1, "question": "...", "expected_verdict": "yes", "must_mention": ["..."]}`, with `yes`, `no` or `partly`. The score compares verdicts only: `must_mention` is copied to the results for you to check by hand. Results are saved after every question, and a rerun skips the ones already answered. Questions that ended in an error are asked again, which calls Claude again for each.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```
