"""Product questions answered from code, each line cited to file and line at a commit."""

import sys

from .ask import ask, list_answers  # noqa: F401


def utf8_output() -> None:
    """Print any character: piped output on Windows is cp1252 by default and fails on the rest."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
