# Check a list of customer requests

`request_check.py` lines up your customer requests with your code. For each request it shows what the product does today, what is missing to build the rest, and what is already in the code to build on. What to build stays your call. It used to be a separate tool, request-check.

| List | What the code shows | What you get |
|---|---|---|
| Not there | The product does not do it | The missing pieces, and what is there to build on |
| Partly there | Part of it, or only on a paid plan or behind a setting that is off | The same |
| Already there | The product does it | Where it is, and a limit customers may hit |
| Not sure | No answer held up. It is never counted as a no | What was asked of the code |

Each missing piece shows its proof: the line where the product stops today, or words the tool searched for and found nowhere. A piece with neither is marked "not confirmed in the code".

Try it on three made-up requests:

```bash
claude "run the request check example from https://github.com/guy-product/pm-code-answers using its docs/install.md"
```

On your own, from the `pm-code-answers` folder:

1. `python3 request_check.py plan requests.json` writes one question per request to `requests.plan.json`. Edit any that miss the point before you run them.
2. `python3 request_check.py run requests.plan.json --repo /path/to/repo` answers each question from the code and writes `requests.report.md`, with the missing pieces, code links, the accounts and a customer quote for each request. After a stop or an edit, a second run asks only what is new.

`--top` sets how many requests to take (20 by default), `--commit` picks a branch, tag or commit, and `--jobs` sets how many questions run at once (3 by default).

Your requests come from one of two places:

- A [pm-voice](https://github.com/guy-product/pm-voice) workspace: give its folder in place of the file, `plan customer-voice`. It reads the ranked themes that hold a request or a blocker, in pm-voice's order.
- A JSON list like [`examples/requests.json`](../examples/requests.json). A `theme` is required, with a `summary` or a quote. The report also shows `accounts` and each quote's `source`.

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
