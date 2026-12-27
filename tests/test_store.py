import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from pm_code_answers.ask import answers_dir, list_answers


class StaleTest(unittest.TestCase):
    def test_answer_from_older_commit_is_marked(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, home = Path(tmp) / "repo", Path(tmp) / "home"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            d = answers_dir(repo, home)
            for i, sha in enumerate(["aaa", "bbb"]):
                (d / f"2026120{i}-q.json").write_text(json.dumps({"sha": sha, "question": "q"}))
            (d / "20261209-cut.json").write_text('{"sha": ')
            (d / "20261208-odd.json").write_text("{}")
            marks = {a["sha"]: a["stale"] for a in list_answers(repo, "bbb", home)}
            self.assertEqual(marks, {"aaa": True, "bbb": False})


if __name__ == "__main__":
    unittest.main()
