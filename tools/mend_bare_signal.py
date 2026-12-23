#!/usr/bin/env python3
"""A link word filed as an anagram indicator (validate_shape_ops.bare_word_anagram_signals: "A dance
from Burma", ana<from>(Burma)), where the profile lets the anagram go unsignalled: file the bare
anagram with the standard note, and the freed word falls out as a link word.

Only the clue code can read one way is mended (refusal() says what is left to the model):
  * the anagram is the whole wordplay, its fodder the clue's words as printed, giving the answer's letters;
  * one definition, then the freed words, then the fodder (or fodder, freed words, definition), and no
    other word in the clue but an article;
  * the freed words are a plain link (PLAIN_LINKS);
  * nothing else in the clue could be the signal the model missed (signal_word());
  * no sentence of the hint explains the freed words, or any word, as the signal (prose_refusal()).

apply to a model-shape annotation (annotate_check) is mend_model(); to stored ones is main():

    python3 tools/mend_bare_signal.py [--write] [--report FILE] ID...   # ids of queued puzzles
    python3 tools/mend_bare_signal.py [--write] [--report FILE]         # every queued bareAnagramSignal row
"""
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import annotation
import style_profile
import validate_annotations as V
import wordplay
from groups import entry_id
from apply_annotations import normalize
from validate_shape_ops import BARE_SIGNAL_WORDS, NO_SIGNAL_NOTE, unsignalled_anagrams

#: The link words that join a definition to its wordplay and never say "rearrange". "here", "so", "how",
#: "what", "it's", "there's", "does" and the like are as often part of the definition, or the joke: left.
PLAIN_LINKS = frozenset(
    ["in", "of", "for", "from", "as", "to", "by", "with", "at", "on", "is", "are", "be", "has", "have",
     "to be", "to have", "is in", "are in", "is for", "from being"]
    + [f"{p} {d}" for p in ("in", "for", "from", "of") for d in ("a", "an", "the", "this", "these", "it", "them")])

ARTICLES = frozenset({"a", "an", "the"})

#: Words a setter builds a signal from that the indicator counts do not all hold ("might make", "what one
#: may get from"): one anywhere in the definition leaves the clue to a reader.
_HEDGE = frozenset("""might may can could would should must will shall make makes made making get gets getting got
    become becomes becoming turn turns turned turning give gives given giving produce produces produced form forms
    formed use uses used possibly perhaps maybe somehow otherwise""".split())

#: A definition word filed as an anagram indicator at least this often may be the real signal.
_SIGNAL_USES = 3

#: A sentence about how the clue signals its shuffle: the word it names is no longer a signal.
_SIGNAL_TALK = re.compile(
    r"\b(?:signal\w*|indicat\w+|instruct\w*|cues?|cued|linking? words?|link(?:s|ed|ing)?|preposition\w*|"
    r"(?:small|little|short|light|faint|bare|tiny|slight|quiet|mild) (?:word|hint|nudge|touch)|"
    r"anagram\w* (?:word|hint|sign|marker)|no (?:other )?(?:word|sign|hint)|only (?:word|hint|sign|nudge)|"
    r"(?:hint|nudge|clue|licence|warrant|invitation|order)s? to (?:re|shuffle|mix|scramble|jumble)|"
    r"the word\b|word ['\"‘“]|(?:asks?|tells?) (?:you|us|for|the)\b|"
    r"anagrams|(?:lightly|loosely|faintly|barely)\b|x \w+ y\b|(?:old(?:er)?|early)[- ](?:style|times|clues?|puzzles?))", re.I)

#: Talk of the shuffle beside a named word: "made out of", "stands for", "means".
_SENSE_TALK = re.compile(r"\b(?:in the sense|meaning|read as|stands? for|as in|made (?:out )?of|made from|"
                         r"does the (?:work|job)|doing the (?:work|job))\b", re.I)

_OPEN, _SHUT = "(?<![A-Za-z])['‘\"“]", "['’\"”](?![A-Za-z])"


def _words(text):
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)*", str(text or "").lower().replace("’", "'"))


def _tokens(clue):
    """[(start, end, word)] of the clue's words, less a printed word count at its end ("(three words)")."""
    cut = re.search(r"\s*\([^()]*(?:\bwords?\b|\d)[^()]*\)\s*[.?!]*\s*$", clue)
    text = clue[:cut.start()] if cut else clue
    return [(m.start(), m.end(), m.group().lower().replace("’", "'"))
            for m in re.finditer(r"[^\W_]+(?:['’][^\W_]+)*", text)]


