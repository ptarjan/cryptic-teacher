"""Hidden-word and reversal checks of validate_annotations.py.

Moved out of validate_annotations.py unchanged; that module re-exports every name here.
"""

import functools
import re
from annotation import assembly

from az_letters import letters
from validate_base import types_of, indicator_texts, words_of
from validate_link import joints

# A word, with any apostrophe or hyphen inside it: "friend's" and
# "ham-fistedly" are one word each. tools/build_authored_puzzle.py reads
# hidden words with it too.
HIDDEN_WORD_RE = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")


def hidden_runs(clue, ann):
    """Where the answer, forwards or reversed, spells itself across a word break
    in the clue words outside every definition: (direction, words) pairs, the
    direction "forwards" or "reversed" and the words the run crosses. A run of
    whole words is not hidden (ASTI reverses "It's a" outright), so it is not
    reported."""
    return list(dict.fromkeys((d, w) for d, w, _, _ in hidden_run_spans(clue, ann)))


def hidden_run_spans(clue, ann):
    """hidden_runs with each run's place: (direction, words, lo, hi), lo and hi the clue offsets where its first
    word starts and its last word ends. Every occurrence is listed once."""
    answer = letters(ann.get("answer"))
    if len(answer) < 3:
        return []
    spans = [(d["at"], d["at"] + len(d["text"])) for d in ann.get("definitions") or []
             if isinstance(d, dict) and isinstance(d.get("at"), int)
             and isinstance(d.get("text"), str)]
    runs = []
    # A definition breaks the text into stretches; a run may not cross one.
    cuts = sorted(spans) + [(len(clue), len(clue))]
    start = 0
    for a, b in cuts:
        base = start
        stretch = clue[start:a] if a > start else ""
        start = max(start, b)
        text, word, words, where = [], [], [], []
        for n, m in enumerate(HIDDEN_WORD_RE.finditer(stretch)):
            words.append(m.group())
            where.append((base + m.start(), base + m.end()))
            for ch in letters(m.group()):
                text.append(ch)
                word.append(n)
        text = "".join(text)
        targets = [("forwards", answer)]
        if answer != answer[::-1]:
            targets.append(("reversed", answer[::-1]))
        for direction, target in targets:
            for i in range(len(text) - len(target) + 1):
                j = i + len(target) - 1
                whole = ((i == 0 or word[i - 1] != word[i])
                         and (j + 1 == len(text) or word[j + 1] != word[j]))
                if text.startswith(target, i) and word[i] != word[j] and not whole:
                    run = (direction, " ".join(words[word[i]:word[j] + 1]),
                           where[word[i]][0], where[word[j]][1])
                    if run not in runs:
                        runs.append(run)
    return runs


def inside_runs(clue, ann):
    """Where the answer, forwards or reversed, sits inside one clue word outside
    every definition without being all of it: (direction, word, left, right)
    tuples, left and right the counts of the word's letters on either side.
    A possessive's 's is not part of the word, so REMARK reversing "Kramer's"
    is a whole-word reversal."""
    return list(dict.fromkeys(r[:4] for r in inside_run_spans(clue, ann)))


def inside_run_spans(clue, ann):
    """inside_runs with each word's place: (direction, word, left, right, lo, hi)."""
    answer = letters(ann.get("answer"))
    if len(answer) < 3:
        return []
    spans = [(d["at"], d["at"] + len(d["text"])) for d in ann.get("definitions") or []
             if isinstance(d, dict) and isinstance(d.get("at"), int)
             and isinstance(d.get("text"), str)]
    runs = []
    for m in HIDDEN_WORD_RE.finditer(clue):
        if any(m.start() < b and a < m.end() for a, b in spans):
            continue
        word = letters(re.sub(r"['’]s$", "", m.group(), flags=re.IGNORECASE))
        for direction, target in (("forwards", answer), ("reversed", answer[::-1])):
            if direction == "reversed" and target == answer:
                continue
            k = word.find(target)
            while k >= 0 and len(target) < len(word):
                run = (direction, m.group(), k, len(word) - k - len(target), m.start(), m.end())
                if run not in runs:
                    runs.append(run)
                k = word.find(target, k + 1)
    return runs


