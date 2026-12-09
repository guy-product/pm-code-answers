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


class Base(unittest.TestCase):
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


class CheckTest(Base):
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


class NoAnswerTest(Base):
    def no(self, searched, lines=()):
        return check_answer({"verdict": "no", "lines": list(lines), "searched": searched}, self.root)

    def test_no_with_searches_and_no_lines_stays_no(self):
        out = self.no([{"term": "SMS", "looking_for": "text messages"}])
        self.assertEqual(out["verdict"], "no")
        self.assertEqual(out["searched"][0]["matches"], 0)
        self.assertGreater(out["files_searched"], 0)

    def test_no_without_searches_becomes_not_in_code(self):
        self.assertEqual(self.no([])["verdict"], "not_in_code")

    def test_searches_are_recounted_not_trusted(self):
        out = self.no([{"term": "view-only", "looking_for": "a read-only role"}])
        t = out["searched"][0]
        self.assertEqual((t["matches"], t["files"]), (1, 1))
        self.assertEqual(t["hits"][0], {"path": "src/roles.js", "line": 3, "text": "viewer: 'view-only',"})

    def test_search_ignores_case_and_repeats(self):
        out = self.no([{"term": "canexport", "looking_for": ""}, {"term": "CanExport", "looking_for": ""}])
        self.assertEqual(len(out["searched"]), 1)
        self.assertEqual(out["searched"][0]["matches"], 1)

    def test_no_backed_by_cited_rule_needs_no_searches(self):
        out = self.no([], [{"text": "Only admins can export.", "citations": [cite()]}])
        self.assertEqual(out["verdict"], "no")
        self.assertEqual(out["searched"], [])

    def test_short_terms_ignored(self):
        self.assertEqual([t["term"] for t in self.no([{"term": "on / SMS", "looking_for": ""}])["searched"]], ["SMS"])

    def test_bundled_terms_are_split(self):
        out = self.no([{"term": "twilio / view-only or SMS", "looking_for": ""}])
        self.assertEqual([(t["term"], t["matches"]) for t in out["searched"]],
                         [("twilio", 0), ("view-only", 1), ("SMS", 0)])

    def test_unrelated_citation_on_a_no_still_checked(self):
        out = self.no([{"term": "SMS", "looking_for": ""}],
                      [{"text": "Made up.", "citations": [cite(quote="sendSms(user)")]}])
        self.assertEqual(out["verdict"], "no")
        self.assertEqual(out["lines"], [])
        self.assertEqual(len(out["dropped"]), 1)


if __name__ == "__main__":
    unittest.main()
