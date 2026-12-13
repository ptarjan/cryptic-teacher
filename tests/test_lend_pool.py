"""LEND_POOL: a blank light with no entry takes a lent clue whose count fills its cells; a count that does not fit is not lent."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


lent = {"5-down": ("A poor thing", "(4)", None), "6-down": ("Not fitting", "(9)", None)}
laid, blank, got = fa.lend_laid({}, {"5-down": "no reading laid a clue on it", "6-down": "no reading laid a clue on it"}, lent,
                                lengths={"5-down": 4, "6-down": 5})
check("a fitting clue is lent to a light with no entry", laid.get("5-down", ("",))[0] == "A poor thing" and "5-down" not in blank)
check("a clue of another count is not", "6-down" in blank and "6-down" not in laid)
check("pooled_laid takes the best read's first", fa.pooled_laid({"_laid": {"1-across": ("a", "(3)", None)}},
                                                                [({"_laid": {"1-across": ("b", "(3)", None), "2-down": ("c", "(2)", None)}}, None)])
      == {"1-across": ("a", "(3)", None), "2-down": ("c", "(2)", None)})
check("reason ranked", fix_reasons.registered()["20261231_2359_lend_pool"].text in fa.RANKS)
check("a row with no cached reading is not due", not fa.lend_pool_due(
    {"edition": "GaleTelegraph1958UKEnglish/1958-09-27", "verdicts": [{"number": 1, "blank": {"1-down": "no reading laid a clue on it"}}]}))
raise SystemExit(1 if fails else 0)
