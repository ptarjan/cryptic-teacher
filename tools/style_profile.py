#!/usr/bin/env python3
"""Which conventions a source keeps, by series and era: docs/STYLE_PROFILES.md.

Strict is the default and has no escape hatches. A band in tools/data/style_profiles.json
loosens NAMED rules for one source and date range, and cites its evidence. `of(puzzle)`
merges every band that matches the puzzle into a Profile; no match is STRICT. Authored
puzzles are always STRICT (a profile never touches ours).

    style = style_profile.of(puzzle)
    style.level("enumeration.words")   # "error" unless a band relaxed it: "warn" | "off" | "allow"
    style.allows_flag("wordplayOnly")  # may this source's clues carry the per-clue flag
    style.allows_flag("wordplayOnly", entry)  # or, where only its labelled anagrams may, may this clue

`emit` is the sink wrapper `validate_annotations._validate_puzzle` calls every check through:
it runs the check against scratch lists and routes what it filed by the rule's level, so a
band can lower a rule without touching the check or its message.

Step 1 of the rollout (no behaviour change): the bands reproduce exactly the ad-hoc
exceptions the code had (annotation.LETTER_COUNT_ONLY, shape_queue.CONVENTION_SERIES, the
flags every series may use). tests/test_style_profile.py proves it.
"""
import datetime
import functools
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import series as series_meta

DATA = Path(__file__).resolve().parent / "data" / "style_profiles.json"

#: What the run's view of a puzzle says where its profile relaxes anagram.unsignalled.
UNSIGNALLED_VIEW = ("this source's setters printed some whole-answer anagrams with no signal word: where a clue "
                    "truly has none, file the bare ana() with its note (the grammar, at 'Every op but +')")

#: The same where it relaxes homophone.unsignalled.
UNSIGNALLED_SOUND_VIEW = ("this source's setters printed some whole-answer homophones with no signal word: where a "
                          "clue truly has none, file the bare sound() with its note (the grammar, at 'Every op but +')")

#: Per-clue flags a profile may allow or refuse (a subset of annotation.MODEL_PASS). definedByPreamble is
#: none of them: the puzzle's own preamble allows it, clue by clue (preamble_grants).
CLUE_FLAGS = ("wordplayOnly",)

#: What a clue may be instead, where the profile refuses the flag. The refusal prints it, and the run's
#: view of the puzzle says it before the run writes a clue (annotate_check.write_view `flagsRefused`).
NO_DEFINITION_WAYS_OUT = {
    "wordplayOnly": ('every clue needs a `def`. The word at one end may be the definition, read as a piece; the '
                     'whole clue, if read straight it describes the answer, is `def` with `"andLit": true`; a '
                     'printed clue with no defining word is {"withheld": "<the clue, and that no word defines it>"}'),
}

#: The label an old paper prints after a bare anagram, "(anag.)" / "anagram", and any count of words with or after it.
ANAGRAM_LABEL = re.compile(r"\banag(?:ram)?s?\b", re.IGNORECASE)
AFTER_LABEL = re.compile(r"(?:(?:two|three|four|five|six|\d+)\s*words?|hyphen(?:ated)?|[\W\d_])*", re.IGNORECASE)


def _letters(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text or "").lower() if c.isalpha())


def labelled_anagram(entry):
    """(the fodder as printed, where it starts, the label as printed, where it starts) of a clue whose own print
    proves it has no definition: less the closing "(anag.)" label its letters are the answer's, every one ("Attunes
    (anag.)" TETANUS), so no word is left to define it. None for any other: letters over or short, no label (it may be
    an &lit, or have lost its signal), fodder that is the answer itself, or a clue marked as damaged in print."""
    clue = entry.get("clue") or {}
    text = clue.get("text") or ""
    labels = list(ANAGRAM_LABEL.finditer(text))
    if not labels or clue.get("damaged") or not AFTER_LABEL.fullmatch(text, labels[-1].end()):
        return None
    before, answer = text[:labels[-1].start()], _letters(entry.get("solution"))
    letters = _letters(before)
    if not answer or letters == answer or sorted(letters) != sorted(answer):
        return None
    said = re.search(r"\w.*\w|\w", before, re.DOTALL)
    end = labels[-1].end() + text[labels[-1].end():].startswith(".")
    return said[0], said.start(), text[labels[-1].start():end], labels[-1].start()


