import tempfile
import unittest
from pathlib import Path

from pm_code_answers.check import check_answer

CODE = """export const ROLES = {
  admin: 'admin',
  viewer: 'view-only',
};

export function canExport(role) {
  return role === ROLES.admin;
}
"""


def cite(path="src/roles.js", start=6, end=8, quote="return role === ROLES.admin;"):
    return {"path": path, "start_line": start, "end_line": end, "quote": quote}


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "src").mkdir()
        (self.root / "src" / "roles.js").write_text(CODE, encoding="utf-8")
        (self.root.parent / "outside.txt").write_text("return role === ROLES.admin;", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self, *cites, verdict="yes"):
        return check_answer({"verdict": verdict, "lines": [{"text": "Only admins can export.", "citations": list(cites)}]}, self.root)

    def test_good_citation_kept_with_snippet(self):
        out = self.run_check(cite())
        self.assertEqual(out["verdict"], "yes")
        self.assertEqual(len(out["lines"]), 1)
        self.assertIn("canExport", out["lines"][0]["citations"][0]["snippet"])

    def test_quote_whitespace_ignored(self):
        self.assertEqual(len(self.run_check(cite(quote="return   role ===\nROLES.admin;"))["lines"]), 1)

    def test_quote_near_range_allowed(self):
        self.assertEqual(len(self.run_check(cite(start=4, end=5))["lines"]), 1)

    def test_made_up_quote_dropped(self):
        out = self.run_check(cite(quote="return role === ROLES.owner;"))
        self.assertEqual(out["lines"], [])
        self.assertEqual(out["verdict"], "not_in_code")
        self.assertIn("quote not at those lines", out["dropped"][0]["reasons"][0])

    def test_quote_far_from_lines_dropped(self):
        self.assertEqual(self.run_check(cite(start=1, end=2))["lines"], [])

    def test_missing_file_dropped(self):
        self.assertEqual(self.run_check(cite(path="src/nope.js"))["lines"], [])

    def test_lines_out_of_range_dropped(self):
        self.assertEqual(self.run_check(cite(start=7, end=99))["lines"], [])

    def test_path_escape_dropped(self):
        self.assertEqual(self.run_check(cite(path="../outside.txt", start=1, end=1))["lines"], [])

    def test_absolute_path_dropped(self):
        self.assertEqual(self.run_check(cite(path=str(self.root / "src" / "roles.js")))["lines"], [])

    def test_short_quote_dropped(self):
        self.assertEqual(self.run_check(cite(quote="role"))["lines"], [])

    def test_one_good_citation_saves_the_line(self):
        out = self.run_check(cite(path="src/nope.js"), cite())
        self.assertEqual(len(out["lines"][0]["citations"]), 1)

    def test_windows_and_dot_paths(self):
        self.assertEqual(len(self.run_check(cite(path=".\\src\\roles.js"))["lines"]), 1)


if __name__ == "__main__":
    unittest.main()
