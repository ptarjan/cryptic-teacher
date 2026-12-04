#!/usr/bin/env python3
"""Derive the joint vocabularies the authoring checks use from published clues.

tools/validate_annotations.py holds three rules about how a clue's pieces
attach (docs/STYLE.md, "the joints"). Each needs a word list, and each list is a
claim about what published setters do, so each is measured here instead of
typed:

  linkWords   words published clues use as link words, beyond the equals-sign
              core the validator states itself (CORE_LINKS). A word qualifies
              when at least LINK_MIN_SHARE of the annotated clues that print it
              declare it a link word, and LINK_MIN_SETTERS different setters do.
              A share and a setter count, never a use count, so the list does
              not move when the corpus only grows: a use count let ordinary words
              (translation, hides, london) in once the corpus was big enough.
              The same vocabulary is what may stand between an anagram indicator
              and its fodder.
  horizontal  reversal-indicator words bound to across entries: seen in at
  vertical    least AXIS_MIN reversal clues, at most AXIS_MAX_CROSS of them on
              the other axis. A word bound to neither axis is neutral.

    python3 tools/build_clue_joints.py   # rewrite tools/data/clue_joints.json

The nightly (tools/daily_update.sh) reruns it, since every annotation can move
the lists.

Only published puzzles count: our own clues cannot vote for our own rules.
"""

import collections
import json
from pathlib import Path

from annotation import view_puzzle  # the derived fields
from puzzle_paths import puzzle_files

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "data" / "clue_joints.json"

# The share of a word's clues that declare it a link word. Measured on two samples
# of 12,000 annotated puzzles: real joinery sits at 0.32 (seen) to 0.76 (producing),
# for 0.49, then 0.58, using 0.41, making 0.45; the words that slipped past the old
# use count sit at 0.00 to 0.03 (translation, hides, conceals, london, child, unusual,
# reportedly), and so do the indicator and content words (perhaps, about, river, wife).
# The cut was set by reading 76 clues that left such a word uncovered: it was doing
# work the tree missed in 18 of 26 under 0.02, 12 of 28 at 0.02-0.05, and only 4 of 22
# at 0.05-0.15 (may, put, brought), where it was fair joinery.
LINK_MIN_SHARE = 0.05
# A word several setters use as a link, not one setter's habit.
LINK_MIN_SETTERS = 5
# `back` sits on down entries in 14% of its reversal clues and `returning` in
# 23%, so neither binds; `up` crosses in 3 of 571 and `west` in 0 of 47.
AXIS_MIN = 10
AXIS_MAX_CROSS = 0.05


def joint_row(path):
    """One file's part of derive(): None for an authored puzzle, else (its
    setter, {word: annotated clues that declare it a link word}, {word:
    annotated clues that print it}, [(the words of each reversal indicator, the
    entry's direction)]). Each clue counts a word once. Kept per file by
    tools/row_cache.py, so a run parses only the files that moved (and, under a
    unit's deadline, a cold cache stops cleanly and resumes: tools/budget.py)."""
    import validate_annotations as va  # its own tokeniser and readers, so counts match its checks
    p = view_puzzle(json.loads(Path(path).read_text()))
    if p.get("series") == "authored":
        return None
    linked, printed, revs = collections.Counter(), collections.Counter(), []
    for e in p.get("entries") or []:
        a = e.get("annotation")
        if not a:
            continue
        clue = e.get("clue")
        words = set(va.words_of(clue.get("text") if isinstance(clue, dict) else clue))
        printed.update(words)
        links = set()
        for lw in a.get("linkWords") or []:
            links |= set(va.words_of(lw))
        linked.update(links & words)
        if "reversal" in va.types_of(a) or va.assembly(a).get("reversals"):
            for ind in a.get("indicators") or []:
                if ind.get("for") != "reversal":
                    continue  # an untyped indicator may be the clue's positional one
                revs.append((sorted(set(va.words_of(ind.get("text")))), e["direction"]))
    return p.get("setter"), dict(linked), dict(printed), revs


