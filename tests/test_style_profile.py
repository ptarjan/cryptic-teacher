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
import build_annotate_prompt
import series as series_meta
import shape_queue
import style_profile as S
import validate_annotations as V
from _check import indented as check, fails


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
      all(f in annotation.MODEL_PASS and f in S.CLUE_FLAGS for b in BANDS for f in b.get("flags", []) + b.get("labelledFlags", [])))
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
check("azed: letter-count enumeration off, only the named shape rules off (step 4)", azed.level("enumeration.words") == "off"
      and azed.level("shape.*") == "error" and azed.level("indicator.required") == "error")
NAMED = ("anagramOfContainer", "delStraddle", "halvedAsDeletion", "indLeafOverlap", "repeatInLeaf", "nestedSameOp",
         "splitSharedIndicator", "arityIns", "paddingLeaf")
check("azed and genius are exempt from the nine named shape rules only",
      all(S.of({"id": f"{s}-1"}).level(f"shape.{r}") == "off" for s in ("azed", "genius") for r in NAMED)
      and all(S.of({"id": f"{s}-1", "preamble": "x"}).level(f"shape.{r}") == "error" for s in ("azed", "genius")
              for r in ("cdefRepeat", "deletionScattered", "charadeInCharade", "singleLeaf", "linkInLeaf", "unchecked", "ddMissesWordplay", "anagramCharade")))
check("shape.noIndicator is exempt only where the puzzle prints a preamble",
      S.of({"id": "azed-1", "preamble": "x"}).level("shape.noIndicator") == "off" and S.of({"id": "genius-1", "themeClue": "1"}).level("shape.noIndicator") == "off"
      and S.of({"id": "azed-1"}).level("shape.noIndicator") == "error" and S.of({"id": "genius-1"}).level("shape.noIndicator") == "error")
check("no other series is exempt from any shape rule (a preamble or not)",
      all(S.of({"id": f"{s}-1", "preamble": "x"}).level(f"shape.{r}") == "error"
          for s in ("times", "listener", "mephisto", "cryptic", "telegraph", "authored") for r in NAMED + ("noIndicator",)))
check("times keeps the enumeration and shape rules", S.of({"id": "times-9", "date": "1945-01-01"}).level("enumeration.words") == "error"
      and S.of({"id": "times-9"}).level("shape.delStraddle") == "error")
check("a puzzle is read from its series key when the id says none", S.of({"series": "azed"}).level("enumeration.words") == "off")
check("an undated puzzle never matches a dated band",
      not S._matches({"series": ["times"], "from": "1930-01-01", "to": "1949-12-31"}, "times", None, False)
      and S._matches({"series": ["times"], "from": "1930-01-01", "to": "1949-12-31"}, "times", "1945-06-01", False)
      and not S._matches({"series": ["times"], "from": "1930-01-01", "to": "1949-12-31"}, "times", "1950-01-01", False))
check("a band keyed on a preamble matches only a puzzle that prints one",
      S._matches({"series": ["genius"], "when": {"preamble": True}}, "genius", None, True)
      and not S._matches({"series": ["genius"], "when": {"preamble": True}}, "genius", None, False))
def canberra_sunday(date):
    return S.of({"id": "canberra-1", "date": date}).level("anagram.unsignalled")


check("a Canberra Sunday of 1987-07-05 to 1990-09-30 may print an anagram with no signal", canberra_sunday("1988-04-17") == "allow")
check("not a weekday of those years, a Sunday just outside them, or an undated puzzle",
      all(canberra_sunday(d) == "error" for d in ("1988-04-18", "1987-06-28", "1990-10-07", None)))
check("of_id agrees with of for an id alone", S.of_id("azed-1962").level("shape.delStraddle") == "off"
      and S.of_id("times-1").level("shape.delStraddle") == "error" and S.of_id("authored-1") is S.STRICT)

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
OLD_LETTER_COUNT_ONLY = {"azed", "listener"}   # mephisto only to 2017-04-30 (step 5)
OLD_CONVENTION_SERIES = {"azed", "genius"}
every = set(series_meta.SERIES) | {"nosuchseries"}
check("enumeration.words is off for exactly the old LETTER_COUNT_ONLY series",
      {s for s in every if S.of({"id": f"{s}-1"}).level("enumeration.words") == "off"} == OLD_LETTER_COUNT_ONLY)