# The devices that take a fixed stretch of one word: a deletion or selection
# keeps its front or back ("endless", "half", "first three") or its middle
# ("heart of", "uncovered", "centre"). An odd leftover puts the middle one
# letter off centre.
POSITIONAL_TYPES = {"deletion", "letter_selection"}


def trimmed_pieces(ann, words):
    """Whether blocks clue the run's words one by one, each giving its word whole
    or the front or back a deletion or selection keeps: APE from "a pet" as A +
    PE(T)."""
    frags = {letters(b.get("clueFragment")): letters(b.get("gives"))
             for b in ann.get("blocks") or [] if isinstance(b, dict)}
    for w in words.split():
        w, g = letters(w), frags.get(letters(w))
        if not g or not (w.startswith(g) or w.endswith(g)):
            return False
    return True


def other_mechanism_makes_run(ann, words, direction="forwards"):
    """Whether the run is the leftover of another device, not a hidden word:
    (1) an anagram whose fodder is a whole word of the run (APT from `tap`, run
    across "tap that"): that block's letters are the answer's; (2) a deletion that
    strips a clued piece off the front and/or back of the run's words (AWFUL from
    "Saw Fulham" without SHAM = S + HAM): another block gives exactly those ends.
    The anagram case holds in either direction (RIFE from `fire`, run reversed
    across "the fire"); the deletion case only for a forwards run."""
    answer = letters(ann.get("answer"))
    types = set(types_of(ann))
    run = letters(words)
    blocks = [b for b in ann.get("blocks") or [] if isinstance(b, dict)]
    whole = {letters(w) for w in words.split()}
    for b in blocks:
        frag, gives = letters(b.get("clueFragment")), letters(b.get("gives"))
        if "anagram" in types and frag in whole and sorted(gives) == sorted(answer):
            return True
    target = answer if direction == "forwards" else answer[::-1]
    if "deletion" in types and target in run:
        for k in range(run.find(target), -1, -1):
            if run[k:k + len(target)] != target:
                continue
            ends = {run[:k] + run[k + len(target):], run[:k], run[k + len(target):]} - {""}
            if any(g in ends or g[::-1] in ends for g in (letters(b.get("gives")) for b in blocks) if g):
                return True
    return False


def _tree_leaves(node, above=()):
    """The located leaves of a wordplay tree as (start, end, gives, ops above): the clue offsets of its words, the
    letters it supplies (its own letters when it gives none) and the ops it sits under, outermost first."""
    if not isinstance(node, dict):
        return []
    if "op" not in node:
        at, words = node.get("at"), node.get("words")
        if not isinstance(at, int) or not isinstance(words, str):
            return []
        return [(at, at + len(words), letters(node.get("gives")) or letters(words), tuple(above))]
    out = []
    for part in node.get("parts") or []:
        out += _tree_leaves(part, (*above, node["op"]))
    return out


def _indicator_spans(ann, clue):
    """Clue offsets of every indicator the annotation declares: located ones where the tree says, otherwise
    wherever the clue has the text."""
    spans, seen = [], set()
    def tree_inds(node):
        if isinstance(node, dict):
            for i in node.get("indicators") or []:
                if isinstance(i, dict) and isinstance(i.get("at"), int) and isinstance(i.get("text"), str):
                    spans.append((i["at"], i["at"] + len(i["text"])))
                    seen.add(i["text"])
            for p in node.get("parts") or []:
                tree_inds(p)
    tree_inds(ann.get("wordplay"))
    low = clue.lower()
    for i in ann.get("indicators") or []:
        t = i.get("text") if isinstance(i, dict) else None
        if not isinstance(t, str) or not t or t in seen:
            continue
        k = low.find(t.lower())
        while k >= 0:
            spans.append((k, k + len(t)))
            k = low.find(t.lower(), k + 1)
    return spans