#: Severity order: a stricter level wins when two bands name one rule.
_ORDER = {"error": 0, "warn": 1, "allow": 2, "off": 3}
LEVELS = tuple(_ORDER)

#: Rules a band may relax. `shape.<field>` ids (one per validate_annotations.BACKLOG_MARKERS
#: `wordplay.<field>`) and the `shape.*` family wildcard are accepted too (see known_rule).
#: The structural checks (answer matches the grid, quotes are in the clue, every clue is
#: annotated, type names) are never here: a profile cannot relax them.
RULES = frozenset("""
definition.required indicator.required indicator.documented
indicator.straddle indicator.reversalDirection indicator.label
anagram.fodderFromClue anagram.unsignalled homophone.unsignalled link.vocabulary link.clear link.notAnOrder coverage.allWordsClaimed
enumeration.words andlit.flagged puzzle.cdefCap answer.doubted house.noTwoEndLetters
explanation.definitionFit explanation.walkthrough explanation.blockNotes explanation.partOfSpeech
explanation.features explanation.surface authored.surface authored.twoPieces authored.puns
blocks.account blocks.note blog.compare
""".split())


def known_rule(rule, shape_fields=None):
    """Is `rule` an id the registry knows. `shape_fields` is the set of `<field>` names from
    BACKLOG_MARKERS (a test passes it; the reader does not import the validator)."""
    if rule in RULES or rule == "shape.*":
        return True
    fam, _, name = rule.partition(".")
    return fam == "shape" and shape_fields is not None and name in shape_fields


@dataclass(frozen=True)
class Profile:
    ids: tuple = ()                 # bands that matched; () = strict
    relax: tuple = ()               # ((rule id, level), ...)
    flags: frozenset = frozenset()  # per-clue flags this source may use
    labelled: frozenset = frozenset()   # per-clue flags only this source's labelled_anagram clues may use
    describe: tuple = ()
    labels: tuple = ()

    def level(self, rule):
        """"error" unless a band relaxed `rule` (or its `family.*` wildcard)."""
        got = dict(self.relax)
        if rule in got:
            return got[rule]
        fam = rule.partition(".")[0]
        return got.get(fam + ".*", "error")

    def allows_flag(self, flag, entry=None):
        """May this source's clues carry `flag`; with `entry`, may that clue (a `labelledFlags` band allows it only
        where the print proves the clue has no definition)."""
        return flag in self.flags or (flag in self.labelled and entry is not None and labelled_anagram(entry) is not None)

    @property
    def strict(self):
        return not self.ids


STRICT = Profile()


@functools.lru_cache(maxsize=1)
def bands():
    return tuple(json.loads(DATA.read_text(encoding="utf-8"))["profiles"])