check("a shape rule is off for exactly the old CONVENTION_SERIES (step 4: only the named ones)",
      {s for s in every if S.of({"id": f"{s}-1"}).level("shape.delStraddle") != "error"} == OLD_CONVENTION_SERIES)
check("shape_queue.exempt follows the profile", shape_queue.exempt("azed-5") and shape_queue.exempt("genius-5")
      and not shape_queue.exempt("times-5") and not shape_queue.exempt(None))
check("shape_queue.exempt is per rule: the named ones for Azed, none else; a class name in snake_case or the renamed forms resolves",
      shape_queue.exempt("azed-5", "delStraddle") and shape_queue.exempt("genius-5", "arity_ins")
      and not shape_queue.exempt("azed-5", "cdefRepeat") and not shape_queue.exempt("azed-5", "anaCharade")
      and not shape_queue.exempt("times-5", "delStraddle") and not shape_queue.exempt("azed-5", "unchecked_leaf")
      and shape_queue.shape_field("anaCharade") == "anagramCharade" and shape_queue.shape_field("ind_leaf_overlap") == "indLeafOverlap")
check("a queue row is exempt only when every class it names is", shape_queue.exempt_reason("azed-5", "delStraddle: x; repeatInLeaf: y")
      and not shape_queue.exempt_reason("azed-5", "delStraddle: x; cdefRepeat: y") and not shape_queue.exempt_reason("times-5", "delStraddle: x")
      and not shape_queue.exempt_reason("azed-5", "wordplayOnly outside era"))
check("the ratchet skips a named rule for Azed and counts the rest",
      V._convention_exempt("azed-5", "wordplay.delStraddle") and not V._convention_exempt("azed-5", "wordplay.cdefRepeat")
      and not V._convention_exempt("azed-5", "wordplay.unchecked") and not V._convention_exempt("times-5", "wordplay.delStraddle")
      and not V._convention_exempt("azed-5", "features")
      and V._convention_exempt("x-1", "wordplay.noIndicator", S.of({"id": "azed-1", "preamble": "p"}))
      and not V._convention_exempt("x-1", "wordplay.noIndicator", S.of({"id": "azed-1"})))
check("the old constants are gone", not hasattr(annotation, "LETTER_COUNT_ONLY") and not hasattr(shape_queue, "CONVENTION_SERIES"))
entry = {"clue": {"text": "x", "enumeration": "4,3"}, "solution": "ABCDEFG"}
check("answer_marks: an Azed's letter count stands, a Times answer reads its words",
      annotation.answer_marks(entry, {"id": "azed-1"}) is None and annotation.answer_marks(entry, {"id": "times-1"}) is not None
      and annotation.answer_marks(entry, {"id": "mephisto-1", "date": "2010-01-01"}) is None and annotation.answer_marks(entry, None) is not None)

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
# check_withheld_undefined reads the profile itself: it runs only where the wordplayOnly flag is allowed.
# check_withheld_pointers holds in every source: a "See preamble" light has no clue anywhere.
STRUCTURAL = {"check_no_markup", "check_groups", "check_type", "check_anagram_letters",
              "check_every_clue_is_annotated", "check_preamble", "check_answer_matches_separators",
              "check_withheld_undefined", "check_withheld_pointers"}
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
check("some checks are wrapped in emit (the scan found them)", bool(wrapped))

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
check("authored puzzles are refused wordplayOnly (step 3b): we write every definition",
      len(flag_errors("authored-1", "wordplayOnly")) == 1 and "authored-1" in flag_errors("authored-1", "wordplayOnly")[0])
check("authored puzzles keep definedByPreamble under their own preamble check", flag_errors("authored-1", "definedByPreamble") == [])

