"""A clue's printed enumeration: the letter counts in brackets after its words.

The clue object keeps the two apart: `text` is the words, `enumeration` the
bracket's content in one spelling, "5,4" or "2-3,4" or "6 and 5". split() is
the one place a printed clue string is cut into the two; every writer calls it
when it builds a clue. printed() joins them back into the line a solver reads.

The enumeration is stored rather than rebuilt from `separators` and the
light's length: a linked answer's leader prints the whole group's count, a
Private Eye continuation prints its own, and some prints ("6 and 5", "1 4",
"(8) (8)") carry what separators cannot say."""

import functools
import json
import re
from pathlib import Path

# Digit runs joined by one mark each, as printed: "5,4", "2-3", "4'1", "3/5",
# "6 and 5", "1 4" (a space alone as the break), "6.6".
_MARK = r"(?:[,\-–—\u2011.;:/'’′]|\band\b)"
_PRINTED = r"\d+(?:(?:\s*" + _MARK + r"){0,2}\s*\d+)*"

# The trailing bracket: an enumeration, or "()" where a feed lost it. A stray
# trailing comma inside ("(9,)") is a misprint of the same count, and a closing
# quote or mark after it ("(4)’", "(4))", "(7)!", "(5)>": a blog's
# markup or a feed's punctuation leaking) is no part of the clue.
_JUNK = r"[\s’”\"'()\[\]<>;.!?:,\-–—…|]*"
_TAIL = re.compile(r"\s*\(\s*(?:(" + _PRINTED + r")[\s,]*)?\)(" + _JUNK + r")$")

#: The largest total a tail's junk is trusted behind: a bracket of bigger
#: numbers followed by a mark is a year or a quantity in the clue's own words
#: ("... Wall Street share prices (1929)?").
JUNK_LIMIT = 60

#: The stored form (the schema's `enumeration` pattern): marks unspaced,
#: dashes as "-", apostrophes as "'", a lone space or " and " between counts. One mark stands between two counts, but
#: for a dash printed directly after a comma, "(4, 3, 4, 3, 6,\u20143, 5)" (nation-274): "6,-3", whose comma is the word break.
#: A plus parts the lights of a linked clue ("7+7", Independent 6310); _PRINTED reads none off a line, a sum being words.
FORM = re.compile(r"\d+(?:(?:,-|[,\-.;:/'+]| | and )\d+)*")


#: A count that says the answer breaks without saying where, after the
#: total: the Mephisto's and Genius 204's ", two words", Genius 204's
#: ", hyphenated", and Genius 236's "*" (its preamble asterisks the counts of
#: multi-word and hyphenated answers). ft_pdf_puzzles reads it as a clue's
#: closing count.
#: The Listener of 1995 prints ", hyphened", and once a full stop for the comma, "(9. two words)" (No 3329).
SPLIT_UNSAID = r"(?:\s*\*|\s*[,.]\s*(?:(?:two|three|four|five|six|seven|eight|[2-8])\s+words|hyphen(?:at)?ed))"
#: Such a count at a clue's end, "(11, two words)", "(8, hyphenated)",
#: "(11*)". It stays in the clue's text as printed, since `enumeration` holds
#: counts and marks alone; the breaks come from the answer when one is known
#: (file_blog_puzzles.worded).
#: A dash may stand for the comma, "(10\u2014two words)" (Mephisto 109).
WORDED = re.compile(r"\(\s*(\d{1,2})(?:\s*\*|\s*[,.\-\u2013\u2014]\s*(?:(two|three|four|five|six|seven|eight|[2-8])\s+words|(hyphen(?:(?:at)?ed)?)))"
                    r"\s*\)\s*$", re.IGNORECASE)    # "(6,hyphen)" too (Listener 3402)
NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8}   # "(7, 2 words)" too


#: The same count words first with its total alone, "(Two words 7)". With its pieces listed it is WORDS_FIRST's.
WORDS_TOTAL = re.compile(r"\(\s*(two|three|four|five|six|seven|eight|[2-8])\s+words\s*[,\-\u2013\u2014]*\s*(\d{1,2})\s*\)\s*\.?\s*$",
                         re.IGNORECASE)


def worded(text):
    """(total, words) for a text ending in a count that withholds its breaks,
    else None. `words` is how many words "(11, two words)" says, "-" for
    "(8, hyphenated)" (one hyphenated word, its pieces uncounted), None for
    "(11*)" (more than one word or hyphenated, nothing more said)."""
    m = WORDED.search(text or "")
    if not m:
        m = WORDS_TOTAL.search(text or "")
        return (int(m.group(2)), NUMBER_WORDS[m.group(1).lower()]) if m else None
    if m.group(2):
        return int(m.group(1)), NUMBER_WORDS[m.group(2).lower()]
    return int(m.group(1)), ("-" if m.group(3) else None)


