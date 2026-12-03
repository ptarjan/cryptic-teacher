#!/usr/bin/env python3
# tools/style_profile.py and tools/data/style_profiles.json (docs/STYLE_PROFILES.md, step 1):
# the data is well formed and cites evidence, resolution merges bands and defaults to strict,
# the bands reproduce the old ad-hoc exceptions exactly (annotation.LETTER_COUNT_ONLY,
# shape_queue.CONVENTION_SERIES), `emit` routes a check's findings by level, and every check
# _validate_puzzle runs goes through emit with a known rule id.
#
#     python3 tests/test_style_profile.py
import ast
import datetime
import json
from pathlib import Path

import _path  # puts tools/ on sys.path
import annotation
import series as series_meta
import shape_queue
import style_profile as S
import validate_annotations as V

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


DATA = json.loads(S.DATA.read_text(encoding="utf-8"))
BANDS = DATA["profiles"]
SHAPE_FIELDS = {k.split(".", 1)[1] for k in V.BACKLOG_MARKERS if k.startswith("wordplay.")}

# 1. Data -------------------------------------------------------------------------------------
def iso(s):
    try:
        datetime.date.fromisoformat(s)
        return True
    except (TypeError, ValueError):
        return False


def series_of(b):
    s = b.get("series", "*")
    return None if s == "*" else set(s)


def overlap(a, b):
    sa, sb = series_of(a), series_of(b)
    if sa is not None and sb is not None and not (sa & sb):
        return False
    lo = max(a.get("from") or "0000-00-00", b.get("from") or "0000-00-00")
    hi = min(a.get("to") or "9999-12-31", b.get("to") or "9999-12-31")
    return lo <= hi


ids = [b.get("id") for b in BANDS]
check("every band has a unique id, a series and a list of flags", all(ids) and len(set(ids)) == len(ids)
      and all(b.get("series") for b in BANDS) and all(isinstance(b.get("flags", []), list) for b in BANDS))
check("dates are ISO and from <= to", all((not b.get("from") or iso(b["from"])) and (not b.get("to") or iso(b["to"]))
                                         and (not (b.get("from") and b.get("to")) or b["from"] <= b["to"]) for b in BANDS))
rules = [(b["id"], r, spec) for b in BANDS for r, spec in (b.get("relax") or {}).items()]
check("every relaxed rule is in the registry", all(S.known_rule(r, SHAPE_FIELDS) for _, r, _ in rules))
check("every relaxation has a level and non-empty evidence", all(spec.get("level") in S.LEVELS and str(spec.get("evidence", "")).strip()
                                                              for _, _, spec in rules))
check("every flag a band lists is a model-pass flag a profile gates",
      all(f in annotation.MODEL_PASS and f in S.CLUE_FLAGS for b in BANDS for f in b.get("flags", [])))
check("no band names authored", all("authored" not in (series_of(b) or ()) for b in BANDS))
clash = [(a["id"], b["id"], r) for i, a in enumerate(BANDS) for b in BANDS[i + 1:] if overlap(a, b)
         for r in set(a.get("relax") or {}) & set(b.get("relax") or {})
         if a["relax"][r]["level"] != b["relax"][r]["level"]]
check("bands that overlap and name one rule agree on its level", not clash)
check("every series a band names exists", all(s in series_meta.SERIES for b in BANDS for s in (series_of(b) or ())))
check("the registry rejects an unknown rule", not S.known_rule("nonsense.rule", SHAPE_FIELDS)
      and S.known_rule("shape.anagramOfContainer", SHAPE_FIELDS) and not S.known_rule("shape.noSuchField", SHAPE_FIELDS))

# 2. Resolution -------------------------------------------------------------------------------
check("authored is strict whatever the date", S.of({"id": "authored-3", "date": "2020-01-01", "preamble": "x"}) is S.STRICT)
check("strict level is error", S.STRICT.level("anything.at.all") == "error" and not S.STRICT.allows_flag("wordplayOnly"))
azed = S.of({"id": "azed-1962", "date": "2010-03-07"})
check("azed: letter-count enumeration and shape rules off", azed.level("enumeration.words") == "off"
      and azed.level("shape.*") == "off" and azed.level("indicator.required") == "error")
