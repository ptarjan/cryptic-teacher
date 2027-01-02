"""Clue text spells a dash between words " — " and an ellipsis "…".

Sources print the same dash as " — " (Times, Telegraph), " – " (FT, Azed),
" - " (the Guardian's older feed, scans), "--" (typewritten blogs) or a
book's closed-up "word—word", and the same ellipsis as "…", "..." or
". . .", so a corpus that kept what each served would hold one clue five
ways. Every puzzle file therefore stores one spelling of each, as it does
straight quotes (tools/quotes.py): puzzle_write.write_puzzle_file puts every
write through normalise(), puzzle_integrity's DASH check refuses a clue that
normalise() would still change, and the site shows the text as stored.

A dash between words, in any spelling, becomes HOUSE (" — "), the dash the
book/scan vote also writes (ocr_clues.dash_voted):
  - spaced both sides: "-", "--", "---", "–", "—", "―" or "−";
  - spaced one side: "--", "---", "–", "—" or "―" (a lone "-" is a hyphen
    broken at a line end: "pit- workers", "pot -boiler");
  - closed up: "—" or "―" alone (an en dash closed up is a hyphen or a
    range: "so–and–so", "5–10").
"Between words" means a word, a closing bracket, quote or stop before it and
a word or quote after it. Left alone:
  - a hyphen inside a word ("20-look", "Press-cutting");
  - a dash at the clue's start or end: a continued clue's leader or
    trailer ("— and 5", "See 7 —");
  - a run of dashes ("——", "———-", "----"): a blank, the print's long
    rule;
  - a dash before a bracket or a mark ("Jades of - (2 Hen. IV)", "Cry —!",
    "Soap and — . . ."), or closed up on a quote it is inside ("'—rank and
    gross'", "like smiling --\""): a blank for the quotation's missing words;
  - a dash closed up on a one-letter word ("b— off", "b-- off", "I—I",
    "—k off"): a bowdlerised word or a stammer.
  - a minus sign ("−") in a sum: a clue that holds "=" ("abcd = (d − c + b − a)³",
    Listener 2203), or a figure or "+" and no word of four letters ("(r − 3)⁵").
A blank printed " — " between words ("Thus — doth make") is already the
house form, so no rule has to tell it from a dash.

An ellipsis is ELLIPSIS ("…"), one character, from any run of three or more
stops, spaced or not ("...", ". . .", "...."). One character because the
corpus's other marks are typeset ones (the house dash is " — "), because the
publisher feeds that serve most clues (the Guardian, the Times) serve "…",
and because a run of stops is also how a scan misreads specks, so "…" says
the print had an ellipsis. Two stops ("..") are left alone: a speck as often
as a mark.

Unlike straightening quotes, these change the clue's length, so every offset
into it moves with the text (enumeration.rewrite_entry: italics, definition
offsets, hiddenLetter, the annotation's quoted phrases).

An annotation that quotes the clue (definitions, indicators, link words,
block fragments, the misdirected word, an anagram's fodder:
quotes._clue_strings) spells its dashes and ellipses as the clue does
(quote()): a link word "-" or "--" for the clue's " — " is "—", "gin..." for
"gin…" is "gin…". normalise() mends a quote left in the old spelling even when
the clue is already stored right, write_puzzle_file puts every write through
it, definitions.respell (apply_annotations, annotate_check) spells a new
annotation's words the same way, and puzzle_integrity's DASH check refuses a
quote that quote() would still change.

    python3 tools/dashes.py [--dry-run] [FILE...]   # every held puzzle and clues-only file, or just those
"""
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import enumeration

HOUSE = " \u2014 "
ELLIPSIS = "\u2026"

