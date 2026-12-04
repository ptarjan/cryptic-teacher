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
check("definedByPreamble: only the four preamble series, and only with a preamble (step 3a)",
      all(S.of({"id": f"{s}-1", "preamble": "x"}).allows_flag("definedByPreamble") for s in ("azed", "genius", "listener", "mephisto"))
      and not any(S.of({"id": f"{s}-1"}).allows_flag("definedByPreamble") for s in ("azed", "genius", "listener", "mephisto"))
      and not any(S.of({"id": f"{s}-1", "preamble": "x"}).allows_flag("definedByPreamble")
                  for s in ("times", "cryptic", "telegraph", "ftcryptic", "independent", "nation", "guardian", "authored")))
NODEF = "The Across solutions are thematic; their clues lack thematic definitions."
check("definedByPreamble: any series whose preamble says clues lack a definition, none without (12-03)",
      all(S.of({"id": f"{s}-1", "preamble": NODEF}).allows_flag("definedByPreamble") for s in ("ftcryptic", "cyclops", "guardian"))
      and not S.of({"id": "guardian-1"}).allows_flag("definedByPreamble")
      and S.preamble_lacks_definitions("One clue, lacking a definition, leads to the name")
      and not S.preamble_lacks_definitions("Clues have the usual definitions; two answers are thematic"))
PARTIAL = ("Asterisked solutions are of a kind and their clues may be partial",          # cryptic-24252
           "Six lengthy across solutions are 17 11s and their clues are partial.",       # cryptic-24267
           "Solutions to all partial and some complete clues are members (in some cases partial) of a single body of work.",
           "Solutions to the three starred clues are literally identical and not further defined",
           "Four down solutions are partially clued and connected with a comma.",        # cryptic-23933
           "Twelve solutions are cloth hats and may be partially clued.",                # cryptic-24219
           "3 2 1 22 9 7 (whose clues may be partial) begins a limerick",                # cryptic-23813
           "Some solutions are followers of 24 21 and may not be fully clued",
           "These are otherwise undefined.", "If it's 15, it's not defined",
           "Thirteen solutions are of a kind and their clues are incomplete.",
           "Seven solutions, not defined, are linked in this 50th anniversary puzzle",    # cryptic-27944
           "Solutions to 1, 2 and 6 are (perhaps apocryphally) 7 of a kind. None of the four is further defined.",
           "Four related solutions are undefined.", "Names of a distinguished family have only partial clues",
           "Clues to these may be partial.",
           "Four solutions share the same definition and four other clues share another definition, "
           "neither forming part of the clues involved.",                                 # cryptic-26328
           "Four solutions share the same definition and another four also share a definition, "
           "neither of them forming any part of the eight clues involved.",               # cryptic-25328
           "Each across clue is broadly thematic and may not include a definition of the solution.",
           "Eight solutions are individuals of a kind, not further defined in their clues",
           "The solutions may not be defined or clued directly.")
check("preamble wordings for partial / not further defined clues count as lacking a definition (12-03)",
      all(S.preamble_lacks_definitions(p) for p in PARTIAL)
      and not S.preamble_lacks_definitions("One word is commonly associated with each of the across solutions, "
                                           "but is not defined in the clues")
      and not S.preamble_lacks_definitions("All solutions are wholly or partly 8, which is unclued")
      and not S.preamble_lacks_definitions("Each clue has a definition; the answers are not further changed")
      and not S.preamble_lacks_definitions("Two definitions are not part of the clues, which are all cryptic")
      and not S.preamble_lacks_definitions("The theme word is not defined; the answers have the usual definitions")
      and not S.preamble_lacks_definitions("Clues contain a partial anagram of the answer"))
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
check("times 1949 and later refuse wordplayOnly (the band is the narrow 1930-1948)",
      not any(times(d).allows_flag("wordplayOnly") for d in ("1949-01-01", "1950-01-01", "1955-05-05", "1960-01-01", "2010-01-01")))
check("an undated Times puzzle is strict", times_strict(times(None)) and times_strict(S.of({"id": "times-1"})))
check("times before 1930 is strict", times_strict(times("1929-12-31")))
check("no other published series allows wordplayOnly, with or without a preamble (Nation 1947-48 apart)",
      not any(S.of({"id": f"{s}-1", "date": d, "preamble": "x"}).allows_flag("wordplayOnly")
              for s in ("azed", "genius", "listener", "nation", "cryptic", "telegraph", "mephisto", "authored")
              for d in ("1935-01-01", "1947-06-01", "2010-03-07") if not (s == "nation" and d == "1947-06-01")))
check("nation 1947-1948 allows wordplayOnly; Nation 1946, 1949 and later, undated do not",
      all(S.of({"id": "nation-5", "date": d}).allows_flag("wordplayOnly") for d in ("1947-11-15", "1948-12-31"))
      and not any(S.of({"id": "nation-5", "date": d}).allows_flag("wordplayOnly")
                  for d in ("1946-12-31", "1949-01-01", "1956-05-05", "2019-01-01", None)))
check("no Times puzzle of any era may use definedByPreamble, even with a preamble",
      not any(S.of({"id": "times-1", "date": d, "preamble": "x"}).allows_flag("definedByPreamble") for d in ("1940-01-01", "1955-01-01", "2010-01-01")))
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


