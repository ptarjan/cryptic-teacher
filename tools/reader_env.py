"""Run a tool on the page readers' own Python.

tools/ocr_remote.py reads pages on the desktop only when both ends hold the same versions. Where the shared Python has
others, ~/.local/ocr-venv holds the desktop's. Timed jobs get it from tools/claude_path.sh; a tool started by hand calls
enter() first, or every page it reads falls back to this machine.
"""
import os
import sys
from pathlib import Path


def enter(home=None, prefix=None, execve=os.execve):
    """Start this command again on ~/.local/ocr-venv, its bin/ first on PATH, unless it is on it already or this
    machine has none."""
    venv = Path(home or Path.home()) / ".local/ocr-venv"
    python = venv / "bin/python3"
    if Path(prefix or sys.prefix) == venv or not os.access(python, os.X_OK):
        return
    path = f"{python.parent}{os.pathsep}{os.environ.get('PATH', '')}"
    sys.stdout.flush()
    execve(str(python), [str(python), *sys.orig_argv[1:]], {**os.environ, "PATH": path})
