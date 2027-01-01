"""Two neighbouring columns' lines laid as one clue: the check a scan's reader (tools/file_archive_org_puzzles.py)
and the write gate (puzzle_integrity.check_new_interleaved) share.

A module of its own because every write of a scanned puzzle asks it: the reader it came from is a 50,000-line module
that loads numpy and PIL, about half a CPU second a process for one function of text (12-24)."""
import re

import clue_repair
import dashes
import quotes
import source_rows

#: A clue's words: letters of any script ("Schönberg's"), figures, and a word's "'s".
CLUE_TOKEN = re.compile(r"[^\W_]+(?:'[^\W_]+)?")

#: INTERLEAVED_CLUES: a clue that holds another light's clue text as a run of this many words is two columns' lines laid
#: as one (1932-02-15's 9a "Rebellion: it would 23A boat, scene of final impossible to settlement described, it
#: except as 24To have done this with the enemy": 23a's and 24a's lines in it). No two clues of a puzzle share so long a run.
INTERLEAVED_RUN = 5
#: A clue number set in the middle of a clue's text: glued to the capitalised word it opens ("24To have", "6'Match"), or an
#: across/down clue mark ("23A boat") not following a word that refers to a light ("see 23A", "with 9D").
_EMBEDDED_NUMBER = re.compile(r"(?<=[A-Za-z,;:.?!)\"'])\s*\b\d{1,2}(?:['’]?(?=[A-Z][a-z]+)|[AD](?=\s+[a-z]))")
#: A line-end hyphen, then the next column's clue number and its words: "Chan- 26It would be out of ...", "argy- 14R
#: argument", "dis- 23 A Turner depic". A compound's hyphen has no space after it, and a number so placed names no
#: light ("Across", "Down" after it is a reference).
_HYPHEN_NUMBER = re.compile(r"[A-Za-z]-\s+\d{1,2}(?=[A-Za-z]|\s+[A-Za-z])(?!\s*(?:across|down|ac|dn)\b)", re.I)
_REFERS = re.compile(r"(?:\b(?:see|with|and|or|to|of|from|like|by|in|for|plus|than|the|on|at|as|cf|also|in|is|are|"
                     r"across|down|ac|dn)|[&,;])\s*$", re.I)


#: A clue's count ("(5)", "(two words)") with two more words after it: no clue prints words after its count, so the words
#: are another column's line (975-ish "(two notice a food short words). age at the end"). And a mark no clue prints: a control
#: character or the VLM's "across the columns" note. A count has at most two digits a part: "(1050)" is a
#: number the clue itself prints.
_COUNT_THEN_WORDS = re.compile(r"\((?:\d{1,2}(?:[,\-\s]+\d{1,2})*|(?:one|two|three|four|five|six|seven|eight|nine|ten)\s+words?)\)[.,;:]?\s+"
                               r"[A-Za-z]+\s+[A-Za-z]+")
#: A parenthesis a count never holds (three words or more before its "words"), and a clue number after a
#: sentence's end ("err. 3 A man who plays"): a neighbouring column's line between the words. The counts of a double
#: clue's two answers, one of them two words ("(8; 8, two words)", Listener 4322; "(6; one of two words)", 3746), are a
#: count, as is one with a dash for its comma ("(10 \u2014 two words)", Mephisto 109), and what a clue says of its own
#: word ("(that's an old word)", Listener 2996; "(one letter omitted in each word)", 49) is the clue's.
_COUNT_WITH_WORDS = re.compile(r"\((?!\d{1,2};\s*\d{1,2},\s*two\s+words\))"
                               r"(?!\d{1,2};\s*one\s+of\s+two\s+words\))"
                               r"(?!\d{1,2}\s*[-\u2013\u2014]\s*(?:two|three|four|five|six|seven|eight)\s+words\))"
                               r"(?!(?:[^()\s]+\s+)+(?:an?|each|every)\s+(?:[^()\s]+\s+)?word\))(?:[^()\s]+\s+){3,}words?\)"
                               r"|[.?!]\s+\d{1,2}\s+(?!(?:Across|Down|across|down)\b)[A-Z][a-z]")
_LEADING_COUNT = re.compile(r"^\(\d{1,2}\)\s+")
#: A count in words the print sets before its clue ("(two words) Listen to the music"): a note, not a line run in.
_LEADING_WORDS_NOTE = re.compile(r"^\((?:one|two|three|four|five|six|seven|eight|nine|ten) words?\)\s+", re.I)
#: That count with a stop after it, which a typed page prints (Listener 248) and a scan's run-on may hold too.
NOTE_THEN_STOP = re.compile(_LEADING_WORDS_NOTE.pattern.replace(r"\)\s+", r"\)[.,:;]\s+"), re.I)
_STRAY_MARK = re.compile(r"[\x00-\x08\x0b-\x1f]|across the columns", re.I)