#: The same note set before the bracket, after a mark that ends the clue's own words: "Old bird, two words (8)",
#: "In Jerusalem? two words (4)". Without the mark the words are the clue's ("a phrase of two words").
NOTE_BEFORE = re.compile(r"(?:,|(?<=[.?!;:)]))\s*(two|three|four|five|six|seven|eight|[2-8])\s+words\s*$", re.IGNORECASE)


def noted_words(text, count):
    """(clue words, total, how many words) of a clue whose count comes with a number of words, in either spelling,
    "(9, two words)" in the text with no count, or ", two words" at the text's end with the count "9"; else None."""
    if not count and (m := WORDED.search(text or "")) and m.group(2):
        return text[:m.start()].rstrip(), m.group(1), NUMBER_WORDS[m.group(2).lower()]
    if count and count.isdigit() and (m := NOTE_BEFORE.search(text or "")):
        return text[:m.start()].rstrip(), count, NUMBER_WORDS[m.group(1).lower()]
    return None


#: The count as the Daily Telegraph printed it from the 1930s, words first: "(two words - 8, 4)", any dash.
WORDS_FIRST = re.compile(r"\(\s*(two|three|four|five|six|seven|eight|[2-8])\s+words\s*[-\u2013\u2014]+\s*"
                         r"(\d{1,2}(?:\s*[,-]\s*\d{1,2})+)\s*\)\s*\.?\s*$", re.IGNORECASE)


#: The note of a page that prints no counts of letters: "(three words)" (Listener 3994).
WORDS_ONLY = re.compile(r"\(\s*(?:one|two|three|four|five|six|seven|eight|[1-8])\s+words?\s*\)\s*\.?\s*$", re.IGNORECASE)


def unworded(text):
    """`text` without the closing count worded() reads, one that names as many words as it counts, words first
    (WORDS_FIRST), or one of words alone (WORDS_ONLY), for a test of where the clue's words end."""
    m = WORDED.search(text or "") or WORDS_TOTAL.search(text or "") or WORDS_ONLY.search(text or "")
    if not m:
        m = WORDS_FIRST.search(text or "")
        if m and len(m[2].split(",")) != NUMBER_WORDS[m[1].lower()]:
            m = None
    return text[:m.start()].rstrip() if m else text


def fits_worded(said, parts):
    """Whether an answer's enumeration parts [(count, mark after), ...] fit
    what worded() read (`said`): the same total in more than one piece, and
    as many words, or only hyphens between the pieces, or (for "*") any
    breaks."""
    total, words = said
    if sum(n for n, _ in parts) != total or len(parts) < 2:
        return False
    if words == "-":
        return all(mark == "-" for _, mark in parts[:-1])
    return words is None or len(parts) == words


def _spelling(printed):
    s = (printed.replace("–", "-").replace("—", "-").replace("\u2011", "-")
         .replace("’", "'").replace("′", "'"))
    s = re.sub(r"\s*([,\-.;:/'])\s*", r"\1", s)
    s = re.sub(r"'[,\-.;:/]", "'", s)    # "3-1'-4-5": the apostrophe is the break
    s = re.sub(r"\s*\band\b\s*", " and ", s)
    return re.sub(r"\s+", " ", s).strip()


def _tail(printed):
    """The trailing count bracket of a printed line, or None. Marks after the
    bracket belong to it only behind a count small enough to be one."""
    m = _TAIL.search(printed)
    if m and m.group(2).strip() and m.group(1) and sum(counts(m.group(1))) > JUNK_LIMIT:
        return None
    return m


def echoed(printed):
    """True when a printed line closes on two counts of one total, "(4,3)
    (7)", which split() reads as a count and its echo unless told the
    source prints both (`paired`)."""
    text, enum = split(printed, paired=True)
    e = _tail(text or "")
    return bool(enum and e and e.group(1) and not _paired(e)
                and sum(counts(e.group(1))) == sum(counts(enum)))


def two_counts(clue):
    """True when the clue's text closes on the first of two counts the source
    printed, the second being `enumeration`: "Mother's cross raised (3); (4)"
    is text "... (3);" over "4", Big Dave's "Platform from up on high? (5) (7)"
    is text "... (5)" over "7", and "(6;6)" holds both in one bracket. The
    first is the paper's own: a preamble's second count, a theme's count of
    the letters the wordplay makes, a cross-reference to other clues, or a
    misprint the blog corrected after it."""
    m = _tail(clue.get("text") or "")
    if not (m and m.group(1)):
        return False
    return _paired(m) or (not m.group(2).strip() and "enumeration" in clue)


def _paired(m):
    """A tail written as the first of two counts with ";" after or inside it:
    the two counts may share a total (Cyclops 537's "(6,5); (4,7)"), so this
    is never an echo to cut."""
    return ";" in m.group(1) or m.group(2).strip() == ";"


def _own(clue, totals):
    stored = clue.get("enumeration")
    return {*totals, *((sum(counts(stored)),) if stored else ())}


