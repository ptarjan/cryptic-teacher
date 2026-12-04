#!/usr/bin/env python3
# Every solve reads all of tools/solve_prompt.md, so a diagnosis that adds a rule
# to it must trade words, not append. (Its own script: a prompt edit used to
# fail the unrelated solve_misses test.)
#
#     python3 tests/test_solve_prompt_cap.py
import pathlib
import sys

CAP = 500
path = pathlib.Path(__file__).resolve().parent.parent / "tools" / "solve_prompt.md"
words = len(path.read_text().split())
if words > CAP:
    print(f"FAIL: tools/solve_prompt.md is {words} words, {words - CAP} over the {CAP} cap: "
          f"cut or shorten an existing rule it already has by {words - CAP} words, do not raise the cap")
    sys.exit(1)
print(f"ok: tools/solve_prompt.md is {words} words, within the {CAP} cap")
