"""Pin a repo to one commit: a read-only copy of its files at that commit."""

import hashlib
import os
import posixpath
import shutil
import subprocess
import tempfile
from pathlib import Path


def default_home() -> Path:
    env = os.environ.get("PM_CODE_ANSWERS_HOME")
    if env:
        return Path(env)
    return Path.home() / ".pm-code-answers"


def git(repo: Path, *args: str, env: dict | None = None) -> bytes:
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env)
    if out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {out.stderr.decode(errors='replace').strip()}")
    return out.stdout


def resolve_sha(repo: Path, ref: str = "HEAD") -> str:
    repo = Path(repo)
    if not repo.is_dir():
        raise RuntimeError(f"{repo} is not a folder")
    try:
        git(repo, "rev-parse", "--git-dir")
    except RuntimeError:
        raise RuntimeError(f"{repo} is not a git repo: point --repo at a folder you cloned with git")
    try:
        return git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}").decode().strip()
    except RuntimeError:
        raise RuntimeError(f"No commit, branch or tag called {ref!r} in {repo.name}")


def repo_key(repo: Path) -> str:
    resolved = str(Path(repo).resolve()).lower()
    return f"{Path(repo).resolve().name}-{hashlib.sha1(resolved.encode()).hexdigest()[:8]}"


def submodules(repo: Path, sha: str) -> list[str]:
    """The folders at `sha` that are git submodules: pointers in the commit, so their code is not in the copy."""
    tree = git(repo, "ls-tree", "-r", "-z", sha).decode(errors="replace").split("\0")
    return [e.split("\t", 1)[1] for e in tree if e.startswith("160000 ")]


def not_searched(folders: list[str]) -> str:
    """The line that says so, "" when there is none."""
    return f"Not searched: {', '.join(folders)} ({'a submodule' if len(folders) == 1 else 'submodules'})" if folders else ""


def ensure_snapshot(repo: Path, sha: str, home: Path) -> Path:
    """Copy the tracked files at `sha` once; later calls reuse the copy.

    A checkout through a throwaway index, not `git archive`, which leaves out export-ignore files.
    Links are written as plain files, so none can lead out of the copy.
    """
    target = home.resolve() / "snapshots" / repo_key(repo) / sha
    done = target / ".pm-code-answers-complete"
    complete = f"{sha} checkout"  # copies made by git archive hold only the sha and are made again
    prefix = git(repo, "rev-parse", "--show-prefix").decode().strip()  # set when repo is a subfolder
    root = target / prefix
    if done.exists() and done.read_text() == complete:
        return root
    entries = [e.split("\t", 1) for e in
               git(repo, "ls-tree", "-r", "-z", sha).decode(errors="surrogateescape").split("\0") if e]
    if prefix and not entries:
        raise RuntimeError(f"{prefix} has no files at commit {sha[:7]}")
    root.mkdir(parents=True, exist_ok=True)
    git_dir = git(repo, "rev-parse", "--absolute-git-dir").decode().strip()
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp) / "index")}
        tree = [f"--git-dir={git_dir}", f"--work-tree={target}", "-c", "core.symlinks=false",
                "-c", "core.sparseCheckout=false", "-c", "core.splitIndex=false",
                "-c", "core.longpaths=true"]  # Windows: the copy sits deeper than the repo
        git(root, *tree, "read-tree", sha, env=env)
        git(root, *tree, "checkout-index", "--all", "--force", env=env)
    links = {path: git(repo, "cat-file", "blob", meta.split()[2]).decode(errors="surrogateescape")
             for meta, path in entries if meta.startswith("120000")}
    files = {path for meta, path in entries if meta.startswith("100")}
    for path in links:  # a link to a file in the copy gets that file's content
        end, hops = path, 0
        while end in links and hops < 20:
            end, hops = posixpath.normpath(posixpath.join(posixpath.dirname(end), links[end])), hops + 1
        if end in files:
            shutil.copyfile(root / end, root / path)
    done.write_text(complete)
    return root
