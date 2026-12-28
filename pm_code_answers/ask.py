"""Ask one product question of a repo pinned to a commit; check and save the answer."""

import json
import os
import re
import shutil
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .check import check_answer
from .snapshot import default_home, ensure_snapshot, repo_key, resolve_sha, submodules

RULES = """You answer product questions from the codebase in the current folder, for product managers, sales and support people who do not read code.

How to work:
- Search the code before you answer. Read the files that settle the question.
- Read only files inside the current folder.

How to answer:
- verdict: yes, no or partly when the code settles the question; not_in_code when it does not.
- Paid plans: before you say yes, check whether the feature is locked behind a plan, license or flag in this code (an upgrade notice, a disabled button, a premium or enterprise check). If it is, the verdict is partly, and the first line says which plan unlocks it.
- Workarounds: when there is no built-in feature but a general one could be made to do it (for example a generic webhook), the verdict is no; one line may name the workaround.
- lines: 1 to 6 short lines in plain words. Say what the product does and what a user sees or can set, never how the code works.
- Use names a user sees in the product (pages, settings, roles, integrations). No function, class or variable names unless the user sees them too.
- Every line needs at least one citation: the file path relative to the current folder, the start and end line (80 lines at most), and a quote copied exactly from those lines (one line of code is enough).
- A line you cannot cite does not go in. If nothing can be cited and the feature is not simply missing (a no, see below), give verdict not_in_code and no lines.

When the answer is no, there are two kinds:
- The code blocks it (a rule, a permission, a limit): cite that code in the lines, like any answer. Leave searched empty.
- The feature is missing: a missing feature cannot be cited, so never cite unrelated code as proof. List in searched the searches that came back with nothing relevant, one word or phrase per entry (no slashes, no "or"), as plain text (case is ignored), with what you were looking for. Cover the words a user would use, the likely vendor or library names and the likely setting names. Lines then hold only things that exist and bear directly on the question (for example a setting that does part of it), each cited, and never restate the no. No lines is fine.
- For yes and partly, leave searched empty.
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["yes", "no", "partly", "not_in_code"]},
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "citations": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                                "start_line": {"type": "integer"},
                                "end_line": {"type": "integer"},
                                "quote": {"type": "string"},
                            },
                            "required": ["path", "start_line", "end_line", "quote"],
                        },
                    },
                },
                "required": ["text", "citations"],
            },
        },
        "searched": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "term": {"type": "string"},
                    "looking_for": {"type": "string"},
                },
                "required": ["term", "looking_for"],
            },
        },
    },
    "required": ["verdict", "lines", "searched"],
}


def claude_bin() -> str:
    env = os.environ.get("PM_CODE_ANSWERS_CLAUDE")
    if env:
        if not Path(env).is_file():
            raise RuntimeError(f"PM_CODE_ANSWERS_CLAUDE points to {env}, which does not exist")
        return env
    found = shutil.which("claude")
    if found:
        return found
    local = Path.home() / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude")
    if local.exists():
        return str(local)
    raise RuntimeError("Claude Code not found: install it or set PM_CODE_ANSWERS_CLAUDE")


def launcher(found: str) -> list[str]:
    """The command that starts Claude Code, never through a batch file.

    cmd.exe cuts the arguments at the first newline and runs commands it finds in them, so
    npm's claude.cmd is read for the program it starts and that program is run directly.
    """
    path = Path(found)
    if path.suffix.lower() not in (".cmd", ".bat"):
        return [found]
    starts = re.findall(r'"%(?:~dp0|dp0%)[\\/]*([^"%]+\.(?:exe|[cm]?js))"\s+%\*',
                        path.read_text(encoding="utf-8", errors="replace"), re.IGNORECASE)
    target = path.parent / starts[-1].replace("\\", "/") if starts else None
    if target and target.is_file():
        if target.suffix.lower() == ".exe":
            return [str(target)]
        beside = path.parent / "node.exe"
        node = str(beside) if beside.is_file() else shutil.which("node")
        if node and Path(node).suffix.lower() not in (".cmd", ".bat"):
            return [node, str(target)]
    raise RuntimeError(f"{found} is a batch file this tool cannot run safely: "
                       "set PM_CODE_ANSWERS_CLAUDE to claude.exe")


def run_process(cmd: list[str], cwd: Path, timeout: int) -> tuple[str, str]:
    """Run to the end and return stdout and stderr; on a timeout nothing is left running."""
    with subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          encoding="utf-8", errors="replace") as proc:
        try:
            return proc.communicate(timeout=timeout)
        except BaseException:
            if os.name == "nt":  # kill() stops one process; its children would keep the pipes open
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            proc.kill()
            raise


def run_claude(question: str, cwd: Path, model: str, timeout: int, rules: str = RULES, schema: dict = SCHEMA) -> dict:
    cmd = [
        *launcher(claude_bin()), "-p", question,
        "--model", model,
        "--tools", "Read,Grep,Glob",
        "--setting-sources", "",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--append-system-prompt", rules,
        "--output-format", "json",
        "--json-schema", json.dumps(schema),
    ]
    try:
        stdout, stderr = run_process(cmd, cwd, timeout)
    except FileNotFoundError:
        raise RuntimeError(f"Could not start Claude Code at {cmd[0]}")
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"No answer after {timeout} seconds; try a narrower question")
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"Claude gave no answer: {(stderr or stdout).strip()[:300]}")
    if data.get("is_error") or data.get("structured_output") is None:
        raise RuntimeError(f"Claude stopped: {data.get('subtype')} {str(data.get('result'))[:300]}")
    return data["structured_output"]


def answers_dir(repo: Path, home: Path) -> Path:
    d = home / "answers" / repo_key(repo)
    d.mkdir(parents=True, exist_ok=True)
    return d


def ask(repo: Path, question: str, ref: str = "HEAD", home: Path | None = None,
        model: str = "opus", timeout: int = 600) -> dict:
    if not question.strip():
        raise RuntimeError("Ask a question first")
    home = home or default_home()
    repo = Path(repo).resolve()
    sha = resolve_sha(repo, ref)
    root = ensure_snapshot(repo, sha, home)
    started = time.time()
    raw = run_claude(question, root, model, timeout)
    checked = check_answer(raw, root)
    stamp = datetime.now(timezone.utc)
    slug = re.sub(r"[^a-z0-9]+", "-", question.lower()).strip("-")[:40] or "question"
    record = {
        "id": f"{stamp:%Y%m%d-%H%M%S}-{slug}-{uuid.uuid4().hex[:4]}",
        "asked_at": stamp.isoformat(timespec="seconds"),
        "question": question,
        "repo": str(repo),
        "ref": ref,
        "sha": sha,
        "seconds": round(time.time() - started),
        **checked,
        "not_copied": submodules(repo, sha),
    }
    done = answers_dir(repo, home) / f"{record['id']}.json"
    part = done.with_name(done.name + ".tmp")
    part.write_text(json.dumps(record, indent=2), encoding="utf-8")
    os.replace(part, done)
    return record


def list_answers(repo: Path, current_sha: str, home: Path | None = None) -> list[dict]:
    home = home or default_home()
    out = []
    for f in sorted(answers_dir(Path(repo).resolve(), home).glob("*.json"), reverse=True):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
            rec["stale"] = rec["sha"] != current_sha
        except (ValueError, KeyError, TypeError):
            continue  # cut short by a crash: the other answers still show
        out.append(rec)
    return out
