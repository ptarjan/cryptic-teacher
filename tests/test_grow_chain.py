"""GROW_CHAIN: the CPU a page's grown reads took is not charged against the next grown step's allowance (plain script)."""
import time

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import fix_reasons

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


check("outside a read nothing is spent", not fa.optional_spent() and not fa.optional_spent(True))
fa._BUDGET.start = time.monotonic()
fa._BUDGET.cpu0, fa._BUDGET.base, fa._BUDGET.grown = time.process_time(), None, 0.0
try:
    now = time.process_time()
    fa._BUDGET.base = (1.0, now - 5.0)  # the base read cost 1 s; the retries since have used 5 s, 4 of them in grown reads
    fa._BUDGET.grown = 4.5
    check("the allowance is spent when charged in full", fa.optional_spent())
    check("a grown step is not charged for earlier grown reads", not fa.optional_spent(True))
    fa._BUDGET.grown = 0.0
    check("with no grown read behind it the grown step is charged as before", fa.optional_spent(True))
finally:
    fa._BUDGET.start = fa._BUDGET.base = None
reason = fix_reasons.registered()["20261231_2359_grow_chain"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
check("a row with no cached reading is not due", not reason.due(
    {"edition": "GaleTelegraph1958UKEnglish/1958-12-30", "readAt": "2026-10-01T00:00:00+00:00",
     "verdicts": [{"number": 1, "window": "grow", "blank": {"1-across": "no reading laid a clue on it"}}]}))
raise SystemExit(1 if fails else 0)
