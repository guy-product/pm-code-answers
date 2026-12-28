# Install pm-code-answers

Written for Claude to follow. By hand, run the commands in steps 2 and 3.

1. **Check what is missing.** It needs git, Python 3.10 or later, and Claude Code. Ask the user once to install what is not there, and name it:
   - Windows: `winget install -e --id Python.Python.3.13 --accept-package-agreements --accept-source-agreements`, `winget install -e --id Git.Git`
   - Mac: `brew install python git`
   - Linux: the system's package manager

   A new install is often not on this session's PATH: use its full path. On Windows, use `py -3` for `python3`; a `python3` that prints "Python was not found" is a store stub.
2. **Clone it** into the current folder, unless it is already there:

   ```bash
   git clone https://github.com/guy-product/pm-code-answers
   ```
3. **Open the page.** Ask which repo to answer from: a folder on this computer, or a git address to clone. Then start the page in the background, from the `pm-code-answers` folder:

   ```bash
   python3 serve.py --repo /path/to/repo
   ```

   Tell the user to open http://127.0.0.1:8780 and type a question.

From the command line, `python3 -m pm_code_answers --repo /path/to/repo "Can a viewer turn a flag on in production?"` answers one question. `--commit` answers from a branch, tag or commit instead of the current one.

## Request check example

Three made-up requests, checked against [Unleash](https://github.com/Unleash/unleash), an open-source feature flag product. Do steps 1 and 2, then from the `pm-code-answers` folder:

```bash
git clone -c core.longpaths=true https://github.com/Unleash/unleash ../unleash
python3 request_check.py plan examples/requests.json
python3 request_check.py run requests.plan.json --repo ../unleash
```

Show the user `requests.report.md`.
