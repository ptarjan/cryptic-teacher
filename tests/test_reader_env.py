"""reader_env.enter() restarts a tool on the readers' Python once, and only where the machine has one."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import reader_env

with tempfile.TemporaryDirectory() as home:
    ran = []

    def note(*args):
        ran.append(args)

    reader_env.enter(home, "/usr", note)
    assert not ran, "a machine without the venv keeps its Python"
    venv = Path(home) / ".local/ocr-venv"
    (venv / "bin").mkdir(parents=True)
    python = venv / "bin/python3"
    python.write_text("#!/bin/sh\n")
    python.chmod(0o755)
    reader_env.enter(home, "/usr", note)
    assert len(ran) == 1, ran
    exe, argv, env = ran[0]
    assert exe == str(python) and argv == [str(python), *sys.orig_argv[1:]], ran
    assert env["PATH"].split(":")[0] == str(venv / "bin"), env["PATH"]
    reader_env.enter(home, str(venv), note)
    assert len(ran) == 1, "already on it: not started again"
print("ok")