check("a family wildcard answers for its members", azed.level("shape.delStraddle") == "off")
check("times keeps the enumeration and shape rules", S.of({"id": "times-9", "date": "1945-01-01"}).level("enumeration.words") == "error"
      and S.of({"id": "times-9"}).level("shape.*") == "error")
check("today every published series may use both per-clue flags (step 1: no behaviour change)",
      all(S.of({"id": f"{s}-1"}).allows_flag(f) for s in ("times", "azed", "genius", "cryptic") for f in S.CLUE_FLAGS))
check("a puzzle is read from its series key when the id says none", S.of({"series": "azed"}).level("enumeration.words") == "off")
check("an undated puzzle never matches a dated band",
      not S._matches({"series": ["times"], "from": "1930-01-01", "to": "1949-12-31"}, "times", None, False)
      and S._matches({"series": ["times"], "from": "1930-01-01", "to": "1949-12-31"}, "times", "1945-06-01", False)
      and not S._matches({"series": ["times"], "from": "1930-01-01", "to": "1949-12-31"}, "times", "1950-01-01", False))
check("a band keyed on a preamble matches only a puzzle that prints one",
      S._matches({"series": ["genius"], "when": {"preamble": True}}, "genius", None, True)
      and not S._matches({"series": ["genius"], "when": {"preamble": True}}, "genius", None, False))
check("a themeClue counts as a preamble", "preamble-device" in S.of({"id": "genius-1", "themeClue": "30-across"}).ids
      and "preamble-device" not in S.of({"id": "genius-1"}).ids)
check("of_id agrees with of for an id alone", S.of_id("azed-1962").level("shape.*") == "off"
      and S.of_id("times-1").level("shape.*") == "error" and S.of_id("authored-1") is S.STRICT)

# Merging: the stricter level wins, flags union (a synthetic band list).
real = S.bands
try:
    S.bands = lambda: ({"id": "a", "series": ["x"], "relax": {"r": {"level": "off", "evidence": "e"}}, "flags": ["wordplayOnly"]},
                       {"id": "b", "series": ["x"], "relax": {"r": {"level": "warn", "evidence": "e"}}, "flags": ["definedByPreamble"]})
    S.resolve.cache_clear()
    m = S.resolve("x", None, False)
    check("overlapping bands: stricter level wins, flags union", m.level("r") == "warn" and m.flags == {"wordplayOnly", "definedByPreamble"})
finally:
    S.bands = real
    S.resolve.cache_clear()

# 3. Equivalence with the old ad-hoc exceptions (the no-op step) ---------------------------------------
OLD_LETTER_COUNT_ONLY = {"azed", "listener", "mephisto"}
OLD_CONVENTION_SERIES = {"azed", "genius"}
every = set(series_meta.SERIES) | {"nosuchseries"}
check("enumeration.words is off for exactly the old LETTER_COUNT_ONLY series",
      {s for s in every if S.of({"id": f"{s}-1"}).level("enumeration.words") == "off"} == OLD_LETTER_COUNT_ONLY)
check("shape.* is off for exactly the old CONVENTION_SERIES",
      {s for s in every if S.of({"id": f"{s}-1"}).level("shape.*") != "error"} == OLD_CONVENTION_SERIES)
check("shape_queue.exempt follows the profile", shape_queue.exempt("azed-5") and shape_queue.exempt("genius-5")
      and not shape_queue.exempt("times-5") and not shape_queue.exempt(None))