def shared_ends(a, b):
    """Whether the words clues `a` and `b` share (INTERLEAVED_RUN or more) are only a tail both end on: a themed
    puzzle's repeated phrase ("... for one on the 22", a setter's note), not a neighbour column's lines laid inside
    a clue, which sit mid-clue or open it ("See A tennis court upsets ..." twice) or end one clue and not the other."""
    tail = 0
    while tail < min(len(a), len(b)) and a[-1 - tail] == b[-1 - tail]:
        tail += 1
    if tail < INTERLEAVED_RUN:
        return False
    run, rest_a, rest_b = INTERLEAVED_RUN, a[:len(a) - tail], b[:len(b) - tail]
    ga = {tuple(rest_a[i:i + run]) for i in range(len(rest_a) - run + 1)}
    return not ga & {tuple(rest_b[i:i + run]) for i in range(len(rest_b) - run + 1)}


def same_print(a, b):
    """Whether clue texts `a` and `b` are one print: alike but for how their quote marks, dashes and spaces are set."""
    return len({dashes.normal(quotes.straight(" ".join(t.split()))) for t in (a, b)}) == 1


def printed_repeats(entries):
    """The lights of `entries` whose clue is marked `printedRepeat`: the words it shares with another such light are
    printed on both (file_typed_pages.printed_repeats)."""
    return {f"{e['number']}-{e['direction']}" for e in entries if (e.get("clue") or {}).get("printedRepeat")}


def row_printed(pid, texts):
    """The lights of `texts` whose clue is the text puzzle `pid`'s source_clue_wrong row reads off the page."""
    from source_rows import corrected_clue
    return {k for k, t in texts.items() if (row := corrected_clue(pid, k)) and same_print(row, t or "")}


def tokens(text):
    """The lower-cased words of clue text `text`, as holds() and stray_before() compare them."""
    return [m.group().lower() for m in CLUE_TOKEN.finditer(text or "")]


def holds(mine, other, o):
    """How the clue of word list `mine` holds words of light `o`'s clue (`other`), or None: a run of INTERLEAVED_RUN
    words, the whole of it at an edge (clue_repair.edge_run_in) or pieces of it (clue_repair.shares_blocks)."""
    run = lambda t: {tuple(t[i:i + INTERLEAVED_RUN]) for i in range(len(t) - INTERLEAVED_RUN + 1)}
    if other != mine and run(mine) & run(other) and not shared_ends(mine, other):
        return f"holds a run of {INTERLEAVED_RUN} words or more of {o}'s clue"
    if edge := clue_repair.edge_run_in(mine, other):
        return f"{'opens' if edge == 'start' else 'ends'} on the whole of {o}'s clue"
    if other != mine and clue_repair.shares_blocks(mine, other) and not shared_ends(mine, other):
        return f"holds {o}'s clue in pieces (a neighbouring column's line between its words)"
    return None


def stray_before(mine, other):
    """Whether `mine` is the whole clue `other` behind one stray word or number ("8 A lake is bursting ...", "Gay
    Obviously ..."), which edge_run_in's two words of its own miss. "Another <the other clue>" is a setter's own pair."""
    return (len(other) >= 4 and mine[1:] == other and mine[0] != "another"
            and sum(map(len, other)) >= clue_repair.EDGE_RUN_LETTERS)


def line_run_in(mine, other, number, own):
    """Whether clue text `mine`, the line of light number `own`, holds the line of light number `number`, `other`, run into
    it, and does not merely share its words: the other line's opening words stand inside with the capital a line opens on,
    or behind that light's number, or this line goes on after the whole of the other with a capital or its own number
    ("Pet shop Bird that sings"), or holds the other in pieces (clue_repair.shares_blocks). A setter's repeat runs on in
    his sentence: "Bird" and "This bird sings"."""
    a, b = ([m.group() for m in CLUE_TOKEN.finditer(t or "")] for t in (mine, other))
    x, y = [w.lower() for w in a], [w.lower() for w in b]
    if x == y or not y:
        return False
    opens = y[:3]
    capital = lambda w: w[:1].isupper() and w != "I"
    for i in range(1, len(x) - len(opens) + 1):
        if x[i:i + len(opens)] == opens and (a[i - 1] == str(number) or len(y) > 1 and capital(a[i])):
            return True
    if len(y) > 1 and x[:len(y)] == y and (capital(a[len(y)]) or a[len(y)] == str(own)):
        return True
    return clue_repair.shares_blocks(x, y)