def stray(clue, totals=()):
    """True when a clue's text ends in its own count with marks after it
    ("... (4))", "... (7)!"): a copy of the count the light, its group or the
    stored enumeration (`totals`) already says, behind a feed's or a blog's
    markup, which split() cuts (the write gate refuses these). A count that
    says anything else is no copy; disagrees() names it."""
    m = _tail(clue.get("text") or "")
    if not (m and m.group(1) and m.group(2).strip()) or two_counts(clue):
        return False
    return sum(counts(m.group(1))) in _own(clue, totals)


#: A clue number in brackets that closes a clue as the object of its last word: "Describes practiser of (38)."
_CITING = re.compile(r"[^\W\d_].*\b(?:as|by|for|from|in|like|of|on|than|to|with)\s*\((\d{1,3})\)\W*$", re.IGNORECASE | re.DOTALL)


def citing_end(text):
    """The number (int) in the bracket that closes clue `text` where the words before it need an object ("practiser of (38)."),
    else None. The print may mean another light by it, or it may be a count misread ("(3,8)"): which, the words cannot say."""
    m = _CITING.fullmatch((text or "").strip())
    return int(m.group(1)) if m else None


def bracketed_pointer(text, totals=()):
    """Whether the bracketed number that ends `text` is another clue's, part of the words, and fills none of `totals` (the
    light's, its group's): the text is only "See" and it, "See (41)." (Listener 279), or the clue was seen printed so,
    letter for letter (source_rows.seen_print)."""
    m = re.fullmatch(r"\s*see\s*\((\d{1,3})\)\W*", text or "", re.IGNORECASE)
    if m:
        return int(m.group(1)) not in set(totals)
    lone = re.search(r"\((\d{1,3})\)\W*$", text or "")  # "=(21).", "See (17) & (41).": one number, never "(7.8)"
    if not lone or int(lone.group(1)) in set(totals):
        return False
    import source_rows  # not at the top: source_rows imports this module
    return source_rows.seen_print(text)


def disagrees(clue, totals=()):
    """The count closing a clue's text, as printed, when marks follow it and
    it names neither the light, its group nor the stored enumeration
    (`totals`), else None: "... (7.8) ' -" read off a scan's "(7,6)". It is
    no copy for split() to cut and no second count (two_counts()), so the
    text is another entry's or the count was misread, and cutting it would
    hide which; the write gate refuses it. A year or quantity above
    JUNK_LIMIT is the clue's own words."""
    m = _tail(clue.get("text") or "")
    if not (m and m.group(1) and m.group(2).strip()) or two_counts(clue) or either_or_kept(clue, totals) \
            or word_by_word(clue, totals):
        return None
    # a count that closes a quotation is the quoted words': ... the clue "Tide of sentiment (4)"
    before, marks = (clue.get("text") or "")[:m.start()], m.group(2).strip()
    if marks == "\u201d" and "\u201c" in before or marks == '"' and before.count('"') % 2:
        return None
    # a clue number after a quoted clue, '"It has gone to one\'s bed" (15).', where the clue's own count, after it, fills
    # the light
    if marks == "." and before.rstrip().endswith(('"', "\u201d")) and sum(counts(clue.get("enumeration") or "")) in totals:
        return None
    # a bracket of a sum that closes after the figures, in a clue seen printed: "\u221a[1 + F (10, 1)]" (Listener 1328)
    if marks == "]" and before.count("[") > before.count("]"):
        import source_rows  # lazy, as bracketed_pointer takes it
        if source_rows.seen_print(clue.get("text")):
            return None
    total = sum(counts(m.group(1)))
    if total > JUNK_LIMIT or total in _own(clue, totals):
        return None
    if bracketed_pointer(clue.get("text"), totals):
        return None
    return m.group(1)


def split(printed, paired=False):
    """A printed clue line -> (text or None, enumeration or None).

    `paired`: the source prints two counts by design (the Genius's "(4,3)
    (7)", the answer's then the entry's), so a first count with the same
    total is no echo and stays on the text; the clue carries `pairedCount`.

    Only a bracket at the very end that holds counts is an enumeration; "See 5"
    and "(see 3dn.)" stay text. An empty "()" is dropped as a lost enumeration.
    text is None when the line held nothing but the enumeration."""
    printed = printed or ""
    m = _tail(printed)
    if not m:
        return (printed.rstrip() or None), None
    text = printed[:m.start()].rstrip()
    enum = _spelling(m.group(1)) if m.group(1) else None
    # A source that prints the count itself and has one appended after it
    # ("Set meal (5,1'4) (5,5)") leaves the same total twice; the echo is cut
    # with the count it repeats.
    while enum and not paired and (e := _tail(text)) and e.group(1) and counts(e.group(1)) \
            and not _paired(e) and sum(counts(e.group(1))) == sum(counts(enum)):
        text = text[:e.start()].rstrip()
    return (text or None), enum


