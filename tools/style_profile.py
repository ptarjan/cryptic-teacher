#!/usr/bin/env python3
"""Which conventions a source keeps, by series and era: docs/STYLE_PROFILES.md.

Strict is the default and has no escape hatches. A band in tools/data/style_profiles.json
loosens NAMED rules for one source and date range, and cites its evidence. `of(puzzle)`
merges every band that matches the puzzle into a Profile; no match is STRICT. Authored
puzzles are always STRICT (a profile never touches ours).

    style = style_profile.of(puzzle)
    style.level("enumeration.words")   # "error" unless a band relaxed it: "warn" | "off" | "allow"
    style.allows_flag("wordplayOnly")  # may this source's clues carry the per-clue flag

`emit` is the sink wrapper `validate_annotations._validate_puzzle` calls every check through:
it runs the check against scratch lists and routes what it filed by the rule's level, so a
band can lower a rule without touching the check or its message.

Step 1 of the rollout (no behaviour change): the bands reproduce exactly the ad-hoc
exceptions the code had (annotation.LETTER_COUNT_ONLY, shape_queue.CONVENTION_SERIES, the
flags every series may use). tests/test_style_profile.py proves it.
"""
import functools
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import series as series_meta

DATA = Path(__file__).resolve().parent / "data" / "style_profiles.json"

