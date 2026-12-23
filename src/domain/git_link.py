"""Read which version of the research code is checked out, so that a run can store it (UC-03)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .errors import StorageError


def read_code_version(folder: Path) -> str:
    """Return the current commit of a Git folder, such as `1a2b3c4 Fix the loader (main)`.

    Changes that are not committed yet are mentioned, because the commit alone would not be the
    code that ran.
    """
    commit = _git(folder, "log", "-1", "--format=%h %s")
    branch = _git(folder, "rev-parse", "--abbrev-ref", "HEAD")
    details = [] if branch == "HEAD" else [branch]
    if _git(folder, "status", "--porcelain"):
        details.append("with uncommitted changes")
    return f"{commit} ({', '.join(details)})" if details else commit


def _git(folder: Path, *arguments: str) -> str:
    try:
        run = subprocess.run(
            ["git", "-C", str(folder), *arguments],
            capture_output=True, encoding="utf-8", errors="replace", timeout=20, check=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise StorageError(
            f"Git cannot read a commit in the code folder {folder}. Check that Git is installed "
            "and that the folder is a repository with at least one commit."
        ) from error
    return run.stdout.strip()
