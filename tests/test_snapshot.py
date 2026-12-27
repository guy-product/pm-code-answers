import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pm_code_answers.snapshot import ensure_snapshot, not_searched, resolve_sha, submodules

DONE = ".pm-code-answers-complete"


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo, self.home = Path(self.tmp.name) / "repo", Path(self.tmp.name) / "home"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, stdin=None):
        return subprocess.run(["git", "-C", str(self.repo), *args], input=stdin, check=True,
                              capture_output=True).stdout.decode().strip()

    def add(self, path, text):
        f = self.repo / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text.encode())
        self.git("add", path)

    def link(self, path, to):
        blob = self.git("hash-object", "-w", "--stdin", stdin=to.encode())
        self.git("update-index", "--add", "--cacheinfo", f"120000,{blob},{path}")

    def commit(self):
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "x")
        return resolve_sha(self.repo)

    def snap(self, repo=None):
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "x")
        repo = repo or self.repo
        return ensure_snapshot(repo, resolve_sha(repo), self.home)

    def files(self, root):
        return {f.relative_to(root).as_posix(): f.read_text(encoding="utf-8") for f in root.rglob("*")
                if f.is_file() and f.name != DONE}

    def test_export_ignored_and_substituted_files_are_copied_as_tracked(self):
        self.add(".gitattributes", "docs export-ignore\nv.txt export-subst\n")
        self.add("docs/sms.md", "Twilio SMS supported\n")
        self.add("v.txt", "$Format:%H$\n")
        (self.repo / "untracked.txt").write_text("no")
        files = self.files(self.snap())
        self.assertEqual(sorted(files), [".gitattributes", "docs/sms.md", "v.txt"])
        self.assertEqual(files["v.txt"], "$Format:%H$\n")

    def test_a_submodule_is_named_as_not_searched(self):
        self.add("app.txt", "x\n")
        self.assertEqual((submodules(self.repo, self.commit()), not_searched([])), ([], ""))
        self.git("update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},parts/billing")
        found = submodules(self.repo, self.commit())
        self.assertEqual(found, ["parts/billing"])
        self.assertEqual(not_searched(found), "Not searched: parts/billing (a submodule)")

    def test_links_never_leave_the_copy_and_links_inside_it_work(self):
        self.add("docs/a.txt", "hello\n")
        self.link("out", "../shared/config")
        self.link("in", "docs/a.txt")
        self.link("docs/again", "../in")
        self.link("loop", "loop")
        root = self.snap()
        files = self.files(root)
        self.assertEqual(files["out"], "../shared/config")
        self.assertEqual((files["in"], files["docs/again"]), ("hello\n", "hello\n"))
        self.assertFalse(any(f.is_symlink() for f in root.rglob("*")))

    def test_a_subfolder_copies_only_itself(self):
        self.add("top.txt", "top\n")
        self.add("app/a.txt", "a\n")
        self.assertEqual(self.files(self.snap(self.repo / "app")), {"a.txt": "a\n"})

    def test_a_path_past_260_characters_is_copied(self):
        path = "/".join(["d" * 40] * 6) + "/a.txt"  # tracked by its blob: the repo's own folder need not hold it
        self.git("update-index", "--add", "--cacheinfo", f"100644,{self.git('hash-object', '-w', '--stdin', stdin=b'a')},{path}")
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}):
            root = self.snap()
        listed = subprocess.run(["git", "-c", "core.longpaths=true", "ls-files", "-o"], cwd=root, capture_output=True, text=True)
        self.assertTrue(os.path.exists(("\\\\?\\" if os.name == "nt" else "") + str((root / path).resolve())), listed.stderr)

    def test_a_bare_repo_works(self):
        self.add("a.txt", "a\n")
        self.snap()
        bare = Path(self.tmp.name) / "bare.git"
        self.git("clone", "-q", "--bare", ".", str(bare))
        self.assertEqual(self.files(ensure_snapshot(bare, resolve_sha(bare), self.home)), {"a.txt": "a\n"})

    def test_pinned_and_reused_and_an_older_partial_copy_is_made_again(self):
        self.add("a.txt", "one\n")
        root = self.snap()
        self.add("a.txt", "two\n")
        self.assertEqual(self.files(root), {"a.txt": "one\n"})
        sha = root.name
        (root / "a.txt").write_bytes(b"kept\n")
        self.assertEqual(self.files(ensure_snapshot(self.repo, sha, self.home)), {"a.txt": "kept\n"})
        (root / DONE).write_text(sha)  # what earlier versions wrote
        self.assertEqual(self.files(ensure_snapshot(self.repo, sha, self.home)), {"a.txt": "one\n"})

    def test_the_repo_is_left_as_it_was(self):
        self.add("a.txt", "a\n")
        self.add("b.txt", "b\n")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "x")
        (self.repo / "a.txt").write_bytes(b"edited\n")
        self.add("c.txt", "staged\n")
        before = self.git("status", "--porcelain")
        ensure_snapshot(self.repo, resolve_sha(self.repo), self.home)
        self.assertEqual(self.git("status", "--porcelain"), before)


if __name__ == "__main__":
    unittest.main()
