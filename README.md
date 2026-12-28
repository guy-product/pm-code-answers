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

Asked of [pmind](https://github.com/guy-product/pmind), a PM second brain for Claude Code:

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
git clone https://github.com/guy-product/pm-code-answers && cd pm-code-answers
python3 serve.py --repo /path/to/any/git/repo
# open http://127.0.0.1:8780
```

From the command line:

```bash
python3 -m pm_code_answers --repo /path/to/repo "Can a viewer turn a flag on in production?"
```

`--commit` answers from a branch, tag or commit instead of the current one.

## Check a list of customer requests

`request_check.py` lines up your customer requests with your code. For each request it shows what the product does today, what is missing to build the rest, and what is already in the code to build on. What to build stays your call. It used to be a separate tool, request-check.

| List | What the code shows | What you get |
|---|---|---|
| Not there | The product does not do it | The missing pieces, and what is there to build on |
| Partly there | Part of it, or only on a paid plan or behind a setting that is off | The same |
| Already there | The product does it | Where it is, and a limit customers may hit |
| Not sure | No answer held up. It is never counted as a no | What was asked of the code |

Each missing piece shows its proof: the line where the product stops today, or words the tool searched for and found nowhere. A piece with neither is marked "not confirmed in the code".

Try it on three made-up requests and [Unleash](https://github.com/Unleash/unleash), an open-source feature flag product:

```bash
git clone -c core.longpaths=true https://github.com/Unleash/unleash ../unleash
python3 request_check.py plan examples/requests.json
python3 request_check.py run requests.plan.json --repo ../unleash
```

1. `plan` writes one question per request to `requests.plan.json`. Edit any that miss the point before you run them.
2. `run` answers each question from the code and writes `requests.report.md`, with the missing pieces, code links, the accounts and a customer quote for each request. After a stop or an edit, a second run asks only what is new.

`--top` sets how many requests to take (20 by default), `--commit` picks a branch, tag or commit, and `--jobs` sets how many questions run at once (3 by default).

Your requests come from one of two places:

- A [pm-voice](https://github.com/guy-product/pm-voice) workspace: give its folder in place of the file, `plan customer-voice`. It reads the ranked themes that hold a request or a blocker, in pm-voice's order.
- A JSON list like [`examples/requests.json`](examples/requests.json). A `theme` is required, with a `summary` or a quote. The report also shows `accounts` and each quote's `source`.

What to trust:

- Claude compares the whole request with what the code showed and picks the list, so a yes to a narrow question can still land in Partly there. The "Watch out" lines come from that comparison and are not checked in the code.
- The proof shows that a piece is not there today. It does not show that the list of pieces is complete, so go over it with an engineer before you plan the work.
- A feature can be in the code and still be off for a customer, because the tool reads code, not your live setup.
- Your requests and quotes go to Claude. The plan, results and report stay in the folder you run it from.

How well it sorts, on 52 feature requests. Claude set the right answers before each run, and no person checked them:

| Product | Requests | Sorted right |
|---|---|---|
| Unleash | 20 | 19, and 18 on a repeat |
| Healthchecks | 10 | 7, then 8 after a fix made because of this result |
| Uptime Kuma, never used for tuning | 12 | 10 |
| Miniflux, never used for tuning | 10 | 7, and 7 on a repeat |

No request the product already meets landed in Not there, and none it lacks landed in Already there. Most misses were half-met requests that landed in one of those two lists, so read the finding before you decide. The Unleash and first Healthchecks scores are from before that fix, which added the whole-request comparison. The lists of missing pieces are not scored.

## How it works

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

## License

MIT