#: Indicator phrases that can signal hiding. A hidden-word indicator is one of tools/data/lexicons/indicators.json's
#: hidden_word phrases, or a phrase the corpus files under hidden_word (tools/data/indicator_roles.json) at least
#: HIDDEN_MIN_USES times and in at least HIDDEN_MIN_SHARE of its uses ("in", "of", "some", "part of"); a run
#: read backwards is signalled as well by a reversal phrase (the lexicon's, or one the corpus files under a
#: reversal for most of its 20+ uses).
HIDDEN_MIN_USES = 5
HIDDEN_MIN_SHARE = 0.05
REVERSAL_MIN_USES = 20
REVERSAL_MIN_SHARE = 0.5


@functools.cache
def hiding_phrases():
    """(phrases that signal a forwards hidden word, phrases that signal a reversed one), each a set of tuples of
    upper-case words."""
    import json
    from pathlib import Path
    data = Path(__file__).resolve().parent / "data"
    lex = json.loads((data / "lexicons" / "indicators.json").read_text(encoding="utf-8"))
    roles = json.loads((data / "indicator_roles.json").read_text(encoding="utf-8"))

    def common(kind, uses, share):
        return {tuple(k.split()) for k, v in roles.items()
                if v.get(kind, 0) >= uses and v[kind] / sum(v.values()) >= share}
    hidden = {tuple(k.split()) for k in lex["hidden_word"]} | common("hidden_word", HIDDEN_MIN_USES, HIDDEN_MIN_SHARE)
    reverse = hidden | {tuple(k.split()) for k in lex["reversal"]} | common("reversal", REVERSAL_MIN_USES,
                                                                              REVERSAL_MIN_SHARE)
    return hidden, reverse


def _job_spans(ann, clue):
    """Clue offsets the filed wordplay gives a job: every leaf's words and every indicator, the declared
    indicators of a tree-less annotation wherever the clue has them, and the definitions."""
    spans = _indicator_spans(ann, clue)
    spans += [(a, b) for a, b, _, _ in _tree_leaves(ann.get("wordplay"))]
    spans += [(d["at"], d["at"] + len(d["text"])) for d in ann.get("definitions") or []
              if isinstance(d, dict) and isinstance(d.get("at"), int) and isinstance(d.get("text"), str)]
    return spans


def hiding_signal(ann, clue, lo, hi, direction):
    """The words of a hiding indicator standing directly beside the run over clue[lo:hi] that the filed wordplay
    gives no job, else None, and only when the hidden reading accounts for the whole clue (_clue_left_over): a
    clue word the wordplay uses outside the definition, run and signal makes the run a coincidence. "in" after
    the run is a link, not a signal. This is the one rule for what makes a run a hidden word: a run with nothing
    beside it that could signal hiding is a coincidence of the pieces the tree does use. Measured 12-04 (before
    the whole-clue condition: catches 0.744 of 2,182 sampled hidden clues with their own hidden op ignored; 33
    of 153 runs in the earlier leftover/chance list refused). With it: catches 0.722 of the same 2,182 (a
    reversal word such as "over" or "around" that the corpus does not file as reversal is the loss); refuses 4
    of those 153 (21428 OVAL, which is hidden, and 3 chance runs: IRIS, WHOOP, NOR), where 29430 BILL,
    independent-11801 WAY and indysunday-1303 MERE, all correct, passed. These rates predate the fix that made the
    "in"-after-the-run rule apply (it compared an upper-case token with "in" and never fired) and were not
    re-measured: the fix only stops refusing, so the catch rates can only have fallen a little.
    tests/test_hidden_edges.py."""
    phrases = hiding_phrases()[1 if direction == "reversed" else 0]
    words = list(HIDDEN_WORD_RE.finditer(clue))
    toks = [letters(m.group()) for m in words]  # not indicator_keys': it loads blog_facts, and every OCR unit loads this
    jobs = _job_spans(ann, clue)
    first = next((k for k, m in enumerate(words) if m.end() > lo), len(words))
    last = max((k for k, m in enumerate(words) if m.start() < hi), default=-1)
    for n in range(1, max(map(len, phrases)) + 1):
        for start in (first - n, last + 1):
            if start < 0 or start + n > len(words) or tuple(toks[start:start + n]) not in phrases:
                continue
            if n == 1 and start > last and toks[start] == "IN":
                continue            # "in" after the run is a link ("Tree leaves in ..."), not a signal
            a, b = words[start].start(), words[start + n - 1].end()
            if any(a < y and x < b for x, y in jobs):
                continue
            if _clue_left_over(ann, clue, words, toks, lo, hi, a, b, direction, phrases):
                continue
            return clue[a:b]
    return None


