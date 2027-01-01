"""English punctuation no clue's print breaks, found and mended in OCR text.

Each rule below is a mark a reader made, not the setter: hand-read samples
of the OCR channels' clues (provenance.OCR_CHANNELS) found every hit an
error. faults() names them; mend() mends the ones whose fix is certain and
leaves the rest for a re-read (edition_commit.strayed makes the edition
due). An unpaired bracket is ocr_clues.bled's, not this module's.

  - a stop glued to the next word ("by.clever", "over.a", "in.Carroll's"),
    save a web address ("theguardian.com") and initials ("e.g", "Ph.D"):
    mended to a space when the words either side are dictionary words
    (or the next is "a") and the next is lower case, and to ". " after an abbreviation ("etc.require");
    before a capital, to a space after a word no sentence ends on
    ("of.Scotland") or a clue's capitalised first word ("Forever.Amber"),
    and to ". " after a title ("Mr.Quiverful"); else it stands ("Ursa.Minor",
    "Indo.European", "Bull.The");
  - two apostrophes for a double quote (''Master Spy''): mended to '"'
    when the clue's double quotes then pair, save one beside another quote;
    a word's "''s" ("sight''s") is mended to "'s"; a "''" paired with a
    single "'" ("'The Planets''", "''fits are violent'") is mended to "'"
    when the clue's quote marks open and close in turn, save beside a
    clipped word ("''coz of monster'");
  - two marks in a row (",,", ",.", ";:", "boxer.,"), save an ellipsis and
    an abbreviation's stop ("etc.,"): a doubled mark mended to one, a stop
    after a comma, semicolon or colon (or after a word's own stop before
    one) dropped; a comma read with a ; or : beside it (";," ",:") mended
    to the comma; two different marks of ; : stand for the re-read;
  - a comma with a space before it and none of the words' marks around it
    ("Gaping , mouth", "the ,message"): the comma may stand for a lost
    dash, so in a quotation clue (quotation: '"', "(Milton)") it is the
    left-out word's dash lost before its comma ("the key of the , my
    friend" to "the key of the —, my friend"); elsewhere no mend.

A space before ? ! ; : is the old Times's own setting, and an odd count of
double quotes is a quote spanning clues or a seconds mark (4'33"): neither
is a rule.

A mend that leaves its clue one the write gate refuses (gate_refuses) is
not made on a filed clue (unmend_refused): the held words pass as they are.
"""
import copy
import re

#: Endings after a stop that make a web address, not two words.
WEB = {"com", "net", "org", "co", "uk", "tv", "eu", "io", "gov", "edu", "info", "biz", "ac", "fm", "me", "ie", "au", "de", "fr"}
#: Words written with a stop that a word may follow: "etc. require".
ABBREVIATIONS = {"etc", "viz", "esp", "approx", "incl", "cf", "vs", "op", "cit", "no", "nos", "st", "mr", "mrs", "ms",
                 "dr", "co", "ltd", "inc", "vol", "pp", "ed", "eds", "fig", "ch", "sq", "rev", "hon", "rt", "sr", "jr",
                 "bros", "gen", "col", "capt", "lt", "sgt", "prof", "abbr", "misc", "cont", "max", "min", "ft", "ad", "bc",
                 "am", "pm", "ie", "eg", "nb", "ps", "pt", "mt", "anag"}

#: Titles written with a stop before a name: "Mr. Quiverful".
TITLES = {"mr", "mrs", "ms", "dr", "st", "no", "prof", "capt", "lt", "sgt", "mt"}
#: Words no sentence ends on, so a stop glued after one ends no sentence.
NO_SENTENCE_END = {"the", "an", "of", "for", "and", "with", "into", "from", "which", "at", "by"}
#: Words a second sentence opens on: "Stop.Then go" may be "Stop. Then go".
SENTENCE_OPENERS = set("""the a an then it he she they we you i this that these those there here but so
    now what how why who where when if and or not no yes all one his her its our their my your in on at to
    for with as is was do does did let just still yet""".split())