# Step 2 (docs 4.3): Times, early eras first ---------------------------------------------------
def times(date):
    return S.of({"id": "times-1", "date": date})


def times_strict(p):
    """No Times band applies: no band but the link-vocabulary one matched, so nothing is relaxed
    and wordplayOnly is refused. (Not `is S.STRICT`: that one is returned only when no band matches.)"""
    # The all-Times link-vocabulary band (a warning, docs 4.7) is not an era band: it never relaxes a flag or a label.
    ids = tuple(i for i in p.ids if i != "times-link-vocabulary")
    return (not p.allows_flag("wordplayOnly") and ids == ()
            and all(r == "link.vocabulary" for r, _ in p.relax))


check("times 1930-1948 allows wordplayOnly", all(times(d).allows_flag("wordplayOnly")
                                                for d in ("1930-01-01", "1945-06-01", "1948-12-31")))
check("times 1949-1959 allow wordplayOnly (printed definitionless clues run to 1959, 12-04 count)",
      all(times(d).allows_flag("wordplayOnly") for d in ("1949-01-01", "1950-01-01", "1955-05-05", "1959-12-31")))
check("times 1960 and later refuse wordplayOnly",
      not any(times(d).allows_flag("wordplayOnly") for d in ("1960-01-01", "1965-01-01", "2010-01-01")))
check("an undated Times puzzle is strict", times_strict(times(None)) and times_strict(S.of({"id": "times-1"})))
check("times before 1930 is strict", times_strict(times("1929-12-31")))
check("no other published series allows wordplayOnly, with or without a preamble (Nation 1947-48, Telegraph 1935 apart)",
      not any(S.of({"id": f"{s}-1", "date": d, "preamble": "x"}).allows_flag("wordplayOnly")
              for s in ("azed", "genius", "listener", "nation", "cryptic", "telegraph", "mephisto", "authored")
              for d in ("1935-01-01", "1947-06-01", "2010-03-07") if (s, d) not in (("nation", "1947-06-01"), ("telegraph", "1935-01-01"))))
check("nation 1943-1948 allows wordplayOnly; Nation 1942, 1949 and later, undated do not",
      all(S.of({"id": "nation-5", "date": d}).allows_flag("wordplayOnly") for d in ("1943-01-02", "1947-11-15", "1948-12-31"))
      and not any(S.of({"id": "nation-5", "date": d}).allows_flag("wordplayOnly")
                  for d in ("1942-12-31", "1949-01-01", "1956-05-05", "2019-01-01", None)))
check("listener 1930 allows wordplayOnly (word-fragment clues, listener-9); 1929, 1931 and later, undated do not",
      S.of({"id": "listener-9", "date": "1930-05-28", "preamble": "(Note.)"}).allows_flag("wordplayOnly")
      and not any(S.of({"id": "listener-9", "date": d}).allows_flag("wordplayOnly")
                  for d in ("1929-12-31", "1931-01-01", "1935-01-01", "1990-01-01", None)))
# A clue whose own print proves it has no definition: its letters, less the closing label, are the answer's.
def clue(text, solution, **more):
    return {"number": 1, "direction": "across", "clue": {"text": text, **more}, "solution": solution}
for text, solution, fodder, label in (
        ("Attunes (anag.)", "TETANUS", "Attunes", "anag."), ("Sea toil anag", "ISOLATE", "Sea toil", "anag"),
        ('"Up tree" (anag.)', "REPUTE", "Up tree", "anag."), ("Oh, rest! (anagram)", "OTHERS", "Oh, rest", "anagram"),
        ("Send ten more (anag., two words)", "TENDERSOMEN", "Send ten more", "anag.")):
    got = S.labelled_anagram(clue(text, solution))
    check(f"labelled anagram: {text}", got is not None and got[0] == fodder and got[2] == label
          and text[got[1]:].startswith(fodder) and text[got[3]:].startswith(label))