def _anagram_uses(phrase):
    return V._role_counts(V.indicator_role_key(phrase)).get("anagram", 0)


def signal_word(definition):
    """A word or phrase of `definition` that could be the anagram signal; "" when none. A definition of one word
    besides its articles is that word's own: the clue would have no definition if it signalled."""
    words = _words(definition)
    if hedge := [w for w in words if w in _HEDGE]:
        return hedge[0]
    if len([w for w in words if w not in ARTICLES]) < 2:
        return ""
    for n in (1, 2, 3):
        for i in range(len(words) - n + 1):
            run = words[i:i + n]
            if not set(run) <= BARE_SIGNAL_WORDS and _anagram_uses(" ".join(run)) >= _SIGNAL_USES:
                return " ".join(run)
    return ""


def _sentences(text):
    return [s for s in re.split(r"(?<=[.!?;])\s+", str(text or "")) if s]


def _names(text, freed):
    """Whether `text` quotes the freed words: alone, one of them alone, or opening or ending a longer quotation."""
    words = _words(freed)
    phrase = r"[\s,]+".join(map(re.escape, words)).replace("'", "['’]")
    alone = "|".join(map(re.escape, [w for w in words if w not in ARTICLES])) or phrase
    pattern = (f"{_OPEN}{phrase}(?![A-Za-z])|(?<![A-Za-z]){phrase}[,.!?]?{_SHUT}|"
               f"{_OPEN}(?:{alone})[,.!?]?{_SHUT}")
    return bool(re.search(pattern, text, re.I))


def prose_refusal(ann, freed):
    """Why the hint's own words would still speak of the freed words as the signal; "" when none does."""
    prose = dict(annotation.explanation(ann))
    for i, d in enumerate(ann.get("definitions") or []):
        prose.update({f"definition {k}": d.get(k) for k in ("note", "meaning")})
    for i, p in enumerate(ann["wordplay"].get("parts") or []):
        prose[f"fodder note {i}"] = p.get("note")
    for key, text in prose.items():
        if not text:
            continue
        if _names(str(text), freed):
            return f"{key} quotes the freed word"
        if key in ("surface", "definitionFit") or key.startswith("definition "):
            continue
        for s in _sentences(text):
            if _SIGNAL_TALK.search(s):
                return f"{key} speaks of a signal"
            if _SENSE_TALK.search(s) and re.search(r"(?<!\w)" + re.escape(freed) + r"(?!\w)", s, re.I):
                return f"{key} reads the freed word"
    return ""


def _fodder(tree):
    """The anagram's leaves as the clue's words as printed, or None."""
    out = []
    for p in tree.get("parts") or []:
        if not isinstance(p, dict) or "op" in p or not p.get("words") or p.get("redacted") or p.get("unchecked"):
            return None
        if p.get("gives"):
            if wordplay.letters(p["gives"]) != wordplay.letters(p["words"]):
                return None
            p = {k: v for k, v in p.items() if k != "gives"}
        out.append(dict(p))
    return out or None


def refusal(ann, clue, answer):
    """Why the stored annotation `ann` is left to the model; "" when mend() takes it."""
    return _judge(ann, clue, answer)[0]


def mend(ann, clue, answer):
    """A copy of the stored annotation `ann` with its link-word indicator freed and the anagram noted as
    unsignalled; None where refusal() says why not."""
    why, fodder, freed = _judge(ann, clue, answer)
    if why:
        return None
    new = copy.deepcopy(ann)
    tree = new["wordplay"]
    del tree["indicators"]
    at = next((i for i, p in enumerate(fodder) if not p.get("note")), 0)
    note = str(fodder[at].get("note") or "").rstrip(" .;")
    fodder[at]["note"] = f"{note}; {NO_SIGNAL_NOTE}" if note else NO_SIGNAL_NOTE
    tree["parts"] = fodder
    feats = new.get("features")
    if isinstance(feats, dict) and set(_words(feats.get("misdirectedWord"))) & set(_words(freed)):
        del feats["misdirectedWord"]
    return new