GLUED_STOP = re.compile(r"(?<![\w.'@/])([A-Za-z]{2,})\.([A-Za-z][a-z]*)\b(?![.@/]\w)")
#: The two-letter-stop abbreviations ("e.g.", "i.e.") as (the letter before the stop, the letters after it): a word the
#: readers ran one of into ("withe.g", "frome.g", "Artiste.g", "thati.e").
LOST_SPACE_ABBR = {("e", "g"), ("i", "e")}
#: Not "''Tis": a quote's mark before the clipped word's own apostrophe, as print sets it.
TWO_APOSTROPHES = re.compile(r"''(?!(?:[Tt](?:is|was|were|will|would|wixt)|[Ee]re)\b)")
#: Words print shortens with a stop that no reader's speck makes of a word: "11 ac., but", "13 dn., perhaps", "et al., a".
#: Only a comma or colon after them is asked about here; ABBREVIATIONS' other rules (a stop glued to a word) are not theirs.
SHORTENED = {"ac", "dn", "al", "jnr", "snr", "rd", "lb", "lbs", "oz", "macb", "jan", "feb", "aug",
             "sept", "oct", "nov"}


#: A measure's short form that is also a word, or a slip of one, without its figure: print's only after a figure or a
#: "sq." or "cu." ("1/100 sq. in., approximately", "6 in., say"; not "come in., perhaps").
MEASURES = {"in", "ins", "yd", "yds", "mi", "mls", "gal", "gall", "gals", "cwt", "hr", "hrs", "mins", "sec", "secs",
            "cm", "mm", "km", "kg", "gm", "gms", "ml", "qt", "qts", "pts", "fl", "cu", "chs", "fur"}
MEASURED = re.compile(r"(?:\d|[\u00bc-\u00be]|\b(?:sq|cu|fl)\.)\s?$", re.I)


def _shortened(word, before=""):
    """Whether `word` keeps its stop before a comma or colon: an abbreviation, a measure after its figure (`before`: the
    text up to the word), or a numeral of a play or king ("Henry IV., Pt. I.")."""
    if word.lower() in MEASURES and MEASURED.search(before):
        return True
    return word.lower() in ABBREVIATIONS | SHORTENED or re.fullmatch(r"(?=[IVX]{2})X{0,3}(?:IX|IV|V?I{0,3})", word) is not None


TWO_MARKS = re.compile(r"[,;:][,;:]|[,;:]\.(?!\.)|(?<![\w.])([A-Za-z]{2,})\.(?=[,;:])")
SPACED_COMMA = re.compile(r"(?<=[A-Za-z]) ,(?=[ A-Za-z]|$)")
#: Marks a reader made of a speck: a middle dot (print only as the raised point between figures, "$0·01"), a stop standing
#: alone between two words ("grey . donkey"), two stops at a clue's start or
#: end (a leader or trailer: ".. and 5", "dive ..": dashes.py leaves ".." in
#: the middle alone), and the stop after a lone "a" ("for a. child"; not "M.A. or").
MIDDLE_DOT = re.compile(r"(?!(?<=\d)·\d) ?· ?")
LONE_STOP = re.compile(r"(?<=\S) \.(?= \S)")
DOUBLE_STOP = re.compile(r"^\.\.(?![.…])|(?<![.…])\.\.$")
ARTICLE_STOP = re.compile(r"(?<![\w.])(?<!\b[A-Z]\. )[Aa]\.(?= [a-z])")
#: A space a reader lost after a mark no print sets against the next word: a comma
#: after a word ("saw I,never felt,a", "No,I'm"; not figures, "1,000", nor letters, "A,B"), a closing double
#: quote before its source's bracket ('howling"(Hamlet)', 'provoke"(Pope)'), and a
#: double quote closed after a mark, its opener before it ('"... policemen,"or'). 10-28: the
#: unfiled Gale Times clues blanked "a stray mark inside a word" so, the other
#: readers of each printing the space ("felt, a", 'provoke" (Pope)').
GLUED_COMMA = re.compile(r"(?<=[A-Za-z]{2}),(?=[A-Za-z])|(?<=[A-Za-z]),(?=[A-Za-z]{2})")
GLUED_SOURCE = re.compile(r"(?<=[A-Za-z.,;:!?])[\"”](?=\([A-Z])")
GLUED_CLOSER = re.compile(r"(?<=[A-Za-z][,.;:!?])[\"”](?=[A-Za-z])")


#: A quotation's source closing a clue: '(Dickens)', "(M. for M.)", '(Henry V )'; not "(anag.)".
ATTRIBUTION = re.compile(r"\((?!anag)[A-Z][^()]*\)[\s:;,.\-—]*$")