_SP = " \u00a0\u2009\u200a\u202f"  # a space, no-break, thin, hair, narrow no-break
_MARKS = "-\u2013\u2014\u2015\u2212"  # hyphen, en, em, bar, minus
_DASH = re.compile(
    "(?<=[\\w)\\]!?.,;:'\"…])"         # a word, or what closes one, before
    f"(?P<l>[{_SP}]*)"
    f"(?<![{_MARKS}])(?P<d>-+|[{_MARKS[1:]}])(?![{_MARKS}])"
    f"(?P<r>[{_SP}]*)"
    "(?=[\\w'\"])")                         # a word, or a quote opening one, after
_STOPS = re.compile(f"\\.(?:[{_SP}]?\\.){{2,}}")


def _at_map(text, spans):
    """(text with each (start, end, new) of `spans` replaced, [new offset of
    each old offset 0..len(text)]). An old offset inside a replaced span
    moves to the same place in its replacement, clipped to it."""
    out, at, pos, size = [], [], 0, 0
    for start, end, new in spans:
        at.extend(size + k for k in range(start - pos))
        size += start - pos
        at.extend(size + min(k, len(new)) for k in range(end - start))
        out += [text[pos:start], new]
        size += len(new)
        pos = end
    at.extend(size + k for k in range(len(text) - pos + 1))
    out.append(text[pos:])
    return "".join(out), at


def _one_letter(text, i, step):
    """Whether text[i] is a word of one letter, read from i in direction `step`."""
    j = i + step
    return text[i].isalnum() and not (0 <= j < len(text) and text[j].isalnum())


def _gap(m, text):
    """Whether dash match `m` in `text` is a dash between words."""
    left, right, d = m.group("l"), m.group("r"), m.group("d")
    if set(d) == {"-"} and len(d) > 3:
        return False
    if left and right:
        return True
    if d in ("-", "\u2212") or not left and not right and d not in "\u2014\u2015":
        return False
    before, after = m.start() - 1, m.end()
    if not left and (text[before] in "'\"" or _one_letter(text, before, -1)):
        return False
    return not (left and (not text[after].isalnum() or _one_letter(text, after, 1)))


def _is_sum(text):
    """Whether `text` is a number puzzle's sum, where "−" is a minus and no dash."""
    return "=" in text or bool(re.search(r"[\d+]", text)) and not re.search(r"[^\W\d_]{4}", text)


def _dash_spans(text):
    return [(m.start(), m.end(), HOUSE) for m in _DASH.finditer(text)
            if _gap(m, text) and m.group(0) != HOUSE and not (m.group("d") == "\u2212" and _is_sum(text))]


def mapped(text):
    """(`text` with its dashes between words HOUSE and its ellipses
    ELLIPSIS, [new offset of each old offset 0..len(text)])."""
    if not isinstance(text, str) or not text:
        return text, list(range(len(text or "") + 1))
    first, at1 = _at_map(text, _dash_spans(text))
    second, at2 = _at_map(first, [(m.start(), m.end(), ELLIPSIS) for m in _STOPS.finditer(first)])
    return second, [at2[i] for i in at1]


def hyphens(text):
    """`text` with each non-breaking hyphen (U+2011, or its HTML entity) a
    plain hyphen: posts write END\u2011READER, and entry readers take only "-"."""
    return text.replace("\u2011", "-").replace("&#8209;", "-")


def normal(text):
    """`text` with its dashes and ellipses in the house spelling."""
    return mapped(text)[0]


#: A dash before a letter or digit standing alone ("Cube \u2014 D"), but for an article, "I" or a digit that a word follows
#: ("Square \u2014 a multiple of D"),
#: spaced or closed up on both sides ("D\u2014K"). In a number puzzle that is a number taken away, so the dash is a minus.
_TAKES_AWAY = re.compile(f"(?: \u2014 |(?<=[\\w)\\]\u2032\u2033])\u2014)(?=(?![aAI\\d][{_SP}]+[^\\W\\d_]{{2}})\\w(?!\\w))")
MINUS = " \u2212 "


