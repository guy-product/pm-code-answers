# pm-code-answers

Ask "does the product do X?" in plain words and get a plain answer from the code itself. Every line of the answer points to the file and line it came from, at a fixed commit, and a script drops any line whose source does not hold up. Built for product managers, sales and support people who don't read code.

What it does for you:

- **Answers from the code, not from memory.** Claude reads the repo at one commit and answers in product words: pages, settings, roles, integrations
- **Shows where each line comes from.** Click a file and line to see the code behind it
- **Eliminates made-up lines.** A line stays only if its quote is found at the lines it cites; with nothing left, the answer is "Not in the code"
- **Shows how it knows a "no".** A "no" cites the rule that blocks it, or, for a missing feature that can't be cited, lists the searches that found nothing; the tool runs each search again itself and shows what it found
- **Knows when an answer is old.** Each answer keeps its commit, and the page marks answers from code that has changed since
- **Read only.** It never edits, branches or pushes

## See it

Asked of [pmind](https://github.com/guyproductmanagement-lab/pmind), a PM second brain for Claude Code:

```text
$ python3 -m pm_code_answers --repo pmind "Can the product send SMS text messages to customers?"
no  (commit f7c7efb, 18s)
- The only outgoing messages the product helps with are team-chat posts (Slack, Teams,
  Google Chat, Discord, Mattermost). These are drafts for the owner's own team, and nothing
  is sent until the owner says yes.  [brain/core/skills/slack-post/SKILL.md:4]
Searched 658 files:
  'sms': 0 matches
  'twilio': 0 matches
  'text message': 0 matches
  'whatsapp': 1 matches (brain/docs/CHANGELOG.md:49)
  ...
```

The page at `http://127.0.0.1:8780` shows the same answer. Click a file and line to see the code, or open the searches to see each match.

## Try it

Needs Python 3.10 or later, git and Claude Code (`py -3` in place of `python3` on Windows). Run every command from the `pm-code-answers` folder.

```bash
git clone https://github.com/guyproductmanagement-lab/pm-code-answers && cd pm-code-answers
python3 serve.py --repo /path/to/any/git/repo
# open http://127.0.0.1:8780
```

From the command line:

```bash
python3 -m pm_code_answers --repo /path/to/repo "Can a viewer turn a flag on in production?"
```

`--commit` answers from a branch, tag or commit instead of the current one.

## How it works

1. The repo's files at the chosen commit are copied once into a separate folder, so later changes to the repo don't touch the answer
2. Claude Code runs on that folder with only its read and search tools, and returns each answer line with its citations
3. The check opens every cited file, confirms the lines exist (80 at most per citation) and finds the quote within 2 lines of them; lines that fail are dropped
4. For a "no" about a missing feature, the check runs each listed search over every text file and counts the matches; a "no" with no cited line and no searches becomes "Not in the code"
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

## License

MIT