def _judge(ann, clue, answer):
    """(refusal, fodder leaves, freed words)."""
    def no(why):
        return why, None, None
    tree = (ann or {}).get("wordplay")
    if not isinstance(tree, dict) or tree.get("op") != "anagram" or tree.get("unchecked") \
            or not V.bare_word_anagram_signals(tree):
        return no("not a bare anagram with a link-word indicator")
    if ann.get("alsoWordplay"):
        return no("a second route")
    if extra := set(ann) - {"definitions", "wordplay", "explanation", "features", "spelling"}:
        return no("flagged " + ",".join(sorted(extra)))
    fodder = _fodder(tree)
    if fodder is None:
        return no("the fodder is not the clue's words as printed")
    letters = "".join(wordplay.letters(p["words"]) for p in fodder)
    want = wordplay.letters(answer)
    if sorted(letters) != sorted(want) or letters == want:
        return no("the fodder's letters are not the answer's, shuffled")
    defs = ann.get("definitions") or []
    if len(defs) != 1 or defs[0].get("indicators") or "at" not in defs[0]:
        return no("not one definition")
    inds = tree["indicators"]
    if any("at" not in x for x in inds + fodder):
        return no("a word has no place in the clue")
    inds = sorted(inds, key=lambda i: i["at"])
    start, end = inds[0]["at"], inds[-1]["at"] + len(inds[-1]["text"])
    freed = clue[start:end]
    if _words(freed) != [w for i in inds for w in _words(i["text"])]:
        return no("the indicator is two separate runs")
    if " ".join(_words(freed)) not in PLAIN_LINKS:
        return no("the freed words are no plain link")
    d0, d1 = defs[0]["at"], defs[0]["at"] + len(defs[0]["text"])
    f0 = min(p["at"] for p in fodder)
    f1 = max(p["at"] + len(p["words"]) for p in fodder)
    if not (d1 <= start and end <= f0 or f1 <= start and end <= d0):
        return no("the freed words are not between the definition and the fodder")
    spans = [(d0, d1), (start, end)] + [(p["at"], p["at"] + len(p["words"])) for p in fodder]
    for a, b, word in _tokens(clue):
        if not any(x <= a and b <= y for x, y in spans) and word not in ARTICLES:
            return no("another word of the clue is uncovered")
    if found := signal_word(defs[0]["text"]):
        return no(f"the definition holds a possible signal ({found})")
    if why := prose_refusal(ann, freed):
        return no(why)
    return "", fodder, freed


def mend_model(a, entry, entries, puzzle):
    """mend() for the model-shape clue `a` (`wp`, `notes`), in place; True when it was mended. Only where the
    puzzle's style profile lets an anagram go unsignalled, and only where the mended clue reads back as that."""
    wp = a.get("wp") if isinstance(a, dict) else None
    if not (isinstance(wp, str) and wp.lstrip().startswith("ana<") and annotation.is_model(a)) \
            or style_profile.of(puzzle).level("anagram.unsignalled") == "error" \
            or entry.get("group") or entry.get("alteration") or entry.get("wordplaySource") \
            or entry.get("definitionSource"):
        return False
    clue = (entry.get("clue") or {}).get("text") or ""
    try:
        stored = normalize(a, entry, entries)
        new = mend(stored, clue, entry.get("solution") or "")
        if new is None:
            return False
        out = copy.deepcopy(a)
        out["wp"] = re.sub(r"^(\s*ana)(?:<[^<>]*>)+", r"\1", wp)
        out["wp"] = re.sub(r"\](?=[A-Za-z])[A-Za-z.'’]+", "]", out["wp"])
        gone = {tuple(_words(i["text"])) for i in stored["wordplay"]["indicators"]}
        notes = {k: v for k, v in (out.get("notes") or {}).items()
                 if tuple(_words(re.sub(r"#\d+$", "", k))) not in gone}
        notes.update({p["words"]: p["note"] for p in new["wordplay"]["parts"] if p.get("note")})
        out["notes"] = notes
        if "misdirectedWord" in out and "misdirectedWord" not in (new.get("features") or {}):
            out["misdirectedWord"] = "none"
        read = normalize(out, entry, entries)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    if not unsignalled_anagrams(read.get("wordplay")) or V.bare_word_anagram_signals(read["wordplay"]):
        return False
    a.clear()
    a.update(out)
    return True


# ---------- the stored sweep ----------

RULE = V.BARE_SIGNAL_RULE


def _only_bare_signal(reason):
    names = re.findall(r"(?:^|; )([A-Za-z][\w-]*)(?=:|;|$)", str(reason))
    return bool(names) and set(names) == {RULE}


