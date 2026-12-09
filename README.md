# pm-code-answers

Ask "does the product do X?" in plain words and get a plain answer from the code itself. Every line of the answer points to the file and line it came from, at a fixed commit, and a script drops any line whose source does not hold up. Built for product managers, sales and support people who don't read code.

What it does for you:

- **Answers from the code, not from memory.** Claude reads the repo at one commit and answers in product words: pages, settings, roles, integrations
- **Shows where each line comes from.** Click a file and line to see the code behind it
- **Eliminates made-up lines.** A line stays only if its quote is found at the lines it cites; with nothing left, the answer is "Not in the code"
- **Knows when an answer is old.** Each answer keeps its commit, and the page marks answers from code that has changed since
- **Read only.** It never edits, branches or pushes

## Try it

Needs Python 3.10 or later, git and Claude Code (`py -3` in place of `python3` on Windows).

```bash
python3 serve.py --repo /path/to/any/git/repo
# open http://127.0.0.1:8780
```

From the command line:

```bash
python3 -m pm_code_answers --repo /path/to/repo "Can a viewer turn a flag on in production?"
```

`--commit` answers from a branch, tag or commit instead of the current one.

## How it works

1. The repo's files at the chosen commit are copied once into a read-only folder
2. Claude Code runs on that folder with only its read and search tools, and returns each answer line with its citations
3. The check opens every cited file, confirms the lines exist and finds the quote within 2 lines of them; lines that fail are dropped
4. The answer is saved with its commit, so later visits show it and flag it once the code moves on

Copies and answers live in `D:\pm-code-answers` on Windows when a D: drive exists, else `~/.pm-code-answers`. Set `PM_CODE_ANSWERS_HOME` to choose.

## Tests

```bash
python3 -m unittest tests.test_check tests.test_store
```

## License

MIT