def quotation(text):
    """Whether the clue `text` quotes a work: a double quote in it, or a
    source in brackets at its end ("(Milton)")."""
    return '"' in text or "“" in text or "”" in text or bool(ATTRIBUTION.search(text))


def _glued(m):
    """Whether the GLUED_STOP match `m` is two words, not an address or initials."""
    before, after = m[1], m[2]
    if after.islower() and after in WEB:
        return False
    return not (after[:1].isupper() and len(after) == 1)


def spaced_commas(text):
    """The word before each comma `text` sets a space before ("Don – ah , he's": ["ah"])."""
    return [re.search(r"[A-Za-z]*$", text[:m.start()])[0].lower() for m in SPACED_COMMA.finditer(text)]


def faults(text, capitals=True):
    """[(rule, snippet)] for each punctuation fault in `text`, in order;
    none where a crop showed the print sets these very words (source_rows.seen_print).
    Without `capitals`, not a stop glued to a capital ("Bull.The"), which
    may end a sentence: its mend is a space after it, not its loss."""
    import source_rows
    text = text or ""
    out = []
    if source_rows.seen_print(text):
        return out
    for m in GLUED_STOP.finditer(text):
        if _glued(m) and (capitals or m[2].islower()):
            out.append((m.start(), "a stop glued to the next word", m.group()))
    for m in TWO_APOSTROPHES.finditer(text):
        out.append((m.start(), "two apostrophes for a double quote", text[max(0, m.start() - 8):m.end() + 8]))
    for m in TWO_MARKS.finditer(text):
        if m[1] and _shortened(m[1], text[:m.start()]):
            continue
        out.append((m.start(), "two marks in a row", text[max(0, m.start() - 8):m.end() + 8]))
    for m in SPACED_COMMA.finditer(text):
        out.append((m.start(), "a space before a comma", text[max(0, m.start() - 8):m.end() + 8]))
    return [(why, snip.strip()) for _, why, snip in sorted(out)]


#: A quote mark of one or two apostrophes not inside a word ("Lady's").
QUOTE_MARK = re.compile(r"''?")


#: Words clipped with an apostrophe that may follow a quote's opener:
#: "''coz of monster'" is "'" and "'coz", not a stray mark.
CLIPPED = {"coz", "cos", "cause", "em", "tis", "twas", "twere", "n", "til", "ere", "bout", "neath", "un", "ow"}


def _clipped(text, a, b):
    """Whether the quote pair `a`, `b` (QUOTE_MARK spans) holds a word's own
    apostrophe beside a mark: an opener before a clipped word ("'coz",
    "'ole" for "hole") or a closer after one ("huntin'" for "hunting")."""
    import ocr_clues
    first = re.match(r"[A-Za-z]+", text[a[1]:])
    last = re.search(r"[A-Za-z]+$", text[:b[0]])
    if first:
        w = first.group().lower()
        if w in CLIPPED or not ocr_clues.is_word(w) and ocr_clues.is_word("h" + w):
            return True
    if last:
        w = last.group().lower()
        if w.endswith("in") and not ocr_clues.is_word(w) and ocr_clues.is_word(w + "g"):
            return True
    return False


def _single_pairs(text):
    """[(start, end, "'")] for each "''" that pairs with a single "'":
    "'The Planets''" and "''fits are violent'" are single quotes. Only when
    every quote mark of the clue outside a word opens or closes in turn
    (an opener after a space or the clue's start, a closer before one or
    its end), no double quote among them: a plural's "boys'" or a "'n'"
    breaks the turn and leaves the clue for the re-read."""
    if '"' in text:
        return []
    marks = []
    for m in QUOTE_MARK.finditer(text):
        left = text[m.start() - 1] if m.start() else " "
        right = text[m.end()] if m.end() < len(text) else " "
        if left.isalnum() and right.isalnum():
            if m.group() == "'":
                continue  # a word's own: "Lady's", "don't"
            return []
        opens = not left.isalnum() and left not in ".,;:!?" and not right.isspace()
        closes = not right.isalnum() and not left.isspace()
        if opens == closes:
            return []
        marks.append((m.start(), m.end(), opens))
    if not marks or len(marks) % 2 or any(o != (i % 2 == 0) for i, (_, _, o) in enumerate(marks)):
        return []
    out = []
    for a, b in zip(marks[::2], marks[1::2]):
        widths = {a[1] - a[0], b[1] - b[0]}
        if _clipped(text, a, b):
            continue
        if widths == {1, 2}:
            two = a if a[1] - a[0] == 2 else b
            out.append((two[0], two[1], "'"))
        elif widths == {2}:
            out += [(a[0], a[1], '"'), (b[0], b[1], '"')]
    return out


