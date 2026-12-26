#!/usr/bin/env python3
# Does every file and command tools/data/GENERATED.md names exist?
#
#     python3 tests/test_generated_data.py
#
# The table is the one link from a committed derived file to what rebuilds it. A
# generator renamed or deleted, or a file moved, fails here.
import os
import re
import subprocess
from pathlib import Path

from _check import indented as check, fails

os.chdir(Path(__file__).resolve().parent.parent)
tracked = subprocess.run(["git", "ls-files", "tools", "sync"], capture_output=True, text=True, check=True).stdout.split("\n")

rows = re.findall(r"^\| `([^`]+)` \| `([^`]+)` \|", Path("tools/data/GENERATED.md").read_text(encoding="utf-8"), re.M)
check("the table has rows", bool(rows))
for name, command in rows:
    there = any(f.startswith(name) for f in tracked) if name.endswith("/") else name in tracked
    check(f"{name} is committed", there)
    words = command.split()
    script = words[1] if len(words) > 1 else ""
    check(f"{name}: {script or command} is a committed script", words[0] in ("python3", "bash", "node") and script in tracked)
    if script in tracked:
        source = Path(script).read_text(encoding="utf-8")
        for word in words[2:]:
            check(f"{name}: {script} knows {word}", word in source)

raise SystemExit(1 if fails else 0)