def _space_map(text):
    """(text with each run of plain spaces cut to one, [new offset of each
    old offset 0..len(text)])."""
    at, out = [], []
    for i, ch in enumerate(text):
        at.append(len(out))
        if not (ch == " " and i and text[i - 1] == " "):
            out.append(ch)
    at.append(len(out))
    return "".join(out), at


def translated(table):
    """A rewrite_entry mapper that puts the text through `table` (a
    str.maketrans table: one character to a string of any length, "ﬁ"
    -> "fi"), with the offset map that keeps every `at` on its letter."""
    def mapper(text):
        at, out = [], []
        for ch in text:
            at.append(len(out))
            rep = table.get(ord(ch), ch)
            out.extend(chr(rep) if isinstance(rep, int) else ("" if rep is None else rep))
        at.append(len(out))
        return "".join(out), at
    return mapper


def collapse_spaces(text, italics=()):
    """`text` with each run of plain spaces inside it ("Toe  so") cut to
    one, and its italic spans moved to match: (text, italics). Only U+0020:
    a typeset space (en, em, thin) is the setter's (cryptic-30059's 14-down
    is five en spaces). A run of spaces is a feed's or a reader's join,
    never the print's."""
    italics = list(italics or ())
    if not text or "  " not in text:
        return text, italics
    text_now, at = _space_map(text)
    def to(i):
        return at[max(0, min(i, len(text)))]
    moved = [{**r, "at": to(r["at"]), "length": to(r["at"] + r["length"]) - to(r["at"])} for r in italics]
    return text_now, [r for r in moved if r["length"] > 0]


def _quoted_strings(entry):
    """(holder, key) of each annotation string that quotes `entry`'s clue
    word for word: definitions, indicators, link words, block fragments, the
    misdirected word and an anagram's fodder (quotes._clue_strings)."""
    import quotes
    return quotes._clue_strings(entry)[1:]


def find_words(text, phrase):
    """Where `phrase` stands in `text` as whole words or marks (words_at),
    else where it first appears at all, else -1. A link word "-" is the
    spaced dash in "Non-U eats - they", not the hyphen inside "Non-U"."""
    if not phrase:
        return -1
    i = text.find(phrase)
    while i >= 0:
        if words_at(text, phrase, i):
            return i
        i = text.find(phrase, i + 1)
    return text.find(phrase)


def words_at(text, phrase, i):
    """Whether `phrase` is text[i:] as whole words or marks: no letter or
    digit runs on to an end of it that is not a space."""
    n = len(phrase)
    if not phrase or text[i:i + n] != phrase:
        return False
    return not ((i and not phrase[0].isspace() and text[i - 1].isalnum())
                or (i + n < len(text) and not phrase[-1].isspace() and text[i + n].isalnum()))


def rewrite_entry(entry, mapper):
    """THE way to rewrite a filed clue's text (quotes, ligatures, dashes,
    spaces, a leading quote, punctuation): never assign clue["text"] and its
    annotation's strings separately, or the definition `at`s go stale and
    validate_annotations fails the deploy (18bf10d65a, 8cb5a7e0b2).

    Rewrite `entry`'s clue text in place through `mapper` (text -> (new
    text, [new offset of each old offset 0..len(text)]); translated() makes
    one from a character table) and move everything
    that points into the text with it: italics, its annotation's definition
    offsets and hiddenLetter, and each phrase the annotation quotes, which
    becomes the new clue's own words where the old clue held it, else that
    phrase put through `mapper` alone. Whether anything changed."""
    clue = entry.get("clue") if isinstance(entry.get("clue"), dict) else None
    text = (clue or {}).get("text")
    if not isinstance(text, str) or not text:
        return False
    new, at = mapper(text)
    if new == text:
        return False
    def to(i):
        return at[max(0, min(i, len(text)))]
    holders = _quoted_strings(entry)
    clue["text"] = new
    if clue.get("italics"):
        moved = [{**r, "at": to(r["at"]), "length": to(r["at"] + r["length"]) - to(r["at"])}
                 for r in clue["italics"]]
        clue["italics"] = [r for r in moved if r["length"] > 0]
        if not clue["italics"]:
            del clue["italics"]
    if clue.get("breaks"):
        clue["breaks"] = [to(b) for b in clue["breaks"]]
    if clue.get("asPrinted"):
        # A listed mark ("{", "−") stays while it still stands; one a rewrite split out of a word ("settled—stamp" to
        # "settled — stamp") was never listed for itself.
        tokens, before = set(new.split()), set(text.split())
        printed = [t for p in clue["asPrinted"] for t in mapper(p)[0].split()
                   if t in tokens and (t in before or any(c.isalnum() for c in t))]
        clue["asPrinted"] = list(dict.fromkeys(printed))
        if not clue["asPrinted"]:
            del clue["asPrinted"]
    note = entry.get("annotation") if isinstance(entry.get("annotation"), dict) else None
    if not note:
        return True
    for holder, key in holders:
        phrase = holder[key]
        start = holder.get("at") if isinstance(holder, dict) and isinstance(holder.get("at"), int) else None
        if start is None or text[start:start + len(phrase)] != phrase:
            start = find_words(text, phrase)
        if start < 0:
            holder[key] = mapper(phrase)[0]
            continue
        holder[key] = new[to(start):to(start + len(phrase))]
        if isinstance(holder, dict) and isinstance(holder.get("at"), int):
            holder["at"] = to(start)
    hidden = note.get("hiddenLetter")
    if isinstance(hidden, dict) and isinstance(hidden.get("at"), int):
        hidden["at"] = to(hidden["at"])
    return True