#: Per-clue flags a profile may allow or refuse (a subset of annotation.MODEL_PASS).
CLUE_FLAGS = ("wordplayOnly", "definedByPreamble")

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
anagram.fodderFromClue link.vocabulary link.clear link.notAnOrder coverage.allWordsClaimed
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
    describe: tuple = ()
    labels: tuple = ()

    def level(self, rule):
        """"error" unless a band relaxed `rule` (or its `family.*` wildcard)."""
        got = dict(self.relax)
        if rule in got:
            return got[rule]
        fam = rule.partition(".")[0]
        return got.get(fam + ".*", "error")

    def allows_flag(self, flag):
        return flag in self.flags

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
    alone here: the date and preamble tests inside _matches() only narrow a
    band that already matched."""
    return _series_hash(series_of_id(pid))


def _day(date):
    """The ISO day of a puzzle's `date`, or None when it has none we can place."""
    return date if isinstance(date, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else None


#: A preamble that says its clues lack a definition or are defined by the theme ("their clues lack
#: thematic definitions", "One clue, lacking a definition", "defined thematically"): the puzzle's own
#: convention for answers with no defining word in the clue. Also the Guardian prize wordings: clues
#: that "may be partial", "are partially clued", "are incomplete", solutions "not further defined",
#: "may not be fully clued", "otherwise undefined" ("is not defined" alone is left out: cryptic-21909
#: says a word associated with the answers is not defined, not the answers).
_NO_DEFINITION = re.compile(
    r"\b(?:lack(?:s|ing)?|without|no|omit(?:s|ted|ting)?|missing|absent|minus)\b[^.;]{0,40}\bdefinitions?\b"
    r"|\bdefinitions?\b[^.;]{0,30}\b(?:are|is)\s+(?:omitted|missing|absent|withheld|not given)\b"
    r"|\bdefined\s+(?:thematically|by\s+(?:the\s+)?(?:theme|thematic))\b"
    r"|\bthematic(?:ally)?\s+defin"
    r"|\bpartial(?:ly)?\b[^.;()]{0,25}\bclue[ds]?\b"
    r"|\bclues?\b[^.;]{0,30}\b(?:are|be)\s+(?:usually\s+|often\s+|mostly\s+)?(?:partial|incomplete)\b"
    r"|\b(?:not|never)\s+(?:be\s+)?(?:(?:any\s+)?(?:further|fully|otherwise|separately)\s+)(?:defined|clued)\b"
    r"|\b(?:may|might|can|could|will|would)\s+not\s+be\s+(?:defined|clued)\b"
    r"|\bnone\b[^.;]{0,30}\b(?:is|are)\s+(?:(?:any\s+)?(?:further|fully|otherwise)\s+)?(?:defined|clued)\b"
    r"|\bnot\s+(?:be\s+)?(?:include|given|have)\s+(?:an?\s+)?(?:\w+\s+)?definitions?\b"
    r"|\bneither\b[^.;]{0,30}\bforming\s+(?:any\s+)?part\s+of\s+the\s+(?:\w+\s+)?clues?\b"
    r"|(?<!\bis )\bnot\s+defined\b"
    r"|\bundefined\b"
    # Clues said to be wordplay only (cryptic-29858 "Eleven clues consist of wordplay only", ftcryptic-15776,
    # genius-257 "Each answer is clued by wordplay only", genius-176 "clues ... contain only wordplay"), or
    # "purely cryptic" (cryptic-28010 "All the other clues are purely cryptic"). The subject must be the
    # clues or their answers: "letters are omitted in wordplay only" or "cryptic clues" says nothing of the kind.
    r"|\b(?:clues?|answers?|entries|solutions?)\b[^.;]{0,40}?\b(?:consist(?:s|ing)?\s+of|comprises?(?:\s+of)?|"
    r"(?:is|are)\s+clued\s+by)\s+wordplay\s+(?:only|alone)\b"
    r"|\b(?:clues?|answers?|entries|solutions?)\b[^.;]{0,40}?\bcontain\s+(?:only|just)\s+wordplay\b"
    r"|\bclues\b[^.;]{0,20}?\b(?:are|is)\s+(?:purely|entirely|wholly|simply)\s+cryptic\b", re.I)


def preamble_lacks_definitions(preamble):
    """Does the printed preamble say some clues have no definition, or are defined by the theme."""
    return bool(preamble) and bool(_NO_DEFINITION.search(str(preamble)))


#: A preamble that opens with entry numbers and a colon ("1 5: thus did 12 16 ...") is the printed
#: statement of those entries' answer: the numbers stand for the answer itself, and what follows
#: describes it (cryptic-21772: "E=MC squared: thus did Albert Einstein ..."). It supplies the
#: definition for exactly the entries it names, whichever series printed it.
_OPENS_WITH_ENTRIES = re.compile(r"^\s*(\d+(?:\s*,?\s*\d+)*)\s*:\s*(\S+(?:\s+\S+){4,})")


def preamble_defines_entry(preamble, number):
    """Does the preamble open by naming entry `number` as the thing it then describes."""
    m = _OPENS_WITH_ENTRIES.match(str(preamble or ""))
    return bool(m) and str(number) in re.findall(r"\d+", m.group(1))


def _matches(band, series, date, preamble, no_defs=False):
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
    if "preambleNoDefinitions" in when and bool(when["preambleNoDefinitions"]) != bool(no_defs):
        return False
    return True


@functools.lru_cache(maxsize=4096)
def resolve(series, date, preamble, no_defs=False):
    """The merged Profile for (series, ISO date or None, has a preamble/themeClue, the preamble
    says clues lack a definition or are defined by the theme)."""
    if series == "authored":
        return STRICT
    hit = [b for b in bands() if _matches(b, series, date, preamble, no_defs)]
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
                   describe=tuple(d for b in hit for d in ([b["describe"]] if b.get("describe") else [])),
                   labels=tuple(b["label"] for b in hit if b.get("label")))


def series_of_id(pid):
    """The series an id names ("azed-1734" -> "azed"); "" for anything else."""
    s = str(pid or "")
    return s.rsplit("-", 1)[0] if "-" in s else ""


def of(puzzle):
    """The profile for a puzzle (file, view or fetcher's dict): its series, ISO `date`, and
    whether it prints a preamble (or names a themeClue)."""
    puzzle = puzzle or {}
    series = puzzle.get("series") or series_of_id(puzzle.get("id"))
    return resolve(series, _day(puzzle.get("date")), bool(puzzle.get("preamble") or puzzle.get("themeClue")),
                   preamble_lacks_definitions(puzzle.get("preamble")))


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