def _sweep_puzzle(path, rows, allowed, write, report):
    """Mend the queued clues `rows` ({clue key: row}) of the puzzle at `path`: each mend the validator passes
    with its queue row gone. The ids mended."""
    import fetch_puzzle
    import fix_shape_suspects
    import shape_queue as Q
    puzzle = fetch_puzzle.read_puzzle_file(path)
    pid = puzzle["id"]
    profile = style_profile.of(puzzle).level("anagram.unsignalled")
    fixes = []
    for k, e in enumerate(puzzle["entries"]):
        row = rows.get(Q.clue_key(e))
        ann = e.get("annotation")
        if not row:
            continue
        if not ann:
            report.append({"id": row["id"], "left": "no hint"})
            continue
        clue = e["clue"].get("text", "")
        if not _only_bare_signal(row.get("reason", "")):
            why = "queued for another finding too"
        elif profile == "error":
            why = "the profile refuses an unsignalled anagram"
        elif e.get("group") or e.get("alteration") or e.get("wordplaySource") or e.get("definitionSource") \
                or e.get("alsoLeads"):
            why = "a linked or altered entry"
        else:
            why = refusal(ann, clue, e.get("solution") or "")
        if why:
            report.append({"id": row["id"], "left": why})
            continue
        fixes.append((k, row, mend(ann, clue, e.get("solution") or "")))
    if not fixes:
        return []
    base = fix_shape_suspects.puzzle_errors(puzzle, path, allowed)

    def judge(chosen):
        """The errors the chosen mends add, judged with their rows gone; and the hidden clues among them."""
        trial = copy.deepcopy(puzzle)
        for k, _, new in chosen:
            trial["entries"][k]["annotation"] = copy.deepcopy(new)
        gone = {row["id"] for _, row, _ in chosen}
        with Q.locked():
            held = Q.load_all()
            Q.save_all([r for r in held if r["id"] not in gone])
        try:
            added = fix_shape_suspects.puzzle_errors(trial, path, allowed, committed=puzzle) - base
            _, _, warnings = V.validate_puzzle(copy.deepcopy(trial))
            _, _, before = V.validate_puzzle(copy.deepcopy(puzzle))
            tags = tuple(f"{trial['entries'][k]['number']}{trial['entries'][k]['direction'][0].upper()}:"
                         for k, _, _ in chosen)
            added |= {w for w in set(warnings) - set(before) if w.startswith(tags)}
            hidden = Q.listed(trial)
        finally:
            with Q.locked():
                Q.save_all(held)
        return sorted(added), [entry_id(trial["entries"][k]) for k, _, _ in chosen if entry_id(trial["entries"][k]) in hidden]

    kept = fixes
    added, hidden = judge(fixes)
    if added or hidden:
        kept = []
        for f in fixes:
            added, hidden = judge(kept + [f])
            if added or hidden:
                report.append({"id": f[1]["id"], "left": "the validator refuses the mend", "errors": added})
            else:
                kept.append(f)
    for k, row, new in kept:
        e = puzzle["entries"][k]
        report.append({"id": row["id"], "clue": e["clue"].get("text"), "solution": e.get("solution"),
                       "old": e["annotation"], "new": new})
    if write and kept:
        for k, _, new in kept:
            puzzle["entries"][k]["annotation"] = new
        gone = {row["id"] for _, row, _ in kept}
        fetch_puzzle.write_puzzle_file(path, puzzle)
        with Q.locked():
            Q.save_all([r for r in Q.load_all() if r["id"] not in gone])
    return [row["id"] for _, row, _ in kept]


def main(argv):
    import argparse
    import puzzle_paths
    import shape_queue as Q
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ids", nargs="*", help="puzzle ids (default: every puzzle with a queued row)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", help="write what was mended (old and new) and what was left, as JSON")
    a = ap.parse_args(argv)
    by_pid = {}
    for r in Q.load_all():
        pid, _, clue = r["id"].partition("#")
        if RULE in str(r.get("reason")):
            by_pid.setdefault(pid, {})[clue] = r
    allowed = V.load_backlog()
    report, mended = [], []
    with puzzle_paths.listed_once():
        for pid in a.ids or sorted(by_pid):
            path = puzzle_paths.find_listed(pid) if pid in by_pid else None
            if path:
                mended += _sweep_puzzle(path, by_pid[pid], allowed, a.write, report)
    if a.report:
        Path(a.report).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    left = {}
    for r in report:
        if "left" in r:
            left[r["left"].split(" (")[0]] = left.get(r["left"].split(" (")[0], 0) + 1
    print(f"{'mended' if a.write else 'would mend'} {len(mended)} clues; left {sum(left.values())}")
    for why, n in sorted(left.items(), key=lambda x: -x[1]):
        print(f"{n:6}  {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