def moved_breaks(breaks, old, new):
    """The line ends `breaks` of the clue text `old` (clue.breaks) as they stand in `new`, a rewording of it: each keeps
    the words before it, or where those changed the words after it; one with neither goes."""
    out, said, ends = [], new.split(), [m.end() for m in re.finditer(r"\S+", new)]
    for b in breaks:
        before, after = old[:b].split(), old[b:].split()
        if said[:len(before)] == before:
            k = len(before)
        elif after and said[-len(after):] == after:
            k = len(said) - len(after)
        elif not after:
            k = len(said)
        else:
            continue
        if k:
            out.append(ends[k - 1])
    return out


def collapse_entry_spaces(entry):
    """Cut each run of spaces in `entry`'s clue text to one, in place, and
    move what points into the text with it (rewrite_entry). Whether
    anything changed."""
    text = ((entry.get("clue") if isinstance(entry.get("clue"), dict) else None) or {}).get("text")
    if not isinstance(text, str) or "  " not in text:
        return False
    return rewrite_entry(entry, _space_map)


def clue(printed, **keys):
    """A clue object from a printed line plus its other keys (separators,
    italics, missing, ...); empty values are left out. A run of spaces in
    the words is cut to one (collapse_spaces)."""
    text, enumeration = split(printed, paired=bool(keys.get("pairedCount")))
    text, italics = collapse_spaces(text, keys.get("italics"))
    if "italics" in keys:
        keys = {**keys, "italics": italics}
    out = {"text": text, "enumeration": enumeration, **keys}
    out["italics"] = clip_italics(out.get("italics"), text)
    return {k: v for k, v in out.items() if v not in (None, "", [], {}, False)}


def clip_italics(italics, text):
    """Italic spans cut to the words: a span the paper ran over the space
    before the enumeration ends where the words do."""
    n, out = len(text or ""), []
    for r in italics or ():
        end = min(r["at"] + r["length"], n)
        if end > r["at"]:
            out.append({"at": r["at"], "length": end - r["at"]})
    return out


def comma_misread(enum, cells):
    """`enum` with each ";" read as the "," it is when its counts fill
    `cells` (the light's, or its linked lights' together): a scan's comma
    with a speck under it ("6;3" over YELLOW SEA's nine squares). A ";"
    whose counts do not fill the light is the paper's own, two answers'
    counts in one bracket (the Guardian's "7;8" over a 7-letter light when
    each clue leads to two solutions), and stays."""
    if enum and ";" in enum and cells and sum(counts(enum)) == cells:
        return enum.replace(";", ",")
    return enum


def semicolon_misread(clue, cells):
    """The enumeration of `clue` when it holds a ";" that comma_misread()
    reads as a comma, else None: the write gate refuses it, as no word
    break is drawn for a ";" (separators)."""
    enum = clue.get("enumeration")
    return enum if comma_misread(enum, cells) != enum else None


def printed(clue):
    """The clue as a solver reads it: its words, then "(enumeration)"."""
    text, enumeration = clue.get("text", ""), clue.get("enumeration")
    if not enumeration:
        return text
    return f"{text} ({enumeration})" if text else f"({enumeration})"


#: A closing count that offers two cuttings of one total, "(3, 3 or 6)", "(4/2, 2)": no `enumeration` holds both.
#: A comma may stand before the "or", "(2, 3, or 3, 2)", and a note on the words before the cuttings, "(two words\u20145, 5 or 4, 6)".
ALTERNATIVE_COUNT = re.compile(
    r"\s*\(\s*(?:(?:two|three|four|five|six) words[\s,.:;\-\u2013\u2014]+)?"
    r"(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*(?:\s*(?:(?:,\s*)?\bor\b|/)\s*\d{1,2}(?:\s*[,\-]\s*\d{1,2})*)+)\s*\)(?=[.?!]?$)",
    re.IGNORECASE)