@functools.lru_cache(maxsize=None)
def _series_hash(series):
    mine = [b for b in bands() if b.get("series", "*") == "*" or series in b["series"]]
    return hashlib.sha1(json.dumps(mine, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def series_hash(pid):
    """A hash of the bands that can match a puzzle of id `pid`: those naming its
    series, and those naming none ("series": "*", or no `series`), exactly the
    bands _matches() lets through on the series alone. A row cached over a
    puzzle carries this in its deps, with style_profile.bands left out of the
    row's code key (row_cache.STYLE), so an edit to a Times band makes the
    Times rows again and no other series'. Every band is selected by series
    alone here: the date, weekday and preamble tests inside _matches() only narrow a
    band that already matched."""
    return _series_hash(series_of_id(pid))


def _day(date):
    """The ISO day of a puzzle's `date`, or None when it has none we can place."""
    return date if isinstance(date, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else None


#: `when.weekday` names, indexed as datetime.date.weekday() counts (never strftime: that follows the locale).
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _weekday(date):
    """The weekday name of an ISO day, or None when there is none."""
    try:
        return WEEKDAYS[datetime.date.fromisoformat(date).weekday()]
    except (TypeError, ValueError):
        return None


def _matches(band, series, date, preamble):
    want = band.get("series", "*")
    if want != "*" and series not in want:
        return False
    lo, hi = band.get("from"), band.get("to")
    if lo or hi:
        if date is None or (lo and date < lo) or (hi and date > hi):
            return False          # a dated band never matches an undated puzzle
    when = band.get("when") or {}
    if "preamble" in when and bool(when["preamble"]) != bool(preamble):
        return False
    if "weekday" in when and _weekday(date) != when["weekday"]:
        return False          # nor does a weekday band
    return True


@functools.lru_cache(maxsize=4096)
def resolve(series, date, preamble):
    """The merged Profile for (series, ISO date or None, has a preamble/themeClue)."""
    if series == "authored":
        return STRICT
    hit = [b for b in bands() if _matches(b, series, date, preamble)]
    if not hit:
        return STRICT
    relax = {}
    for b in hit:
        for rule, spec in (b.get("relax") or {}).items():
            lvl = spec["level"]
            if rule not in relax or _ORDER[lvl] < _ORDER[relax[rule]]:
                relax[rule] = lvl
    flags = frozenset(f for b in hit for f in b.get("flags") or ())
    return Profile(ids=tuple(b["id"] for b in hit), relax=tuple(sorted(relax.items())), flags=flags,
                   labelled=frozenset(f for b in hit for f in b.get("labelledFlags") or ()),
                   describe=tuple(d for b in hit for d in ([b["describe"]] if b.get("describe") else [])),
                   labels=tuple(b["label"] for b in hit if b.get("label")))


def unsignalled_spans(rule="anagram.unsignalled"):
    """The sources and years whose setters printed anagrams (homophones, for `rule` homophone.unsignalled) with no
    signal, as the annotate prompt names them: the labels of the bands that relax `rule`."""
    return "; ".join(b["label"] for b in sorted(bands(), key=lambda b: (b.get("series"), b.get("from") or ""))
                     if rule in (b.get("relax") or {}))


def series_of_id(pid):
    """The series an id names ("azed-1734" -> "azed"); "" for anything else."""
    s = str(pid or "")
    return s.rsplit("-", 1)[0] if "-" in s else ""


def of(puzzle):
    """The profile for a puzzle (file, view or fetcher's dict): its series, ISO `date`, and
    whether it prints a preamble (or names a themeClue)."""
    puzzle = puzzle or {}
    series = puzzle.get("series") or series_of_id(puzzle.get("id"))
    return resolve(series, _day(puzzle.get("date")), bool(puzzle.get("preamble") or puzzle.get("themeClue")))


def of_id(pid):
    """The profile for a puzzle id, for callers that hold only the id (shape_queue). Reads the
    file only when a band for the series needs a date or a preamble to decide."""
    series = series_of_id(pid)
    if series == "authored":
        return STRICT
    need = [b for b in bands() if b.get("relax") and (b.get("from") or b.get("to") or b.get("when"))
            and (b.get("series", "*") == "*" or series in b["series"])]
    if not need:
        return resolve(series, None, False)
    import puzzle_paths
    path = puzzle_paths.find_listed(pid)
    if not path:
        return resolve(series, None, False)
    return of(json.loads(Path(path).read_text(encoding="utf-8")))


def source(puzzle):
    """A name for the message a refusal prints: "azed-1734 (strict profile)"."""
    st = of(puzzle)
    return f"{(puzzle or {}).get('id')} ({'strict profile' if st.strict else ', '.join(st.labels or st.ids)})"


def emit(style, rule, errors, warnings, check, *args, **kw):
    """Run `check(*args, **kw)` against scratch lists and file what it produced by the profile's
    level for `rule`: error -> errors, warn -> warnings, off/allow -> dropped. Wherever an
    argument is the real `errors` or `warnings` list, the check gets the scratch one, so the
    check and its messages are unchanged. Order is kept: each call appends in the order it filed."""
    scratch_e, scratch_w = [], []
    args = tuple(scratch_e if a is errors else scratch_w if a is warnings else a for a in args)
    kw = {k: scratch_e if v is errors else scratch_w if v is warnings else v for k, v in kw.items()}
    got = check(*args, **kw)
    lvl = style.level(rule)
    if lvl == "error":
        errors.extend(scratch_e)
        warnings.extend(scratch_w)
    elif lvl == "warn":
        warnings.extend(scratch_e)
        warnings.extend(scratch_w)
    return got