# Wider than _TAKES_AWAY: a dash with a term on both sides ("C\u00b2 \u2014 D\u00b2", "100 \u2014 23", "(h\u00b2 \u2014 d\u00b2)").
_LETTER = r"[^\W\d_]"
_POWER = "(?:[\u00b2\u00b3\u2074-\u2079\u2080-\u2089\u2032\u2033'*]|\\^\\w)"
_DASHED = re.compile("(?<!\u2014)(?: \u2014 |(?<=[^\\s\u2014])\u2014(?=[^\\s\u2014]))(?!\u2014)")
#: What may end the term before a dash, and start the one after it: "strong" shows algebra by itself, "plain" is a
#: number or one letter with a coefficient, "product" is a few letters multiplied together ("DE", "qsz").
_BEFORE = {
    "strong": re.compile(f"(?:[)\\]}}]{_POWER}*|(?<!{_LETTER}){_LETTER}{_POWER}+|\\d[\u00b2\u00b3\u2074-\u2079]+)$"),
    "plain": re.compile(f"(?:(?<!\\w)\\d+(?:[.,]\\d+)*|\\d (?:across|down)|(?<!{_LETTER}){_LETTER})$"),
    "product": re.compile(f"(?<!{_LETTER})(?!\\d+(?:ac|dn)$)(?:\\d*\\.?){_LETTER}{{2,3}}{_POWER}*$"),
}
_AFTER = {
    "strong": re.compile(f"[(\\[{{\u221a\u00bc\u00bd\u00be]|SQRT\\(|\\d*{_LETTER}{_POWER}|\\d+[\u00b2\u00b3\u2074-\u2079]"),
    "plain": re.compile(f"(?:\\d+(?:[.,]\\d+)*(?![.,]?\\w)|(?:\\d+\\.?)?{_LETTER}(?!\\w))"
                        f"(?![{_SP}]+{_LETTER}{{2}})|\\d+\\.?{_LETTER}(?!\\w)"),
    "product": re.compile(f"(?!\\d+(?:ac|dn)\\b)\\d*{_LETTER}{{2,3}}{_POWER}*(?!\\w)(?![{_SP}]+{_LETTER}{{2}})"),
}
#: A sum of words, each letter a number ("PEP + CAB \u2014 COB + BEE"): capitals and signs alone, one of them a "+".
_WORD_SUM = re.compile("(?=.*\\+)[A-Z0-9?+\u00d7/().*\\[\\] \u2014-]+")


def _term(shapes, find):
    return next((kind for kind, shape in shapes.items() if find(shape)), None)


def _between_terms(m, text):
    """Whether dash match `m` of a number puzzle's `text` stands between two terms of a sum."""
    before, after = text[:m.start()], m.end()
    left = _term(_BEFORE, lambda shape: shape.search(before))
    right = _term(_AFTER, lambda shape: shape.match(text, after))
    if not left or not right:
        return False
    if "product" not in (left, right):
        return True
    # Letters run together are a word unless the rest says algebra.
    if "strong" in (left, right):
        return not re.search(f"{_LETTER}{{4}}", re.sub("SQRT|across|down", "", text))
    return not re.search(f"{_LETTER}{{3}}", text)


def _minused(text):
    """(`text` with each dash that takes away (_TAKES_AWAY, _between_terms, or any in a _WORD_SUM) a MINUS, its
    offset map)."""
    words = _WORD_SUM.fullmatch(text)
    taken = {m.start(): m.end() for m in _TAKES_AWAY.finditer(text)}
    taken.update((m.start(), m.end()) for m in _DASHED.finditer(text) if words or _between_terms(m, text))
    return _at_map(text, [(a, b, MINUS) for a, b in sorted(taken.items())])