def alternative_total(m):
    """The total of an ALTERNATIVE_COUNT match whose cuttings differ and add up alike, else None: "3/5", one count with a
    stroke between its words (Cryptic 25193), offers no choice."""
    parts = [part.strip(" ,") for part in re.split(r"\bor\b|/", m[1])]
    cuts = [tuple(map(int, re.findall(r"\d+", part))) for part in parts]
    # "5, 3 or 5-3": the same numbers parted two ways, which "or" offers and a stroke does not
    ways = {re.sub(r"\s", "", part) for part in parts} if re.search(r"\bor\b", m[1]) else set(cuts)
    return sum(cuts[0]) if len({sum(cut) for cut in cuts}) == 1 and len(ways) > 1 else None


def either_or_kept(clue, totals=()):
    """True when the clue keeps an either-or count on its words in the stored form: `pairedCount`, no `enumeration`, and
    either cutting fills the light or its group (`totals`). Nothing is to be split off it."""
    if not clue.get("pairedCount") or "enumeration" in clue:
        return False
    m = ALTERNATIVE_COUNT.search(clue.get("text") or "")
    return bool(m) and alternative_total(m) in set(totals) - {None}


#: A closing bracket of two counts, one for each of two answers, the light taking one: "(10; 10)", "(7:6)",
#: "(5, 3: 5, 4)", "(7, 6)". Two bare numbers divided by a "," or "-" are also one count, so only a light they do not
#: fill makes them two.
_CUT = r"\d{1,2}(?:\s*[,\-]\s*\d{1,2})*"
TWO_ANSWERS = re.compile(rf"\s*\(\s*(?:({_CUT})\s*[;:]\s*({_CUT})|(\d{{1,2}})\s*[,\-]\s*(\d{{1,2}}))\s*\)(?=[.?!]?$)")


def one_of_two(text, totals):
    """The total of `totals` (the light's, its group's) that one of the two counts closing `text` (TWO_ANSWERS) fills,
    where all its numbers together fill none, else None."""
    m, totals = TWO_ANSWERS.search(text or ""), set(totals) - {None}
    if not m or sum(counts(m[0])) in totals:
        return None
    return next((n for part in m.groups() if part and (n := sum(counts(part))) in totals), None)


def two_answers_kept(clue, totals=()):
    """True when the clue keeps the counts of two answers on its words in the stored form: `pairedCount`, no
    `enumeration`, and one of the two fills the light or its group (`totals`). Nothing is to be split off it."""
    return bool(clue.get("pairedCount") and "enumeration" not in clue and one_of_two(clue.get("text"), totals))


#: Two words clued one after the other, each closed by its own count: "gymnast (7); concur (5)." (Listener 1210).
WORD_BY_WORD = re.compile(r"^[^();]*[^\W\d_][^();]*\((\d{1,2})\);[^();]*[^\W\d_][^();]*\((\d{1,2})\)\.?$")


def word_by_word(clue, totals=()):
    """The counts of the two words a clue clues one after the other (WORD_BY_WORD), kept on its words in the stored form,
    `pairedCount` and no `enumeration`, when the light or its group (`totals`) is no longer than either word; else (). Only a
    page that says its lights are what two words have in common has them (source_rows.count_altered's "common")."""
    m = clue.get("pairedCount") and "enumeration" not in clue and WORD_BY_WORD.search(clue.get("text") or "")
    two = tuple(map(int, m.groups())) if m else ()
    return two if two and any(0 < n <= min(two) for n in set(totals) - {None}) else ()


def figure_kept(clue, totals=()):
    """True when the clue is marked `pairedCount` with no `enumeration` and ends in one bracketed digit that is the length
    of neither its light nor its group (`totals`): the print means something else by it, such as the answer's digit total
    (Listener 3652's "H,F,H,F,H (2)" on a light of five). With no `totals` to judge by, False."""
    if not clue.get("pairedCount") or "enumeration" in clue:
        return False
    m = re.search(r"\((\d)\)$", clue.get("text") or "")
    return bool(m and set(totals) - {None}) and int(m[1]) not in totals


def counts(enumeration):
    """The letter counts an enumeration prints: "2-3,4" -> [2, 3, 4]."""
    return [int(n) for n in re.findall(r"\d+", enumeration or "")]


def structure_lost(was, now):
    """Whether the enumeration `now` is the held `was` with word breaks
    lost: the same letters in fewer parts ("4-4" to "8", "2,3,2,3,2" to
    "5,7"). A lone count over breaks is most often the print's over the
    corpus's guessed breaks (CATCHUP "(7)"); other breaks, a neighbour's
    count (tools/audit_updates.py's g:enum-structure)."""
    a, b = counts(was), counts(now)
    return bool(a and b) and sum(a) == sum(b) and len(b) < len(a)


def answer_breaks(enum, answer, is_word):
    """Whether the answer bears out `enum`'s word breaks: cut at its counts,
    each piece is a word `is_word` knows, and the whole run together is not
    ("6,4" over SHANTYTOWN would need "shantytown" unknown). A reread's count
    that drops breaks the answer bears out is the reread's slip; one that
    drops breaks it does not ("4,3" over ASKANCE) may be the fix."""
    letters = re.sub(r"[^a-z]", "", (answer or "").lower())
    parts = counts(enum)
    if not letters or len(parts) < 2 or sum(parts) != len(letters):
        return False
    pieces, at = [], 0
    for n in parts:
        pieces.append(letters[at:at + n])
        at += n
    return all(is_word(p) for p in pieces) and not is_word(letters)