#: A note in words on an answer's own words, as a clue's sentence may hold it: "(more than one word)", "(one word)".
_WORDS_NOTE = re.compile(r"\((?:(?:more|less|than|or|and|one|two|three|four|five|six|seven|eight|nine|ten)\s+)+words?\)", re.I)
#: A figure in a clue's text that opens what a neighbour's line would be, "No. 10 Star", "3. How pointless".
_FIGURE = re.compile(r"(?<![\w\u00b7.,])(\d{1,2})\.?\s+(?=[\"'\u201c\u2018]?[A-Z])")


def figures_stand(light, texts):
    """Whether the brackets and figures inside the clue of `light` in `texts` ({light: clue text}) read as its own words, for
    a clue known to end in a count that fills its light. A bracketed count is, where the sentence goes on after it in small
    letters ("read about it (51) going ahead"): a second clue opens on a capital or its number. A figure is, where no light
    of that number has the words after it on its own line, or has no line."""
    text = NOTE_THEN_STOP.sub("", texts[light])
    if _STRAY_MARK.search(text) or _HYPHEN_NUMBER.search(text):
        return False
    for m in _COUNT_THEN_WORDS.finditer(text):
        if not re.match(r"\([^()]*\)[,;:]?\s+[a-z]", m.group()):
            return False
    if any(m.group().startswith("(") and not _WORDS_NOTE.fullmatch(m.group()) for m in _COUNT_WITH_WORDS.finditer(text)):
        return False
    for m in _FIGURE.finditer(text):
        after = tokens(text[m.end():])[:2]
        for o in (k for k in texts if k != light and k.split("-")[0] == m.group(1)):
            line = tokens(texts[o])
            if not line or any(line[i:i + len(after)] == after for i in range(len(line))):
                return False
    return True


def interleaved_clues(texts, pid=None, repeats=()):
    """{light: why} of the clues in `texts` ({light: clue text}) that hold another light's clue as a run of
    INTERLEAVED_RUN words or more, or a clue number embedded in their text (INTERLEAVED_CLUES: the lines of
    two neighbouring narrow columns laid as one clue). Equal texts are a puzzle's repeated clue, not a glue.
    A light of puzzle `pid` that row_printed() names is not held against another clue's words, which the paper
    prints in it (telegraph-9031's two clues opening "It would take a pro to make him"); its own marks still are.
    Two lights of `repeats` (printed_repeats) are not held against each other's words either."""
    printed = row_printed(pid, texts) if pid else set()
    toks = {k: tokens(t) for k, t in texts.items()}
    out = {}
    for k, text in texts.items():
        for o in () if k in printed else texts:
            if o == k or k in repeats and o in repeats or source_rows.no_clue_to_lose(texts[o] or ""):
                continue
            if why := holds(toks[k], toks[o], o):
                out[k] = why
                break
        else:
            # a count opening a clue seen printed is a reference the paper set there ("(13) Cat and rabbit")
            body = _LEADING_COUNT.sub("", text) if text and source_rows.seen_print(text) else text or ""
            body = _LEADING_WORDS_NOTE.sub("", body)
            m = _STRAY_MARK.search(body)
            # nor is one further on, in a clue some closer look read whole off its crop ("insert (39) This has ...", listener-222)
            if not m and not (text and source_rows.seen_print(text)):
                m = _COUNT_THEN_WORDS.search(body) or _COUNT_WITH_WORDS.search(body)
            if m:
                out[k] = f"holds a column's line past its count or a stray mark: {body[max(0, m.start() - 8):m.end() + 8].strip()!r}"
                continue
            m = _HYPHEN_NUMBER.search(text or "")
            if m:
                out[k] = f"holds a clue number after a line-end hyphen: {text[max(0, m.start() - 8):m.end() + 8].strip()!r}"
                continue
            # a number the page is seen to print among the clue's words is the clue's ("it's 7D too", listener-1861)
            for m in () if text and source_rows.seen_print(text) else _EMBEDDED_NUMBER.finditer(text or ""):
                if m.start() and not _REFERS.search(text[:m.start()]) and not (text[:m.start()].strip() == ""):
                    out[k] = f"holds a clue number inside its text: {text[max(0, m.start() - 8):m.end() + 8].strip()!r}"
                    break
    return out