for text, solution, why in (
        ("Attunes", "TETANUS", "no label: an &lit, or a signal lost"),
        ("Disease (attunes, anag.)", "TETANUS", "words over: a definition"),
        ("Attunes (anag.), a disease", "TETANUS", "a definition after the label"),
        ("Tetanus (anag.)", "TETANUS", "the answer itself"), ("Attune (anag.)", "TETANUS", "a letter short"),
        ("Attunes (anag.)", None, "no answer")):
    check(f"not a labelled anagram ({why})", S.labelled_anagram(clue(text, solution)) is None)
check("nor is a clue its print damages", S.labelled_anagram(clue("Attunes (anag.)", "TETANUS", damaged=[{"lost": 1}])) is None)
BARE, DEFINED = clue("Attunes (anag.)", "TETANUS"), clue("Attunes (anag.) disease", "TETANUS")
def flag_at(series, date, entry=None):
    return S.of({"id": f"{series}-1", "date": date}).allows_flag("wordplayOnly", entry)
FULL = [("telegraph", "1930-01-01", "1946-12-31"), ("sundaytimes", "1930-01-01", "1946-12-31"), ("nation", "1943-01-01", "1948-12-31")]
LABELLED = [("telegraph", "1947-01-01", "1957-12-31"), ("sundaytimes", "1947-01-01", "1961-12-31"),
            ("sundaytel", "1965-01-01", "1972-12-31"), ("listener", "1947-01-01", "1954-12-31"), ("times", "1960-01-01", "1963-12-31")]
check("papers at 1% of clues allow it on any clue", all(flag_at(s, d) and flag_at(s, d, DEFINED) for s, *ds in FULL for d in ds))
check("papers under 1% allow it on a proven clue alone", all(flag_at(s, d, BARE) and not flag_at(s, d) and not flag_at(s, d, DEFINED)
                                                             for s, *ds in LABELLED for d in ds))
check("a proven clue is refused outside every band", not any(flag_at(s, d, BARE) for s, d in (
    ("telegraph", "1958-01-01"), ("sundaytimes", "1962-01-01"), ("sundaytel", "1973-01-01"), ("listener", "1955-01-01"),
    ("times", "1964-01-01"), ("cryptic", "2010-01-01"), ("book", "1970-01-01"), ("authored", "2026-01-01"))))
check("indicator.label is allowed for Times to the end of 1959 only (the narrow cut-off, docs 5 Q1)",
      times("1930-01-01").level("indicator.label") == "allow" and times("1959-12-31").level("indicator.label") == "allow"
      and times("1960-01-01").level("indicator.label") == "error" and times("1962-06-01").level("indicator.label") == "error")
check("indicator.label stays strict outside the Times and undated",
      S.of({"id": "azed-1", "date": "1950-01-01"}).level("indicator.label") == "error" and times(None).level("indicator.label") == "error")
check("definition.required is never relaxed: the narrow option (docs 5 Q2), the flag is the only way out",
      all(times(d).level("definition.required") == "error" for d in ("1930-01-01", "1948-12-31", "1955-01-01")))
# The labels come from the data: every labelled band that matches reaches the view, in the data's own words.
def band_labels(date):
    return {b["label"] for b in BANDS if b["id"] in times(date).ids and b.get("label")}
check("the Times profile labels reach the view",
      set(times("1940-01-01").labels) == band_labels("1940-01-01") != set()
      and set(times("1955-01-01").labels) == band_labels("1955-01-01") != set())

# A refused flag is an error naming the profile; a clue queued "wordplayOnly outside era" is a warning only.
def refusal(pid, date, queued):
    ann = {"type": "anagram", "answer": "X", "blocks": [{"x": 1}], "wordplayOnly": True}
    puzzle = {"id": pid, "series": pid.split("-")[0], "date": date, "entries": [{"number": 1, "direction": "across", "clue": {"text": "Foo bar"},
              "solution": "XX", "annotation": ann}]}
    import shape_queue
    real = shape_queue.rows
    shape_queue.rows = lambda: [{"id": f"{pid}#1a", "reason": "wordplayOnly outside era"}] if queued else []
    try:
        errs, warns = V._validate_puzzle(puzzle, schema=False)[1:3]
    finally:
        shape_queue.rows = real
    return [m for m in errs if "not allowed for" in m], [m for m in warns if "not allowed for" in m]