def unsplit(clue, totals=()):
    """True when a clue's text still ends in an enumeration it should have
    handed to `enumeration` (the write gate refuses these).

    With no enumeration key, any trailing count is one. With one, the text
    holds a second copy of it, recognised by a total that is the light's, its
    linked group's, or the stored enumeration's (`totals`): "Set meal (5,1'4)"
    over "5,5". A bracket whose numbers are no such total is the clue's own
    words ("... (1917)", "... (500)") and stays."""
    if (either_or_kept(clue, totals) or figure_kept(clue, totals) or word_by_word(clue, totals)
            or totals and bracketed_pointer(clue.get("text"), totals)):
        return False
    m = _tail(clue.get("text") or "")
    if m and m.group(1) and (_paired(m) or clue.get("pairedCount")) and "enumeration" in clue:
        return False
    enum = split(clue.get("text", ""))[1]
    if enum is None:
        return False
    if "enumeration" not in clue:
        return True
    return sum(counts(enum)) in {*totals, sum(counts(clue["enumeration"]))}


#: A bracket at a clue's end holding figures and the marks between them and nothing else, or nothing at all
#: ("(37)", "(3, 2,3,7)", "(3,6 45)", "(4, )", "()"), with the specks a scan leaves after it.
_LEFT = re.compile(r"\s*\(\s*([\d\s,.;\-\u2013\u2014'\u2019/]*)\)\W{0,2}$")
#: The most digits one part of a printed count can have: a part is a word's length.
COUNT_PART_DIGITS = 2


def _sums(figure):
    """The totals a run of digits makes when each part is one or two of them (a comma lost between the parts):
    "910" is 9,10 (19) or 9,1,0 (10) or 91,0 (91)."""
    reach = {0: {0}}
    for i in range(1, len(figure) + 1):
        reach[i] = {r + int(figure[j:i]) for j in range(max(0, i - COUNT_PART_DIGITS), i) for r in reach[j]}
    return reach[len(figure)]


#: The lines a page prints with no count of their own ({puzzle id: {light: what the page was seen to print there}}).
UNCOUNTED = Path(__file__).resolve().parent / "data" / "uncounted_clues.json"


@functools.cache
def uncounted_lines(path=UNCOUNTED):
    """The rows of `path` (UNCOUNTED)."""
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else {}


def quoted_line(seen):
    """The line an uncounted_clues.json row quotes whole, count and all ('the line reads "Theme-word B (6). Variations 26 (4)
    and 28 (6)"'), or None: the bracket it ends on is another light's count, not the clue's own."""
    m = re.search(r'line reads "(.*\(\d+\))"', seen or "")
    return m and m[1]


def ends_uncounted(pid, light, text, table=None):
    """Whether `text`, the clue of `light` in puzzle `pid`, is the line its uncounted_clues.json row quotes whole
    (quoted_line), letter for letter: the bracket at its end stays in the words. Any other text, a cut or misread copy of
    the line too, is read as ever. left_count, source_rows.mend_left_counts and puzzle_integrity's SHAPE check all ask here."""
    line = quoted_line(((uncounted_lines() if table is None else table).get(pid) or {}).get(light))
    return bool(line) and " ".join((text or "").split()) == " ".join(line.split())


#: A preamble that names a function of two or more numbers: "F (x, y) is a function of x and y" (Listener 1328).
_FUNCTION = re.compile(r"\b([A-Za-z]) ?\([a-z](?:, ?[a-z])+\) is a function of\b")


def ends_on_function(text, preamble):
    """Whether clue `text` ends on a value of the function `preamble` names, "F (6, 1)": the bracket holds the numbers
    the function is of, and no count."""
    named = _FUNCTION.search(" ".join((preamble or "").split()))
    return bool(named and re.search(rf"(?<!\w){named[1]} ?\(\d+(?:, ?\d+)+\)[\])]*$", text or ""))


#: A figure in a bracket that the clue's closing quote shuts in with the words ("stark ----' (8)\" (13)").
QUOTED_COUNT = re.compile(r"\((\d{1,2})\)[\"'\u2019\u201d]+")


def quoted_count(text, count):
    """[the last token] of a clue that ends on a bracketed figure inside its closing quote, before the printed `count`
    of its own and another number than it: the words' own, as the setter quotes a line with a gap. Else []."""
    last = (text.split() or [""])[-1]
    m = QUOTED_COUNT.fullmatch(last)
    return [last] if m and count and int(m.group(1)) != sum(counts(count)) and \
        re.search(r"[\"'\u2018\u201c]", text[:-len(last)]) else []