e, w = refusal("times-5", "1955-04-01", False)
check("a 1955 Times clue with wordplayOnly fails with the profile-named message",
      len(e) == 1 and not w and e[0].startswith("1A: wordplayOnly is not allowed for times-5 (") and "Times 1930-1959" in e[0])
e, w = refusal("azed-5", "2010-03-07", False)
check("a 2010 Azed clue with wordplayOnly fails with the profile-named message",
      len(e) == 1 and e[0].startswith("1A: wordplayOnly is not allowed for azed-5 ("))
e, w = refusal("times-5", "1945-04-01", False)
check("a 1945 Times clue with wordplayOnly raises no refusal", e == [] and w == [])
e, w = refusal("times-5", "1955-04-01", True)
check("a refused flag on a queued clue is a warning, not an error", e == [] and len(w) == 1)

# Step 4 (docs 4.7): the authored-only gates reach published puzzles ----------------------------
check("link.vocabulary is an error for every source (published clues go through the linkVocab shape rule)",
      times("1990-01-01").level("link.vocabulary") == "error" and S.of({"id": "azed-1"}).level("link.vocabulary") == "error")
check("the anagram adjacency rules are shape rules no source relaxes",
      all(S.of({"id": f"{s}-1", "date": "2000-01-01", "preamble": "x"}).level(r) == "error"
          for s in ("times", "azed", "genius", "listener", "mephisto", "cryptic", "telegraph")
          for r in ("shape.anaApart", "shape.anaIndInFodder")))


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
# Causing verbs (clue_joints.json causingVerbs, from WordNet): a link word only between the wordplay and a definition after it
import validate_link as VL
check("causingVerbs: induce, engender, evince, furnish are in; filch, steal, merit, prefer, satisfy are not",
      {"induce", "engender", "evince", "furnish"} <= VL.causing_verbs()
      and not ({"filch", "steal", "merit", "prefer", "satisfy"} & VL.causing_verbs()))
check("causingVerbs: a measured indicator (raise, move, return) is not one", not ({"raise", "move", "return"} & VL.causing_verbs()))
shrink = {"op": "charade", "parts": [{"words": "Doctor", "at": 0, "gives": "SHRINK"}, {"words": "time", "at": 13, "gives": "AGE"}]}
check("linkVocab: 'to induce' between the wordplay and its definition passes (ftcryptic-15300 11a)",
      VA2.link_vocab_misuse(shrink, {"definitions": [{"text": "contraction", "at": 28}]}, "Doctor takes time to induce contraction") == "")
sure = {"op": "anagram", "indicators": [{"text": "unlikely", "at": 12}], "parts": [{"words": "A Sun scare", "at": 0}]}
check("linkVocab: 'to engender' passes after an anagram (toughie-861 7d)",
      VA2.link_vocab_misuse(sure, {"definitions": [{"text": "feeling of confidence", "at": 33}]},
                            "A Sun scare unlikely to engender feeling of confidence") == "")
check("linkVocab: the same sentence with a verb outside the list is still a fault",
      "filch" in VA2.link_vocab_misuse(shrink, {"definitions": [{"text": "contraction", "at": 27}]}, "Doctor takes time to filch contraction"))
banger = {"op": "charade", "parts": [{"words": "British", "at": 22, "gives": "B"}, {"words": "ire", "at": 30, "gives": "ANGER"}]}
check("linkVocab: a causing verb with the definition first stays refused (toughie-2767 22d)",
      "provoke" in VA2.link_vocab_misuse(banger, {"definitions": [{"text": "Sausage", "at": 0}]}, "Sausage could provoke British ire"))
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

# cryptic-21772: the preamble opens "1 5: thus did 12 16 ..." and so defines entries 1 and 5 only.
P21772 = "1 5: thus did 12 16, in his 4 18 6, link 22 down and 24 down of a 2 to the 9 21."
check("a preamble that opens by naming an entry defines it",
      S.preamble_defines_entry(P21772, 1) and S.preamble_defines_entry(P21772, 5))
check("...and no other entry",
      not S.preamble_defines_entry(P21772, 12) and not S.preamble_defines_entry(P21772, 2)
      and not S.preamble_defines_entry(P21772, 22))
check("a number inside the text, a bare colon or a short remark does not define",
      not S.preamble_defines_entry("Solve 1 5: thus did Einstein link energy and mass", 1)
      and not S.preamble_defines_entry("1: ok", 1)
      and not S.preamble_defines_entry(None, 1))
def _flag_errors(number):
    ann = {"definedByPreamble": True}
    puzzle = {"id": "cryptic-1", "series": "cryptic", "preamble": P21772,
              "entries": [{"number": number, "direction": "down",
                           "clue": {"text": "Version of Sequel A", "enumeration": "5"},
                           "solution": "ABCDE", "annotation": ann}]}
    return [e for e in V.validate_puzzle(puzzle)[1] if "not allowed for" in e]


check("strict source: definedByPreamble stays refused on an entry the preamble does not name",
      bool(_flag_errors(2)))
check("strict source: definedByPreamble allowed on an entry the preamble opens with",
      not _flag_errors(1))

raise SystemExit(1 if fails else 0)
