#!/usr/bin/env python3
"""Find hint notes that hand over a unit the solver has not bought.

One hint buys one unit: an indicator, the definition, the type, one piece, one
grid letter, the Solution. A step's note must never give a later unit away. The
notes the ladder prints, and what each one must not say:

  Indicator step   indicators[].note   the answer; any piece's letters; the clue
                                       words a piece comes from; the definition
  Pieces step      blocks[].note       the answer; another piece's letters

The Definition and Type steps print no model prose (the definition's own note and
the walkthrough wait for the Solution), and the Solution may say anything.

An indicator note says what the indicator DOES to the words it acts on ("tells
you to take a word as it sounds"). Naming which word that is hands over the
piece's source, and naming what the word means hands over the piece:

  leak                           a note that
  answer                         spells the answer
  piece letters                  spells a piece's letters (any case) where the
                                 piece is not just its own clue words
  source word (indicator only)   names a content word of a piece's clue words,
                                 other than the indicator's own
  definition word (indicator)    names a content word of the definition

  python3 tools/hint_leaks.py                  # the corpus: counts and examples
  python3 tools/hint_leaks.py cryptic-30098    # these puzzles, clue by clue
"""
import re
import sys
from collections import Counter, defaultdict

from find_answer_leaks import letters, named, pieces_of, says

_TOKEN = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*")

# Words that carry no unit: function words, and the vocabulary an indicator note
# needs to say what an operation does ("the first letters of the word are
# taken"), so naming one hands nothing over.
GENERIC = set("""
about above across after again against all also always and any are around back been before behind being below
beside between both but can cannot clue clues could does doing done down each either else end ends even every
few first for from get gets give gives given had has have having her here him his how into its itself just keep
keeps kept last less letter letters like make makes many may might more most much must near next nor not now
off often once one only onto other others our out outer over own part parts piece pieces put puts read reads
reading said same say says see seen set shows shown side since some something still such take takes taken than
that the their them then there these they thing this those through thus too took under until upon use used uses
very want was way ways well were what when where which while who whole will with within without word words
would you your yours start starts opening opens close closes middle centre center inside outside front head
tail top bottom back second third following follows followed gets getting means mean meaning meant tells tell
told signal signals suggest suggests tells hint hints either neither first-letter order letters' answer
""".split())

INFLECT = ("", "s", "es", "ed", "d", "ing", "ly", "n", "r", "rs")


def _tokens(text):
    """[(lowercase word with a possessive taken off)] of `text`."""
    out = []
    for m in _TOKEN.finditer(str(text or "")):
        w = re.sub(r"['’]s?$", "", m.group().lower())
        out.append(w)
    return out


def _content(text, own=()):
    """The words of `text` that name something: four letters or more, not generic,
    and not one of `own` (the words the note is allowed to quote)."""
    skip = set(own)
    return {w for w in _tokens(text) if len(w) >= 4 and w not in GENERIC and w not in skip}


def _same(a, b):
    """Is `a` the word `b`, give or take an inflection?"""
    if a == b:
        return True
    lo, hi = sorted((a, b), key=len)
    return len(lo) >= 4 and hi.startswith(lo) and hi[len(lo):] in INFLECT or \
        (len(lo) >= 5 and hi[:-1] == lo[:-1] and hi[-1] in "ey" and lo[-1] in "ey")


def _named(note_words, wanted):
    """The first of `wanted` that a word of `note_words` is."""
    for w in wanted:
        if any(_same(t, w) for t in note_words):
            return w
    return None


def _bare(s):
    return letters(s)


def piece_letters(ann):
    """{letters: clue fragment} of each block whose letters are more than its own
    clue words, bar the answer itself."""
    answer = _bare(ann.get("answer"))
    out = {}
    for b in ann.get("blocks") or []:
        if not isinstance(b, dict) or not isinstance(b.get("gives"), str):
            continue
        g = _bare(b["gives"])
        if len(g) >= 3 and g != answer and g != _bare(b.get("clueFragment")):
            out[g] = b.get("clueFragment")
    return out