def left_count(text, totals=(), at=(None, None), printed=()):
    """`text` cut of the count a scan reader left on it, or None when it holds none. A scanned clue ends at its
    own printed count, and the count has its own key, so a trailing bracket of figures (or of nothing: a count
    lost to "()") is that count, whether the reader lost a comma ("(74)" for "7,4"), a digit ("(37)") or the
    count's tail ("(6,2,7,5,2,)"): it fits no light, yet it is no part of the words. A bracket holding words is
    the clue's and stays ("(2 words)", "(see 4)", "(?)"), and so does one of dashes alone. A figure of more
    digits than a word has letters (a year, a quantity: "(1917)", "(500)", "(1888-1976)") stays unless its digits,
    cut into parts of one or two with the commas lost, fill one of `totals` (the light's, its group's) together:
    "(910)" is 9,10 over nineteen squares. Text with no letter before the bracket is no clue's words and is
    left to the caller. `at`, (puzzle id, light): a line the page was seen to end on another light's count keeps it
    (ends_uncounted). `printed`: the clue's `asPrinted`; a bracket among them that a closing
    quote shuts in is the words'."""
    if printed and (last := (text or "").split()[-1:]) and last[0] in printed and last[0][-1] in "\"'\u2019\u201d":
        return None
    if ends_uncounted(*at, text) or totals and bracketed_pointer(text, totals):
        return None
    m = _LEFT.search(text or "")
    if not m:
        glued = glued_count(text, totals)
        return glued[0] if glued else None
    words = text[:m.start()].rstrip()
    if not re.search(r"[^\W\d_]", words):
        return None
    figures = re.findall(r"\d+", m.group(1))
    if not figures and re.search(r"[\u2013\u2014-]", m.group(1)):
        return None
    if any(len(f) > COUNT_PART_DIGITS for f in figures):
        reach = {0}
        for f in figures:
            reach = {a + b for a in reach for b in _sums(f)}
        if not reach & set(totals):
            return None
    return words


#: A count whose "(" was lost, or read as a glyph, with its ")" kept, glued after the last word ("wordl7)" for
#: "word (7)", "word 7)"): the figures, after a letter, with nothing opened before them to close.
_GLUED = re.compile(r"(?<=[^\W\d_])\s?(?:[|!\[{]\s?)?(\d{1,2}(?:\s*[,.\-]\s*\d{1,2})*)\s*\)\W{0,2}$")


def glued_count(text, totals=()):
    """(words, the count spelt as enumeration stores it) when `text` ends in a count that lost its opening bracket
    and stands glued to the last word ("wordl7)", "word 7)", "word17)" for "(7)": the bracket read as an l, a 1 or
    nothing), else None. With no bracket opened to anchor it, the figures must fill one of `totals` (the light's,
    its group's), the way a count does: a ")" closing a bracket the words opened ("(Othello, Act 4)") is no count,
    nor is a figure that fills no light. A glyph standing against the last letter ("wordl") stays on the word:
    it may be the word's own letter, and the clue is read again for it, not guessed here."""
    m = _GLUED.search(text or "")
    if not m:
        return None
    words = text[:m.start()].rstrip()
    if words.count("(") > words.count(")") or not re.search(r"[^\W\d_]", words):
        return None
    figure = m.group(1)
    for printed in (figure, re.sub(r"^1(?=\d)", "", figure)):
        if counts(printed) and sum(counts(printed)) in set(totals):
            return words, _spelling(printed)
    return None


#: A clue's own brackets while its count is parsed off the line: two characters no page prints.
_BRACKETS, _HELD_BRACKETS = "()", "\ue000\ue001"


def hide_brackets(text):
    """`text` with its brackets out of the count parser's sight; show_brackets puts them back."""
    return text.translate(str.maketrans(_BRACKETS, _HELD_BRACKETS))


def show_brackets(text):
    return text.translate(str.maketrans(_HELD_BRACKETS, _BRACKETS))


#: The count a typed clue ends with: an apostrophe ("5'1,4") and a colon ("3,2,6:4,2,3") are marks a paper prints, and a
#: stop or dots of omission the print sets inside the bracket, "(7.)", "(4,3,6 ...)", are no part of it. A dash may
#: follow a comma (FORM).
COUNT = re.compile(r"\s*\(\s*(\d{1,2}(?:\s*(?:,\s*-|[,\-:'\u2019])\s*\d{1,2})*)\s*(?:\.(?:\s?\.\s?\.)?|\u2026)?\s*\)$")


def unclosed_count(text):
    """(words, count) of a line ending in a count whose ")" the print lost, "snake-bite (6-4", else None. The count stands
    only where it fills the clue's light, which the caller checks."""
    opened = re.search(r"\([^()]*$", text or "")
    m = opened and COUNT.match(text + ")", len(text[:opened.start()].rstrip()))
    if not m or not text[:m.start()].strip():
        return None
    return text[:m.start()].rstrip(), re.sub(r"\s", "", m.group(1))