e, w = refusal("times-5", "1965-04-01", False)
check("a 1965 Times clue with wordplayOnly fails with the profile-named message",
      len(e) == 1 and not w and e[0].startswith("1A: wordplayOnly is not allowed for times-5 ("))
check("and it costs the clue, never the puzzle: withheld, not --withdraw",
      e[0].endswith(S.NO_DEFINITION_WAYS_OUT["wordplayOnly"]) and "withheld" in e[0] and "--withdraw" not in e[0])
e, w = refusal("azed-5", "2010-03-07", False)
check("a 2010 Azed clue with wordplayOnly fails with the profile-named message",
      len(e) == 1 and e[0].startswith("1A: wordplayOnly is not allowed for azed-5 ("))
e, w = refusal("times-5", "1945-04-01", False)
check("a 1945 Times clue with wordplayOnly raises no refusal", e == [] and w == [])
e, w = refusal("times-5", "1965-04-01", True)
check("a refused flag on a queued clue is a warning, not an error", e == [] and len(w) == 1)

# Step 4 (docs 4.7): the authored-only gates reach published puzzles ----------------------------
check("link.vocabulary is an error for every source (published clues go through the linkVocab shape rule)",
      times("1990-01-01").level("link.vocabulary") == "error" and S.of({"id": "azed-1"}).level("link.vocabulary") == "error")
# Unsignalled anagrams: the Sunday Times span, and the prompt naming exactly the profiles' sources and years.
def unsignalled(series, date):
    return S.of({"id": f"{series}-1", "date": date}).level("anagram.unsignalled")


check("Sunday Times 1948-1959 may file an unsignalled anagram",
      [unsignalled("sundaytimes", d) for d in ("1948-01-01", "1952-11-09", "1959-12-31")] == ["allow"] * 3)
check("Sunday Times just outside the span is refused",
      [unsignalled("sundaytimes", d) for d in ("1947-12-31", "1960-01-01")] == ["error"] * 2)
spans = [b["label"] for b in BANDS if "anagram.unsignalled" in (b.get("relax") or {})]
check("each allowing band's label gives its own years", all(
    b["label"].endswith(f"{b['from'][:4]}-{b['to'][:4]}") for b in BANDS if b["label"] in spans))
grammar = " ".join(line.strip() for line in build_annotate_prompt.grammar())
check("the prompt's grammar names exactly the profiles' sources and years",
      f"({S.unsignalled_spans()})," in grammar and sorted(S.unsignalled_spans().split("; ")) == sorted(spans))
check("annotate_prompt.md carries that grammar",
      "\n".join(build_annotate_prompt.grammar()) in build_annotate_prompt.PROMPT.read_text(encoding="utf-8"))

check("the anagram adjacency rules are shape rules no source relaxes",
      all(S.of({"id": f"{s}-1", "date": "2000-01-01", "preamble": "x"}).level(r) == "error"
          for s in ("times", "azed", "genius", "listener", "mephisto", "cryptic", "telegraph")
          for r in ("shape.anaApart", "shape.anaIndInFodder")))


# A link word filed as the anagram indicator is refused where the anagram may go unsignalled.
def bare_signal(texts, series="sundaytimes", date="1954-11-07", pid="sundaytimes-1", fodder=None):
    ann = {"wordplay": {"op": "anagram", "indicators": [{"text": t} for t in texts],
                        "parts": [fodder or {"words": "Conifers"}]}}
    errors, warnings = [], []
    V.check_bare_signal_where_unsignalled(S.of({"id": pid, "date": date}), pid, "16D", ann, errors, warnings)
    return errors


check("a bare function word cannot signal an anagram",
      all(bare_signal([t]) for t in ("in", "As", "use", "for", "in this", "there's")))
check("a real indicator, alone or beside a link word, is not refused",
      not any(bare_signal(t) for t in (["out"], ["about"], ["upset"], ["makes"], ["in a", "way"], ["might", "be"], ["in a mess"])))