def mapping(puzzle):
    """The mapped() for `puzzle`'s clue text: in a number puzzle ("numeric") a dash before a letter standing alone is
    a minus ("Cube \u2212 D", Listener 1472), which the text alone does not tell from a dash."""
    if puzzle.get("numeric") is not True:
        return mapped
    import end_letters  # lazy: it reads the groups, which come after this module
    if end_letters.said(puzzle.get("preamble")):
        return mapped   # "a \u2014 b" there is a light's two ends, and no sum

    def in_numbers(text):
        out, at = mapped(text)
        if not isinstance(out, str):
            return out, at
        out, then = _minused(out)
        return out, [then[i] for i in at]
    return in_numbers


def _spellings(puzzle):
    """[(entry, the mapper for its clue text)]: every entry's, and in a number puzzle each loose clue's (`offGrid`),
    where only a dash that takes away is touched."""
    spell = mapping(puzzle)
    out = [(e, spell) for e in puzzle.get("entries") or ()]
    if puzzle.get("numeric") is True:
        out += [(e, _minused) for e in puzzle.get("offGrid") or ()]
    return out


def quote(phrase, clue):
    """`phrase`, which an annotation quotes from `clue`, with its dashes and
    ellipses spelt as `clue` spells them: itself when it stands in `clue` as
    whole words or marks (enumeration.find_words), else normal(phrase) or,
    for a phrase that is only a dash ("-", "--", "–"), the house dash "—",
    when that stands there, or is there at all and `phrase` is not."""
    if not isinstance(phrase, str) or not phrase or not isinstance(clue, str):
        return phrase
    def bounded(p):
        return enumeration.words_at(clue, p, enumeration.find_words(clue, p))
    if bounded(phrase):
        return phrase
    core = phrase.strip(_SP)
    cands = [normal(phrase)]
    if core and set(core) <= set(_MARKS) and not (set(core) == {"-"} and len(core) > 3):
        cands.append(HOUSE.strip())
    cands = [c for c in dict.fromkeys(cands) if c != phrase]
    for c in cands:
        if bounded(c):
            return c
    if phrase not in clue:
        for c in cands:
            if c in clue:
                return c
    return phrase


#: A dash the readers give twice where a printed line ends on it or it stands wide ("revolt \u2014\u2014 it's",
#: "leaf \u2014\u2014' that's"): the page prints one.
_TWICE = re.compile("\\s*\u2014\\s*\u2014['\u2019-]?(?=\\s|$)")


def once(text):
    """`text` with a dash given twice given once."""
    return _TWICE.sub(" \u2014", text)


def bare(text):
    """`text` without spaces or em dashes: a key for comparing two readings, never written back."""
    return re.sub("[\\s\u2014]", "", text)


def spaced(text):
    """`text` with every em dash set as the house does."""
    return re.sub("\\s*\u2014\\s*", HOUSE, text)


def at_gaps(text, gap):
    """`text` with the house dash at each `gap` (a compiled pattern): a blank a typed reading notes where the
    press dropped the dash. Whether a dash belongs there is the caller's to prove."""
    return " ".join(gap.sub(HOUSE, text).split())


#: A scan's hyphen spaced before and closed after that is certainly a dash whose second space the reader lost: before a
#: pronoun or a clause's contraction ("monstrous -it's"), which ends no compound, or after a mark ("doubt, -for").
#: A line's broken word keeps its hyphen on its first half ("weight- watchers"), and a space after alone stays. Elsewhere
#: a hyphen so spaced may be a compound's ("self -discipline", "baby -farmer"), a blanked word's ending ("-ed") or a
#: speck, which the text alone does not tell from a dash.
_LOST_SPACE = re.compile(
    r"(?<=[\w)\"'!?.,;:]) -(?=(?:(?:it|he|she|they|we)(?:'(?:s|m|re|ll|ve|d))?|(?:that|there|here|what|who|let)'s|"
    r"I'(?:m|ll|ve|d)|I)(?![\w'\u2019-]))"
    r"|(?<=[,;:!?]) -(?=[A-Za-z]{2})(?!(?:ed|er|ers|est|ing|ly)\b)", re.IGNORECASE)