def _edits(text):
    """[(start, end, replacement)] of each certain mend in `text`, in order,
    none overlapping."""
    import ocr_clues
    out = []
    for m in GLUED_STOP.finditer(text):
        if not _glued(m):
            continue
        dot = m.start() + len(m[1])
        if (m[1][-1:].lower(), m[2]) in LOST_SPACE_ABBR and len(m[1]) > 2 and ocr_clues.is_word(m[1][:-1].lower()):
            # "withe.g." is "with e.g.": the print sets the abbreviation after a thin space the readers lose, so the
            # run's last letter is the abbreviation's own and the space goes before it (any paper's clue).
            out.append((dot - 1, dot - 1, " "))
            continue
        if not m[2].islower():
            # A capital after the stop may open a sentence ("Bull.The"),
            # save after a title ("Mr.Quiverful": a space after the stop),
            # a word no sentence ends on ("of.Scotland") or a clue's
            # capitalised first word ("Forever.Amber"): a space for the stop.
            if m[1].lower() in TITLES:
                out.append((dot + 1, dot + 1, " "))
            elif m[1] in NO_SENTENCE_END or m.start() == 0 and m[1].istitle() \
                    and m[1].lower() not in ABBREVIATIONS and ocr_clues.is_word(m[1].lower()) \
                    and m[2].lower() not in SENTENCE_OPENERS:
                out.append((dot, dot + 1, " "))
            continue
        if m[1].lower() in ABBREVIATIONS:
            out.append((dot + 1, dot + 1, " "))
        elif (m[1].islower() or m[1].istitle()) and ocr_clues.is_word(m[1].lower()) \
                and (m[2] == "a" or ocr_clues.is_word(m[2])):
            out.append((dot, dot + 1, " "))
    quotes = []
    for m in TWO_APOSTROPHES.finditer(text):
        left = text[m.start() - 1] if m.start() else " "
        right = text[m.end()] if m.end() < len(text) else " "
        if left.isalpha() and re.match(r"s\b", text[m.end():]):
            out.append((m.start(), m.end(), "'"))  # a word's "'s": "Welshman''s"
            continue
        if left in "'\"" or right in "'\"" or left.isalnum() and right.isalnum():
            continue
        quotes.append((m.start(), m.end(), '"'))
    # Only when the clue's double quotes then pair: one "''" closing a
    # single quote ("'Kill''") is no double quote.
    if (text.count('"') + len(quotes)) % 2 == 0:
        out += quotes
    else:
        out += _single_pairs(text)
    for m in TWO_MARKS.finditer(text):
        s = m.group()
        glued = m.end() + (1 if m[1] else 0) < len(text) and text[m.end() + (1 if m[1] else 0)].isalnum()
        if m[1]:
            if not _shortened(m[1], text[:m.start()]) and not glued:
                out.append((m.end() - 1, m.end(), ""))
        elif s[0] == s[1]:
            out.append((m.start() + 1, m.end(), " " if glued else ""))
        elif s[1] == ".":
            out.append((m.start() + 1, m.end(), " " if glued else ""))
        elif "," in s and m.start() and text[m.start() - 1].isalnum() and not quotation(text):
            # A comma read with a speck beside it (";," ",:") after a word:
            # the print's mark is the comma (10-28: every hand-read Times
            # clue so, "an odd cove;, quietly", "him,; I'd pass", "water,:
            # perhaps"). Not in a quotation, whose left-out word's dash
            # reads as a mark beside its own ("bold and,; laugh to scorn"
            # for "bold, and —; laugh").
            out.append((m.start(), m.end(), ", " if glued else ","))
    if quotation(text):
        # A quotation clue's word left out for the answer is printed as a
        # dash ("the key of the —, my friend"); a reader that loses the
        # dash leaves its comma spaced ("the key of the , my friend").
        for m in SPACED_COMMA.finditer(text):
            glued = m.end() < len(text) and text[m.end()].isalnum()
            out.append((m.start() + 1, m.end(), "—," + (" " if glued else "")))
    for m in MIDDLE_DOT.finditer(text):
        lone = m.start() == 0 or m.end() == len(text) or text[m.end()] in "?!,.;:)"
        out.append((m.start(), m.end(), "" if lone else " "))
    for m in LONE_STOP.finditer(text):
        out.append((m.start(), m.end(), ""))
    for m in DOUBLE_STOP.finditer(text):
        out.append((m.start(), m.end(), "…"))
    for m in ARTICLE_STOP.finditer(text):
        out.append((m.end() - 1, m.end(), ""))
    for rule in (GLUED_COMMA, GLUED_SOURCE, GLUED_CLOSER):
        for m in rule.finditer(text):
            # A closer only after its opener: 'of."My Fair Lady"' opens one (filed FT 1981 29A).
            if rule is GLUED_CLOSER and sum(text[:m.start()].count(q) for q in '"“”') % 2 == 0:
                continue
            out.append((m.end(), m.end(), " "))
    out.sort()
    kept = []
    for e in out:
        if not kept or e[0] >= kept[-1][1] and e[0] != kept[-1][0]:
            kept.append(e)
    return kept