check("the refusal covers only the sources that may file an unsignalled anagram",
      not bare_signal(["in"], date="1985-01-01"))
# Listener 1198's "Style from school": the clue does not print ETON, so the anagram cannot be filed as unsignalled.
LISTENER_1953 = {"date": "1953-04-16", "pid": "listener-1198"}
check("a link word is the signal of an anagram of a word the clue does not print",
      not bare_signal(["from"], fodder={"words": "school", "gives": "ETON"}, **LISTENER_1953))
check("... and is refused where the clue prints the letters, `gives` repeating them or not",
      all(bare_signal(["from"], fodder=f, **LISTENER_1953) for f in (
          {"words": "note"}, {"words": "note", "gives": "NOTE"}, {"words": "the orc's", "gives": "THEORC"})))


def gate_run(pid, rule_fn, queued_reason=None, links=None):
    """errors and warnings a published or authored puzzle files when `rule_fn` (a stubbed check) fails."""
    ann = {"type": "anagram", "answer": "X", "blocks": [{"x": 1}]}
    if links:
        ann["linkWords"] = links
    puzzle = {"id": pid, "series": pid.split("-")[0], "date": "2005-01-01", "entries": [{"number": 1, "direction": "across",
              "clue": {"text": "Foo bar"}, "solution": "XX", "annotation": ann}]}
    import shape_queue as sq
    real_rows, real_fn = sq.rows, getattr(V, rule_fn, None)
    sq.rows = lambda: [{"id": f"{pid}#1a", "reason": queued_reason}] if queued_reason else []
    if rule_fn != "check_link_words_are_equivalences":
        setattr(V, rule_fn, lambda tag, ann, clue, errors, *a: errors.append(f"{tag}: STUB {rule_fn}"))
    try:
        errs, warns = V._validate_puzzle(puzzle, schema=False)[1:3]
    finally:
        sq.rows = real_rows
        setattr(V, rule_fn, real_fn)
    return [m for m in errs if "STUB" in m or "not a link word" in m], [m for m in warns if "STUB" in m or "not a link word" in m]


import validate_annotations as VA
split = {"op": "anagram", "indicators": [{"text": "treated with", "at": 10}], "parts": [
    {"words": "A cut vein", "at": 0}, {"words": "oil", "at": 23}]}
clue = "A cut vein treated with oil"
check("ana_apart: a fodder split round its indicator is touching", VA.ana_apart(split, {}, clue) == "")
gap = {"op": "anagram", "indicators": [{"text": "mixed", "at": 0}], "parts": [{"words": "oil", "at": 17}]}
check("ana_apart: a content word in the gap is a hit", "'mixed': lovely" in VA.ana_apart(gap, {}, "mixed lovely and oil"))
inside = {"op": "anagram", "indicators": [{"text": "spin", "at": 8}], "parts": [{"words": "paid to spin", "at": 0}]}
check("ana_ind_in_fodder: an indicator inside a leaf is a hit; one between two leaves is not",
      VA.ana_ind_in_fodder(inside) != "" and VA.ana_ind_in_fodder(split) == "")

e, w = gate_run("times-7", "check_link_words_are_equivalences", links=["lives on"])
check("link.vocabulary: a published clue is not run through the authored check (the shape rule linkVocab counts it)", not e and not w)
e, w = gate_run("authored-7", "check_link_words_are_equivalences", links=["lives on"])
check("link.vocabulary: an authored clue still errors", len(e) == 1 and not w)
import validate_annotations as VA2
def _links(words, clue):
    tree = {"op": "anagram", "indicators": [], "parts": [{"words": "oil", "at": clue.index("oil")}]}
    return VA2.link_vocab_misuse(tree, {"definitions": []}, clue)


# 12-03 re-survey filters (70 sampled hits, 26 false): see validate_shape_warn.link_vocab_misuse
def _link_of(clue, link_at, tree=None):
    t = tree if tree is not None else {"op": "anagram", "indicators": [], "parts": [{"words": "oil", "at": clue.index("oil")}]}
    return VA2.link_vocab_misuse(t, {"definitions": []}, clue)