check("the old constants are gone", not hasattr(annotation, "LETTER_COUNT_ONLY") and not hasattr(shape_queue, "CONVENTION_SERIES"))
entry = {"clue": {"text": "x", "enumeration": "4,3"}, "solution": "ABCDEFG"}
check("answer_marks: an Azed's letter count stands, a Times answer reads its words",
      annotation.answer_marks(entry, {"id": "azed-1"}) is None and annotation.answer_marks(entry, {"id": "times-1"}) is not None
      and annotation.answer_marks(entry, {"id": "mephisto-1"}) is None and annotation.answer_marks(entry, None) is not None)

# emit ----------------------------------------------------------------------------------------
def noisy(errors, warnings, tag="t"):
    errors.append(f"{tag}: e")
    warnings.append(f"{tag}: w")
    return 5


def run_emit(style, rule):
    e, w = ["first"], []
    got = S.emit(style, rule, e, w, noisy, e, w, tag="k")
    return got, e, w


off = S.Profile(relax=(("r.off", "off"), ("r.warn", "warn"), ("fam.*", "warn")))
check("emit: error level files errors and warnings where they belong", run_emit(S.STRICT, "r.off") == (5, ["first", "k: e"], ["k: w"]))
check("emit: warn level files the error as a warning", run_emit(off, "r.warn") == (5, ["first"], ["k: e", "k: w"]))
check("emit: off drops what the check filed", run_emit(off, "r.off") == (5, ["first"], []))
check("emit: a family wildcard routes its members", run_emit(off, "fam.x")[2] == ["k: e", "k: w"])
check("emit passes keyword sinks through", S.emit(S.STRICT, "r", [], [], lambda **kw: kw["sink"], sink=[]) == [])

# 4. Call-site coverage -------------------------------------------------------------------------
STRUCTURAL = {"check_no_markup", "check_groups", "check_type", "check_anagram_letters",
              "check_every_clue_is_annotated", "check_preamble", "check_answer_matches_separators"}
tree = ast.parse(Path(V.__file__).read_text(encoding="utf-8"))
fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_validate_puzzle")
wrapped, bare, bad_ids = set(), set(), []
for n in ast.walk(fn):
    if not isinstance(n, ast.Call):
        continue
    if isinstance(n.func, ast.Name) and n.func.id == "emit":
        rule, check_fn = n.args[1], n.args[4]
        if not (isinstance(rule, ast.Constant) and S.known_rule(rule.value, SHAPE_FIELDS)):
            bad_ids.append(ast.dump(rule)[:60])
        if isinstance(check_fn, ast.Name):
            wrapped.add(check_fn.id)
    elif isinstance(n.func, ast.Name) and n.func.id.startswith("check_"):
        bare.add(n.func.id)
check("every emit call names a known rule id", not bad_ids and wrapped)
check("every check _validate_puzzle runs is wrapped in emit or structural: " + ", ".join(sorted(bare - STRUCTURAL)),
      bare <= STRUCTURAL)
check("a structural check is never wrapped (a profile cannot relax it)", not (wrapped & STRUCTURAL))
check("the wrapped checks are the ones that used to be called bare", len(wrapped) >= 40)

# The flag gate: a flag the profile does not allow is refused, naming the source; ours always pass.
def flag_errors(pid, flag):
    ann = {"type": "anagram", "answer": "X", "blocks": [{"x": 1}], flag: True}
    puzzle = {"id": pid, "series": pid.split("-")[0], "entries": [{"number": 1, "direction": "across", "clue": {"text": "Foo bar"}, "solution": "XX",
                                      "annotation": ann}]}
    real_of, real_bands = S.of, S.bands
    S.of = lambda p: S.Profile(ids=("t",), flags=frozenset(), labels=("Test band",))
    try:
        return [m for m in V._validate_puzzle(puzzle, schema=False)[1] if "not allowed for" in m]
    finally:
        S.of = real_of
        S.bands = real_bands


got = flag_errors("times-1", "wordplayOnly")
check("a refused flag is an error naming the source", len(got) == 1 and "times-1 (Test band)" in got[0] and "wordplayOnly" in got[0])
check("authored puzzles skip the flag gate (step 1)", flag_errors("authored-1", "wordplayOnly") == [])

raise SystemExit(1 if fails else 0)