def link_words(rows, core):
    """{word: its share} for the words rows (joint_row's, authored ones None) qualify
    as link words: declared by clues of LINK_MIN_SETTERS setters, and by LINK_MIN_SHARE of
    all the clues that print them. Counts enter only as a ratio, so a corpus twice as big
    with the same habits gives the same words."""
    linked, printed = collections.Counter(), collections.Counter()
    setters = collections.defaultdict(set)
    for row in rows:
        if row is None:
            continue
        setter, links, seen, _ = row
        for t, n in links.items():
            linked[t] += n
            setters[t].add(setter)
        printed.update(seen)
    return {t: round(linked[t] / printed[t], 3) for t in sorted(linked)
            if len(setters[t]) >= LINK_MIN_SETTERS and linked[t] / printed[t] >= LINK_MIN_SHARE
            and t not in core}


#: The verbs that name the thing a causing verb does: one that shares a sense with these, or is a direct kind of
#: `cause`, is a causing verb ("induce", "engender", "evince", "furnish").
CAUSING_SEEDS = ("cause", "produce", "provide", "show", "reveal", "bring", "generate")


def causing_verbs():
    """The sorted base forms of the verbs a setter may use between wordplay and definition as "causes", measured
    from tools/data/wordnet.json.gz (which keeps no part of speech, so a verb sense is one the word shares with its
    own -ing form, which only a verb has: show, produce and cause also have noun senses). A word qualifies when
    one of its verb senses is one of the seeds' (CAUSING_SEEDS) or a direct kind of a sense of `cause`; a word that
    is a measured indicator (tools/data/indicator_roles.json, by its base form) does not: raise, move and return
    do an indicator's work."""
    import gzip
    data = json.load(gzip.open(ROOT / "tools" / "data" / "wordnet.json.gz", "rt"))
    roles = json.load(open(ROOT / "tools" / "data" / "indicator_roles.json"))
    words, synsets = data["words"], data["synsets"]

    def verbs(v):
        return set(words.get(v, ())) & set(words.get((v[:-1] if v.endswith("e") else v) + "ing", ()))

    seeds = set().union(*(verbs(c) for c in CAUSING_SEEDS))
    cause = verbs("cause")
    return sorted(v for v in words
                  if v.isalpha() and not v.endswith(("s", "ed", "ing")) and v.upper() not in roles
                  and ((verbs(v) & seeds) or any(h in cause for x in verbs(v) for h in synsets[x][1])))


def derive():
    import row_cache
    import validate_annotations as va
    rows = list(row_cache.cached_map("build_clue_joints", joint_row, puzzle_files()))
    links = link_words(rows, va.CORE_LINKS)
    reversal_indicators = []  # (words, direction)
    for row in rows:
        if row is not None:
            reversal_indicators += [(set(ws), d) for ws, d in row[3]]

    # Two passes, so a word is not bound for its company: single-word indicators
    # bind first (`up`), then multi-word ones that hold none of those words
    # (`going west`), which keeps `picked` and `served` from riding on `up`.
    def tally(indicators):
        axis = collections.defaultdict(collections.Counter)
        for ws, direction in indicators:
            for t in ws:
                axis[t][direction] += 1
        return axis

    def bound(axis, own, other):
        return {t for t, c in axis.items()
                if c[own] + c[other] >= AXIS_MIN
                and c[other] <= AXIS_MAX_CROSS * (c[own] + c[other])}

    single = tally([i for i in reversal_indicators if len(i[0]) == 1])
    first = bound(single, "across", "down") | bound(single, "down", "across")
    axis = tally([i for i in reversal_indicators if len(i[0]) == 1 or not i[0] & first])
    return {
        "_about": "Generated by tools/build_clue_joints.py from published annotations; do not edit.",
        "linkWords": links,
        "causingVerbs": causing_verbs(),
        "horizontal": {t: dict(axis[t]) for t in sorted(bound(axis, "across", "down"))},
        "vertical": {t: dict(axis[t]) for t in sorted(bound(axis, "down", "across"))},
    }


def words(doc):
    return {k: sorted(doc[k]) for k in ("linkWords", "horizontal", "vertical")}


def main():
    new = derive()
    OUT.write_text(json.dumps(new, indent=1, sort_keys=False) + "\n")
    w = words(new)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(w['linkWords'])} link words, "
          f"{len(w['horizontal'])} horizontal, {len(w['vertical'])} vertical")


if __name__ == "__main__":
    main()