def mend(text):
    """(`text` with each certain mend made, [new offset of each old offset
    0..len(text)])."""
    text = text or ""
    at, built, k = [], "", 0
    for start, end, rep in (_edits(text) if text else []) + [(len(text), len(text), "")]:
        while k < start:
            at.append(len(built))
            built += text[k]
            k += 1
        while k < end:
            at.append(len(built))
            k += 1
        built += rep
    at.append(len(built))
    return built, at


def mended(text):
    """`text` with each certain mend made (mend)."""
    return mend(text)[0]


def mend_entry(entry):
    """Make `entry`'s clue text's certain mends in place, its italics and
    annotation moved with them (enumeration.rewrite_entry), its prose
    mended alike. Whether anything changed."""
    import enumeration
    if not enumeration.rewrite_entry(entry, mend):
        return False
    note = entry.get("annotation") if isinstance(entry.get("annotation"), dict) else {}
    prose = note.get("explanation")
    if isinstance(prose, str):
        note["explanation"] = mended(prose)
    elif isinstance(prose, list):
        note["explanation"] = [mended(t) if isinstance(t, str) else t for t in prose]
    return True


def mend_puzzle(puzzle):
    """{light: its clue now} for each clue of `puzzle` mend_entry changed,
    in place. A clue the mends would leave one the write gate refuses (gate_refuses:
    "one . , owner" to "one , owner") stays as it was (unmend_refused)."""
    from groups import entry_id
    before = {entry_id(e): copy.deepcopy(e) for e in puzzle.get("entries") or () if "number" in e and "direction" in e}
    return unmend_refused(puzzle, before, {entry_id(e): e["clue"]["text"]
                                           for e in puzzle.get("entries") or () if mend_entry(e)})


def gate_refuses(clue):
    """Whether puzzle_integrity's write gate refuses `clue` as a changed OCR clue: a fault
    (check_new_punctuation), a run of spaces (check_new_spaces) or the page's text (check_new_bleed)."""
    import ocr_clues
    text = clue.get("text") if isinstance(clue, dict) else None
    return bool(text) and bool(faults(text) or "  " in text or ocr_clues.bled(text, clue.get("asPrinted") or ()))


def unmend_refused(puzzle, before, mended):
    """`mended` ({light: its clue now}) less each light whose mended clue the write gate refuses
    (gate_refuses), that entry of `puzzle` put back as `before` ({light: the entry before}) holds
    it, in place. A certain mend that leaves a fault ("one . , owner" to "one , owner") or the
    page's text ("(7,.4) Original" to "(7, 4) Original") changes a held clue into one the gate
    refuses as new, and the write goes whole, its answers with it; the held words as they were pass
    and stay for the re-read. 10-25: 17 Times grids' answers refused so."""
    from groups import entry_id
    out = dict(mended)
    for e in puzzle.get("entries") or ():
        if "number" not in e or "direction" not in e:
            continue
        lid = entry_id(e)
        if lid in out and lid in before and gate_refuses(e.get("clue")):
            e.clear()
            e.update(copy.deepcopy(before[lid]))
            del out[lid]
    return out


def faulted(puzzle):
    """The lights of `puzzle` whose clue text faults() flags."""
    from groups import entry_id
    return {entry_id(e) for e in puzzle.get("entries") or ()
            if faults(((e.get("clue") if isinstance(e.get("clue"), dict) else None) or {}).get("text"))}
