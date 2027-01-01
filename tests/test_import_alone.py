#!/usr/bin/env python3
"""Each of the modules every tool starts from can be the first one imported. A ring of imports passes or fails by which module is
asked for first, so a tool that starts at puzzle_io can break while the rest of the suite, which starts elsewhere, passes."""
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
FIRST = ("puzzle_io", "provenance", "source_rows", "groups", "unannounced_signs", "shared_signs", "open_grid", "puzzle_write",
         "hand_answers", "puzzle_integrity", "annotation", "wordplay")

fails = 0
running = [(name, subprocess.Popen([sys.executable, "-c", f"import {name}"], cwd=TOOLS, stderr=subprocess.PIPE, text=True))
           for name in FIRST]
for name, run in running:
    said = run.communicate()[1].strip()
    fails += bool(run.returncode)
    print(f"{'FAIL' if run.returncode else 'ok'}: {name} imports first" + (f"\n{said}" if run.returncode else ""))
sys.exit(1 if fails else 0)