def _clue_left_over(ann, clue, words, toks, lo, hi, a, b, direction, phrases):
    """Whether the filed wordplay uses a clue word the hidden reading would leave over: a hidden clue is
    definition + signal + host words, so a word outside the definitions, the run and the signal that the
    wordplay gives a job (a leaf, an indicator) belongs to another device, and the run is a coincidence
    (cryptic-29430 "Over \u00a3501 billion in account?": Over reverses and \u00a3501 is LLI). A leftover word the
    tree leaves unused is a host word or a link, as in "A server of drinks entered in the beauty contest"."""
    defs = [(d["at"], d["at"] + len(d["text"])) for d in ann.get("definitions") or []
            if isinstance(d, dict) and isinstance(d.get("at"), int) and isinstance(d.get("text"), str)]
    used = _indicator_spans(ann, clue) + [(x, y) for x, y, _, _ in _tree_leaves(ann.get("wordplay"))]
    spare = set()               # a backwards run is signalled by a reversal word too
    if direction == "reversed":
        for n in range(1, max(map(len, phrases)) + 1):
            for k in range(len(words) - n + 1):
                if tuple(toks[k:k + n]) in phrases:
                    spare.update(range(k, k + n))
    for k, m in enumerate(words):
        if lo <= m.start() and m.end() <= hi or a <= m.start() and m.end() <= b or k in spare:
            continue
        if any(x <= m.start() and m.end() <= y for x, y in defs):
            continue
        if any(x < m.end() and m.start() < y for x, y in used):
            return True
    return False