def _spells(note, wanted):
    """The first of `wanted` (bare lowercase letters) the note spells as a whole word."""
    toks = {t for t in _tokens(note)}
    for w in wanted:
        if w in toks and w not in GENERIC:
            return w
    return None


def source_words(ann, own_text):
    """The content words of every piece's clue words, bar those of `own_text`."""
    own = set(_tokens(own_text))
    out = {}
    for b in ann.get("blocks") or []:
        for w in _content(b.get("clueFragment") if isinstance(b, dict) else "", own):
            out.setdefault(w, b.get("clueFragment"))
    return out


def definition_words(ann, own_text):
    own = set(_tokens(own_text))
    out = set()
    for d in ann.get("definitions") or []:
        if isinstance(d, dict):
            out |= _content(d.get("text"), own)
    return out


# "the river word", "the girl's name", "a word for empty": a piece called by what it
# MEANS. The modifiers below say where a piece sits or what has been done to it,
# which is what an indicator note is for; any other modifier is a synonym or a
# category, the piece's meaning, and so a hint for it.
NOUNS = ("word|words|element|elements|piece|pieces|part|parts|fragment|bit|term|name|string"
         "|abbreviation|initial|initials|letter|letters|sound|sounds")
DESCRIBES = re.compile(rf"\b(?:the|a|an|its|their|that|this)\s+([a-z][a-z'\u2019-]*)\s+(?:{NOUNS})\b", re.I)
WORD_FOR = re.compile(r"\b(?:word|name|term|synonym|abbreviation)\s+(?:for|meaning)\s+"
                      r"(?:the\s+|a\s+|an\s+)?([a-z][a-z'\u2019-]*)", re.I)
MODIFIERS = set("""
first final other opening last next following two three four five six one second third single rearranged outer
jumbled middle remaining closing central preceding reversed shuffled outside scrambled whole turned shortened
inner same hidden clue leading new combined short longer initial reworked spoken earlier trimmed outermost
extra word word's always about picked top mixed odd odd-numbered doubled starting chosen end centre finished
front head round inside kept cut joined extreme answer answer's a the little small long right left upper lower
of each both every all some any another further extra new old present original intended whole entire given
altered changed changing missing lost dropped removed deleted cut-off truncated shorter middle-most heart
anagrammed rotated moved swapped replaced substituted selected chosen alternate alternating alternate-letter
even even-numbered odd-placed even-placed repeated duplicate pronounced sounded said heard read written
phrase four-letter three-letter two-letter five-letter spelt spelled unspoken silent unvoiced voiced aloud sound
""".split())


def described_words(note, own):
    """The meanings a note calls a word by ("the river word" -> river), bar
    `own`, the indicator's own words."""
    out = []
    for pat in (DESCRIBES, WORD_FOR):
        for m in pat.finditer(str(note or "")):
            w = re.sub(r"['\u2019]s?$", "", m.group(1).lower())
            if len(w) >= 3 and w not in MODIFIERS and w not in GENERIC and w not in own:
                out.append(w)
    return out


def note_hits(ann, text, note):
    """[(shape, what it names)] for every unit an indicator note gives away: `text`
    is the indicator's own words, which the note may quote."""
    hits = []
    answer = ann.get("answer")
    toks = _tokens(note)
    if answer and says(note, answer):
        hits.append(("answer", answer))
    for g in piece_letters(ann):
        if _spells(note, [g]):
            hits.append(("piece letters", g))
    for w in _named_all(toks, source_words(ann, text)):
        hits.append(("source word", w))
    for w in _named_all(toks, definition_words(ann, text)):
        hits.append(("definition word", w))
    seen = {n for _, n in hits}
    for w in described_words(note, set(_tokens(text)) | seen):
        hits.append(("piece meaning", w))
    return hits


def _named_all(note_words, wanted):
    return [w for w in sorted(wanted) if any(_same(t, w) for t in note_words)]


def indicator_leaks(ann, lights=()):
    """[(indicator text, shape, what it names, note)], one per leaking indicator note
    (its first hit, in the order of note_hits)."""
    found = []
    for ind in ann.get("indicators") or []:
        note = ind.get("note") if isinstance(ind, dict) else None
        if not isinstance(note, str) or not note.strip():
            continue
        hits = note_hits(ann, ind.get("text") or "", note)
        if hits:
            shape, name = hits[0]
            found.append((ind.get("text") or "", shape, name.upper() if shape == "piece letters" else name, note))
    return found


