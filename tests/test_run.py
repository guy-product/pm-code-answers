import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from pm_code_answers.ask import launcher, run_claude

ROOT = Path(__file__).resolve().parent.parent
# What npm writes for a global install on Windows, cut to the lines that matter.
SHIM = '@ECHO off\r\nSET dp0=%~dp0\r\n"node"  "%dp0%\\pkg\\cli.js" %*\r\n'
REPLY = """const fs = require("fs");
fs.writeFileSync(__dirname + "/args.json", JSON.stringify(process.argv.slice(2)));
console.log(JSON.stringify({ structured_output: { verdict: "yes", lines: [], searched: [] } }));
"""
SLOW = """require("child_process").spawnSync(process.execPath, ["-e", "setTimeout(() => {}, 15000)"], { stdio: "inherit" });
"""


class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "pkg").mkdir()
        (self.dir / "work").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def run_shim(self, question, script, shim=SHIM, timeout=60):
        (self.dir / "pkg" / "cli.js").write_text(script)
        (self.dir / "claude.cmd").write_bytes(shim.encode())
        with mock.patch.dict(os.environ, {"PM_CODE_ANSWERS_CLAUDE": str(self.dir / "claude.cmd")}):
            return run_claude(question, self.dir / "work", "opus", timeout)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_npm_launcher_gets_every_argument_and_runs_nothing_from_the_question(self):
        for question in ('x" & echo INJECTED> made.txt & rem "', "roles&echo.PLAIN>made.txt", "Can a viewer export?"):
            self.assertEqual(self.run_shim(question, REPLY)["verdict"], "yes")
            args = json.loads((self.dir / "pkg" / "args.json").read_text())
            self.assertEqual(args[:2], ["-p", question])
            self.assertIn("\n", args[args.index("--append-system-prompt") + 1])
            self.assertEqual(json.loads(args[args.index("--json-schema") + 1])["type"], "object")
            self.assertEqual(list((self.dir / "work").iterdir()), [])

    def test_a_batch_file_with_no_known_program_is_refused_not_run(self):
        with self.assertRaisesRegex(RuntimeError, "set PM_CODE_ANSWERS_CLAUDE to claude.exe"):
            self.run_shim("x", REPLY, shim="@echo ran> made.txt\r\n@py other.py %*\r\n")
        self.assertEqual(list((self.dir / "work").iterdir()), [])

    def test_a_launcher_for_a_program_starts_that_program(self):
        exe = self.dir / "pkg" / "claude.exe"
        exe.write_bytes(b"")
        for line in ('"%dp0%\\pkg\\claude.exe"   %*', '@"%~dp0\\pkg\\claude.exe" %*'):
            (self.dir / "claude.cmd").write_text(f"@ECHO off\n{line}\n")
            self.assertEqual(launcher(str(self.dir / "claude.cmd")), [str(exe)])
        self.assertEqual(launcher("/usr/bin/claude"), ["/usr/bin/claude"])

    @unittest.skipUnless(os.name == "nt" and shutil.which("node"), "Windows process tree, needs node")
    def test_the_timeout_stops_the_whole_run(self):
        started = time.time()
        with self.assertRaisesRegex(RuntimeError, "No answer after 2 seconds"):
            self.run_shim("x", SLOW, timeout=2)
        self.assertLess(time.time() - started, 10)


class OutputTest(unittest.TestCase):
    """Piped output in the encoding Windows uses by default: any character must print."""

    def run_piped(self, code, *args):
        env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
        out = subprocess.run([sys.executable, "-B", "-c", code, *args], cwd=ROOT, env=env, capture_output=True)
        self.assertEqual(out.returncode, 0, out.stderr.decode(errors="replace"))
        return out.stdout.decode("utf-8")

    def test_command_line(self):
        out = self.run_piped("""
import sys
from pm_code_answers import __main__ as m
m.ask = lambda *a: {"verdict": "yes", "sha": "abcdef0", "seconds": 1, "searched": [], "dropped": [],
                    "lines": [{"text": "Settings \\u2192 Pages", "citations": [{"path": "a", "start_line": 1}]}]}
sys.exit(m.main())
""", "--repo", ".", "q")
        self.assertIn("Settings \u2192 Pages", out)

    def test_eval(self):
        with tempfile.TemporaryDirectory() as tmp:
            questions = Path(tmp) / "q.json"
            questions.write_text(json.dumps([{"id": i, "question": "Is \u2192 there?", "expected_verdict": "yes"}
                                             for i in (1, 2)]), encoding="utf-8-sig")  # a BOM, as Windows PowerShell writes
            out = self.run_piped("""
import sys
sys.path.insert(0, "eval")
import run_eval as m
m.ask = lambda *a: {"verdict": "yes", "lines": [], "dropped": []}
sys.exit(m.main())
""", "--repo", ".", "--questions", str(questions), "--out", str(Path(tmp) / "out.json"))
        self.assertEqual(out.count("Is \u2192 there?"), 2)
        self.assertIn('"verdict_exact": 2', out)

    def test_eval_rerun_asks_only_what_failed_or_is_new(self):
        with tempfile.TemporaryDirectory() as tmp:
            questions, out = Path(tmp) / "q.json", Path(tmp) / "out.json"
            args = ("--repo", ".", "--questions", str(questions), "--out", str(out))

            def run(ids, failing):
                questions.write_text(json.dumps([{"id": i, "question": f"q{i}", "expected_verdict": "yes"}
                                                 for i in ids]))
                return self.run_piped(f"""
import sys
sys.path.insert(0, "eval")
import run_eval as m
def ask(repo, question, commit):
    print("asked", question)
    if question in {failing!r}:
        raise RuntimeError("usage limit" if question == "q1" else "")  # an error can come with no text
    return {{"verdict": "yes", "lines": [], "dropped": []}}
m.ask = ask
sys.exit(m.main())
""", *args)

            self.assertIn('"errors": 2', run((1, 2, 3), ["q1", "q3"]))
            again = run((1, 2, 3, 4), ["q3"])
            self.assertEqual([line for line in again.splitlines() if line.startswith("asked")],
                             ["asked q1", "asked q3", "asked q4"])
            self.assertIn('"questions": 4', again)
            self.assertIn('"verdict_exact": 3', again)
            self.assertIn('"errors": 1', again)
            saved = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual([(r["id"], r["verdict"]) for r in saved],
                             [(1, "yes"), (2, "yes"), (3, "error"), (4, "yes")])


if __name__ == "__main__":
    unittest.main()