def check_unmarked_hidden_word(tag, ann, clue, errors):
    """An answer that spells itself across a word break in the wordplay is a
    hidden word, and its type says so, when a hiding indicator the filed wordplay
    gives no job stands directly beside the run (hiding_signal: "in", "some",
    "part of"; a reversal word too for a backwards run). With no such word the run
    is a coincidence of the pieces the tree does use (TO + T in "to time"), and
    no note is asked for; a deletion's leftover is also let through. (An old note
    calling the run a coincidence is still honoured.) Measured 12-04 on the
    published corpus: 75% of the 62,307 hidden-word clues keep their signal when
    their own hidden op is ignored (72% once the whole-clue condition of hiding_signal is added, sample
    of 2,182); 54 of 828 runs the old exemptions let through (in/of/from beside a
    coincidence) were refused before it, and 4 of a 153-run list after.

    The same goes for an answer inside one word (TAR in "starting"), unless the
    type has a deletion or letter selection and the answer is the word's front,
    back or middle, the stretches those devices keep (TOSH as the heart of
    "Photoshop's", EXPO from "Sexpot stripped").

    CALIBRATION (published annotations, 2026-09-30): 57 of 85,250 hit it; 27
    were hidden words typed as something else (EGRET reversed in "after
    getting", ROUTINE in "Soldier out in Egypt"), 30 were coincidences. Inside
    one word, 82 non-hidden annotations hold the answer; 71 are a deletion's or
    selection's front, back or middle, and the other 11 were coincidences (TAR
    in "starting", PRESS opening "pressure")."""
    types = set(types_of(ann))
    if "hidden_word" in types:
        return
    notes = [str(x.get("note") or "") for key in ("blocks", "indicators")
             for x in ann.get(key) or [] if isinstance(x, dict)]
    if any("coinciden" in n.lower() for n in notes):
        return
    def fix(direction):
        return ("`hidden_word` and `reversal`" if direction == "reversed"
                else "`hidden_word`")
    positional = POSITIONAL_TYPES & types
    for direction, words, lo, hi in hidden_run_spans(clue, ann):
        if positional and direction == "forwards" and trimmed_pieces(ann, words):
            continue
        if other_mechanism_makes_run(ann, words, direction):
            continue
        if not hiding_signal(ann, clue, lo, hi, direction):
            continue
        errors.append(
            f"{tag}: the answer runs {direction} across {words!r}, outside the "
            f"definition, but `type` has no hidden_word. Add {fix(direction)} to "
            f"`type` if the setter hid it there; otherwise the wordplay in the tree "
            f"has to be what makes those letters (pieces clued word by word, a "
            f"deletion's leftover, a reversal), not these words")
    for direction, word, left, right, lo, hi in inside_run_spans(clue, ann):
        if positional and (not left or not right or abs(left - right) <= 1):
            continue
        if not hiding_signal(ann, clue, lo, hi, direction):
            continue
        errors.append(
            f"{tag}: the answer sits {direction} inside {word!r} ({left} letters "
            f"before it, {right} after), outside the definition, but `type` has no "
            f"hidden_word. A deletion or letter selection keeps a word's front, back "
            f"or middle; a run anywhere else is a hidden word. Add {fix(direction)} "
            f"to `type` with {word!r} as the block")


# A reversal runs along the entry, so the indicator has to name the entry's own
# direction. Which words name an axis is measured: tools/build_clue_joints.py
# binds a word to one when published reversal clues almost never use it on the
# other (`west` across, `up` down). Every other word is direction-neutral.


def check_reversal_direction(tag, ann, direction, errors):
    """A reversal indicator must point the way the entry runs.

    An across answer reads right to left when it is reversed, so `west`,
    `east` or `aback` fit it. A down answer reads bottom to top, so `up`,
    `rising`, `raised`, `climbing` or `north` fit it. Which words bind to an
    axis is measured by tools/build_clue_joints.py.

    CALIBRATION (published annotations): the convention is
    lopsided. Vertical words almost never reverse an across entry (`up` 2 of
    168 single-word uses). Horizontal words reverse down entries all the time:
    `back` sits on a down entry in 25 of 170 single-word uses and `returning`
    in 17 of 72. So `back` is neutral, not horizontal. With the measured lists,
    25 of 2,087 axis-word reversals cross over (1.2%).

    Only declared indicators are examined, and only on clues whose type or
    assembly.reversals say a reversal happens, so an ordinary `up` elsewhere in the
    surface is not the check's business (30039 11A reverses UP itself)."""
    if "reversal" not in types_of(ann) and not assembly(ann).get("reversals"):
        return
    wrong = set(joints()["vertical" if direction == "across" else "horizontal"])
    axis = ("an across entry reads right to left when reversed, so it wants "
            "west / east / aback"
            if direction == "across" else
            "a down entry reads bottom to top, so it wants up / rising / "
            "raised / climbing / north")
    for ind in indicator_texts(ann, "reversal"):
        hits = [w for w in words_of(ind) if w in wrong]
        if hits:
            errors.append(
                f"{tag}: reversal indicator {ind!r} points the wrong way for a "
                f"{direction} entry ({', '.join(hits)}) — {axis}, or a neutral word "
                f"such as turning, about or over (AUTHORING.md, "
                f"'A reversal runs along the entry')")