# The words a note can put a placeholder after without breaking its grammar.
LEAD_OK = set("""of for from in inside into around by on at to with takes take puts put over under within
between after before than""".split())
# The words that can follow the placeholder: a verb or a preposition, so the clause stays whole.
AFTER_OK = set("""is are was were go goes has have had gets get comes come sits sit to into in inside
around round and or from so as being becomes become moves move stays stay turns turn goes
joins join wraps wrap holds hold takes take means fits fit lies lie sounds sound which that
but when once on at by with for of out up down over under within after before""".split())
PLACE = "the word"
_ARTICLE = r"(?:the|a|an|its|their|this|that)"
_NOUN = r"(?:word|words|piece|pieces|element|part|abbreviation|name|letters?)"


def _name_pattern(name):
    return re.compile(
        rf"(?P<art>\b{_ARTICLE}\s+)?(?P<noun>\b{_NOUN}\s+(?:(?:for|of|meaning)\s+(?:the\s+|a\s+|an\s+)?)?)?"
        rf"(?P<w>\b{re.escape(name)}\w{{0,3}}(?:['\u2019]s)?\b)(?P<post>\s+{_NOUN}\b)?", re.I)


def _swap(note, name, shape):
    """`note` with the one phrase naming `name` replaced by "the word", or None."""
    if shape == "piece meaning":
        spans = []
        for pat in (DESCRIBES, WORD_FOR):
            for m in pat.finditer(note):
                w = re.sub(r"['\u2019]s?$", "", m.group(1).lower())
                if w == name:
                    lo = m.start()
                    before = re.search(rf"{_ARTICLE}\s+$", note[:lo], re.I)
                    spans.append((before.start() if before and pat is WORD_FOR else lo, m.end()))
    else:
        spans = []
        for m in _name_pattern(name).finditer(note):
            start = m.start()
            if m["noun"] and not m["art"]:
                start = m.start("w")  # "the last letter of fell": only "fell" is the phrase
            elif m["noun"] and m["noun"].strip().lower().startswith(("letter", "words", "pieces")):
                return None
            if m["post"] and m["post"].strip().lower() in ("words", "pieces", "letters"):
                return None
            if not m["art"]:
                prev = _tokens(note[:start])
                if not prev or prev[-1] not in LEAD_OK:
                    return None
            spans.append((start, m.end("w") if start == m.start("w") else m.end()))
    if len(spans) != 1:
        return None
    lo, hi = spans[0]
    rest = note[hi:]
    nxt = _tokens(rest)[:1]
    if nxt and rest.lstrip()[:1].isalpha() and nxt[0] not in AFTER_OK:
        return None
    quoted = note[lo - 1:lo] in "'\"\u2018\u201c" and note[hi:hi + 1] in "'\"\u2019\u201d" and lo > 0
    if quoted:
        lo, hi = lo - 1, hi + 1
    place = PLACE.capitalize() if lo == 0 and note[:1].isupper() else PLACE
    return note[:lo] + place + note[hi:]


def unleak(ann, text, note):
    """`note` of the indicator `text` rewritten so it gives nothing away, or None
    when that takes judgement: one named phrase turned into "the word", the rest
    kept verbatim, and only where the result still reads and is clean."""
    hits = note_hits(ann, text, note)
    if not hits or len({n for _, n in hits}) != 1 or hits[0][0] == "answer":
        return None
    shape, name = hits[0]
    new = _swap(note, name, shape)
    if new is None or note_hits(ann, text, new) or WORD_FOR.search(new.replace(PLACE + " for", "")):
        return None
    if re.search(r"\bthe the\b|\bword word\b|\bthe word the word\b", new, re.I) \
            or new.lower().count(PLACE) - note.lower().count(PLACE) > 1 \
            or len(letters(new)) < 25:
        return None
    return new