check("linkVocab: contractions of vocabulary words, cross-reference pointers, glued words and stubs are no misuse",
      _link_of("who'd oil", 0) == "" and _link_of("wasn't oil", 0) == "" and _link_of("you'll oil", 0) == ""
      and _link_of("fora oil", 0) == "" and _link_of("ly oil", 0) == "" and _link_of("& 23dn oil", 0) == ""
      and _link_of("8, two words, apostrophe oil", 0) == "" and _link_of("albeit oil", 0) == "")
check("linkVocab: a clue with no wordplay tree is not a link-word fault",
      VA2.link_vocab_misuse(None, {"definitions": [{"text": "x", "at": 0}]}, "x tree oil") == "")
check("linkVocab: a lowercase content word still is one",
      "tree" in _link_of("tree oil", 0) and "arrange" in _link_of("arrange oil", 0))
removed = {"op": "anagram", "indicators": [{"text": "arranged", "at": 32}], "parts": [{"op": "deletion", "indicators": [
    {"text": "not", "at": 12}], "parts": [{"words": "Researcher", "at": 0}, {"gives": "RC"}]}]}
check("ana_apart: the words a deletion removes (a letters-only leaf) are the fodder's, not a gap",
      VA.ana_apart(removed, {}, "Researcher, not Roman Catholic, arranged run through") == "")
# genius-278 5d: the preamble's redundant word ("horse") stands between the indicator and its fodder
enth = {"op": "anagram", "indicators": [{"text": "Broken", "at": 0}], "parts": [{"words": "has minutes", "at": 13}]}
enth_clue = "Broken horse has minutes to find spirit"
enth_ann = {"definitions": [{"text": "spirit", "at": 33}]}
check("ana_apart: a word the preamble removes is no gap word (genius-278 5d)",
      VA.ana_apart(enth, dict(enth_ann, removedWord="horse"), enth_clue) == "")
check("ana_apart: the same word with no removedWord is still a gap word", "'Broken': horse" in VA.ana_apart(enth, enth_ann, enth_clue))
check("ana_apart: a removedWord does not excuse another content word in the gap",
      "'Broken': horse" in VA.ana_apart(enth, dict(enth_ann, removedWord="minutes"), enth_clue))
check("ana_apart: removedWord blanks only its own word",
      "'mixed': lovely" in VA.ana_apart(gap, {"removedWord": "and"}, "mixed lovely and oil"))
check("linkVocab: names and verb forms are no misuse; a lowercase noun is",
      _links(0, "Hamlet oil") == "" and _links(0, "writes oil") == "" and _links(0, "seeking oil") == ""
      and "tree" in _links(0, "is a tree oil") and _links(0, "is oil") == "")


def under_authored_if(fn_name):
    """True when the emit call of `fn_name` sits inside an `if authored:` block of _validate_puzzle."""
    for node in ast.walk(fn):
        if isinstance(node, ast.If) and isinstance(node.test, ast.Name) and node.test.id == "authored":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "emit" and len(sub.args) > 4 \
                        and isinstance(sub.args[4], ast.Name) and sub.args[4].id == fn_name:
                    return True
    return False


check("reversalDirection stays authored-only (25 of 2,087 published reversals fail it)", under_authored_if("check_reversal_direction"))
check("mephisto's letter-count exemption ends in April 2017; azed and listener keep it",
      S.of({"id": "mephisto-1", "date": "2010-01-01"}).level("enumeration.words") == "off"
      and S.of({"id": "mephisto-1", "date": "2017-05-07"}).level("enumeration.words") == "error"
      and S.of({"id": "mephisto-1"}).level("enumeration.words") == "error"
      and S.of({"id": "azed-1", "date": "2024-01-01"}).level("enumeration.words") == "off"
      and S.of({"id": "listener-1"}).level("enumeration.words") == "off")

raise SystemExit(1 if fails else 0)