def lost_space(text):
    """`text` (a clue read off a scan) with each dash that lost its second space (_LOST_SPACE) set as the house does.
    For scan text only: fetch_puzzle's normal() leaves a lone hyphen spaced on one side as served."""
    return _LOST_SPACE.sub(HOUSE, text)


def stale(entry):
    """[(holder, key)] of each annotation string in `entry` that quotes its
    clue with a dash or ellipsis spelt other than the clue spells it."""
    import quotes
    clue = (entry.get("clue") if isinstance(entry.get("clue"), dict) else {}).get("text")
    if not isinstance(clue, str) or not isinstance(entry.get("annotation"), dict):
        return []
    return [(h, k) for h, k in quotes._clue_strings(entry)[1:]
            if isinstance(h[k], str) and quote(h[k], clue) != h[k]]


def _requote(entry):
    clue = (entry.get("clue") if isinstance(entry.get("clue"), dict) else {}).get("text")
    for holder, key in stale(entry):
        holder[key] = quote(holder[key], clue)


def unnormal(puzzle):
    """[(entry, text, the text normalise() stores)] of each clue it would change."""
    return [(e, t, new) for e, spell in _spellings(puzzle)
            if isinstance(t := (e.get("clue") or {}).get("text"), str) and (new := spell(t)[0]) != t]


def normalise(puzzle):
    """`puzzle` with its clue text's dashes and ellipses in the house spelling
    and every offset into it moved: itself when it already is, else a copy,
    so the caller's puzzle is left as it was."""
    if not unnormal(puzzle) and not any(stale(e) for e, _ in _spellings(puzzle)):
        return puzzle
    puzzle = copy.deepcopy(puzzle)
    for e, spell in _spellings(puzzle):
        enumeration.rewrite_entry(e, spell)
        _requote(e)
    return puzzle


def normalise_clues_only(record):
    """A clues-only record (tools/clues_only.py) with its clue text in the
    house spelling: itself when it already is, else a copy."""
    lights = [l for d in ("across", "down", "unplaced") for l in (record.get("clues") or {}).get(d) or ()]
    if not any(isinstance(t := (l.get("clue") or {}).get("text"), str) and normal(t) != t
               for l in lights if isinstance(l.get("clue"), dict)) and not any(stale(l) for l in lights):
        return record
    record = copy.deepcopy(record)
    for d in ("across", "down", "unplaced"):
        for light in record["clues"].get(d) or ():
            if isinstance(light.get("clue"), dict):
                enumeration.rewrite_entry(light, mapped)
                _requote(light)
    return record


def main(argv=None):
    import argparse

    import json_merge
    import puzzle_paths
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("files", nargs="*")
    args = ap.parse_args(argv)
    paths = [Path(a) for a in args.files] or (
        puzzle_paths.puzzle_files()
        + sorted((puzzle_paths.PUZZLE_DIR.parent / "clues_only").glob("**/*.json")))
    files = clues = quoted = 0
    for path in paths:
        raw = path.read_text(encoding="utf-8")
        if not any(c in raw for c in "-\u2013\u2014\u2015\u2212."):
            continue
        record = json.loads(raw)
        if not isinstance(record, dict):
            continue
        if "entries" in record:
            n, out = len(unnormal(record)), normalise(record)
            quoted += sum(len(stale(e)) for e, _ in _spellings(record))
        else:
            out = normalise_clues_only(record)
            n = sum(a["clue"]["text"] != b["clue"]["text"]
                    for d in ("across", "down")
                    for a, b in zip((record.get("clues") or {}).get(d) or (), (out.get("clues") or {}).get(d) or ())
                    if isinstance(a.get("clue"), dict) and "text" in a["clue"])
        if out is record:
            continue
        files, clues = files + 1, clues + n
        if not args.dry_run:
            json_merge.save_puzzle(path, out)
    print(f"{'would normalise' if args.dry_run else 'normalised'} {clues} clues and {quoted} stale "
          f"annotation quotes in {files} of {len(paths)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