def block_leaks(ann, lights=()):
    """[(clue fragment, shape, what it names, note)] for each leak in a block note."""
    found = []
    answer = ann.get("answer")
    letters_of = piece_letters(ann)
    for b in ann.get("blocks") or []:
        note = b.get("note") if isinstance(b, dict) else None
        if not isinstance(note, str) or not note.strip():
            continue
        frag = b.get("clueFragment") or ""
        own = _bare(b.get("gives"))
        own_words = set(_tokens(frag))
        name = named(note, answer, lights, pieces_of(ann)) if answer else None
        if name:
            found.append((frag, "answer", name, note))
            continue
        others = [g for g in letters_of if g != own and g not in own_words
                  and g not in own and own not in g and g not in _tokens(b.get("gives") or "")]
        hit = _spells(note, others)
        if hit:
            found.append((frag, "piece letters", hit.upper(), note))
    return found


SHAPES = {
    "answer": "the answer",
    "piece letters": "a piece's letters",
    "source word": "the clue word a piece comes from",
    "definition word": "a word of the definition",
    "piece meaning": "what a piece means",
}

# What a run is told when a note is sent back; the annotation prompt carries the
# same rule and pairs.
REDO = (
    "Rewrite each of those notes in the same edit. One hint buys one unit, so an "
    "indicator's note says what the words DO and never which word they act on, what that word "
    "means or what letters it gives; a piece's note never names another piece. Say it "
    "about the operation: \"reportedly means a word is taken as it sounds\", not "
    "\"reportedly means the school's name is said aloud\"; \"in means one piece sits "
    "inside another\", not \"in puts the telephone word inside the shelter word\".")


def leaks_in(ann):
    """[{step, shape, at, names, note}] for one viewed annotation."""
    out = []
    for at, shape, names, note in indicator_leaks(ann):
        out.append({"step": "Indicator", "shape": shape, "at": at, "names": names, "note": note})
    for at, shape, names, note in block_leaks(ann):
        out.append({"step": "Pieces", "shape": shape, "at": at, "names": names, "note": note})
    return out


def scan(paths, want_notes=False):
    """(counts[(step, shape)], examples[(step, shape)], notes seen per step)."""
    from fetch_puzzle import read_puzzle_view
    counts, examples, seen = Counter(), defaultdict(list), Counter()
    clues = 0
    for p in paths:
        try:
            view = read_puzzle_view(p)
        except (OSError, ValueError, KeyError):
            continue
        for e in view.get("entries", []):
            ann = e.get("annotation")
            if not isinstance(ann, dict):
                continue
            clues += 1
            seen["Indicator"] += sum(1 for i in ann.get("indicators") or []
                                     if isinstance(i, dict) and i.get("note"))
            seen["Pieces"] += sum(1 for b in ann.get("blocks") or []
                                  if isinstance(b, dict) and b.get("note"))
            for lk in leaks_in(ann):
                k = (lk["step"], lk["shape"])
                counts[k] += 1
                examples[k].append({**lk, "puzzle": p.stem, "clue": (e.get("clue") or {}).get("text"),
                                    "answer": ann.get("answer")})
    return counts, examples, seen, clues


def main(argv):
    from fetch_puzzle import puzzle_files, resolve_puzzle
    import random
    sample = None
    args = list(argv)
    if "--sample" in args:
        at = args.index("--sample")
        sample = int(args[at + 1])
        del args[at:at + 2]
    paths = [resolve_puzzle(a) for a in args] if args else list(puzzle_files())
    if sample:
        random.Random(1).shuffle(paths)
        paths = paths[:sample]
    counts, examples, seen, clues = scan(paths)
    print(f"{clues} annotated clues in {len(paths)} puzzles; notes read: "
          + ", ".join(f"{k} {v}" for k, v in seen.items()))
    for (step, shape), n in sorted(counts.items()):
        pct = 100 * n / max(1, seen[step])
        print(f"\n{step} / {shape}: {n} ({pct:.2f}% of {seen[step]} {step.lower()} notes)")
        for ex in random.Random(2).sample(examples[(step, shape)], min(10, n)):
            print(f"  {ex['puzzle']} {ex['answer']} [{ex['at']}] names {ex['names']!r}: {ex['note']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
