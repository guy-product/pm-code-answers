"""Pin a repo to one commit: a read-only copy of its files at that commit."""

import hashlib
import io
import os
import subprocess
import tarfile
from pathlib import Path


def default_home() -> Path:
    env = os.environ.get("PM_CODE_ANSWERS_HOME")
    if env:
        return Path(env)
    return Path.home() / ".pm-code-answers"


def git(repo: Path, *args: str) -> bytes:
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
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


def ensure_snapshot(repo: Path, sha: str, home: Path) -> Path:
    """Extract the tracked files at `sha` once; later calls reuse the copy."""
    target = home / "snapshots" / repo_key(repo) / sha
    done = target / ".pm-code-answers-complete"
    if done.exists():
        return target
    target.mkdir(parents=True, exist_ok=True)
    data = git(repo, "archive", "--format=tar", sha)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        try:
            tar.extractall(target, filter="data")
        except TypeError:  # Python before 3.10.12 has no extraction filters
            tar.extractall(target)
    done.write_text(sha)
    return target
