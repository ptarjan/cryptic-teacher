"""A clue the print damages: letters that no copy shows.

The clue's `text` holds MARK for each lost letter, and its `damaged` lists the damaged places in the text's order, one
item a run of marks:

    "clue": {"text": "Every d\u25afg has his d\u25af\u25af", "damaged": [
        {"lost": 1}, {"lost": 2, "restored": "ay", "from": "the proverb the clue quotes"}]}

`restored` is what somebody says stood there, and never goes without `from`, where that comes from. It is in no text:
the app shows it beside the clue as restored, and a hint quotes the marks. A place so restored may be of any length, a
whole word too: words lost in a row are a place each, the spaces between them kept in the text. A clue that lost a whole
word, or more than MOST letters in one place, and does not say what is restored there is not filed: file_typed_pages.py
holds it, and faults() refuses it at the write. Restored letters are letters only: an apostrophe or a hyphen lost among
them stays in the text, between two places, and a lost figure cannot be restored.

A reader types {?} for what cannot be read, which says nothing of how many letters it was, nor whether the print or
the picture is at fault. Two agreeing rows of data/listener_shape_eye.tsv, attribute `damagedClues`, say so:
{"3-down": [{"lost": 1}]}, an item for each {?} typed in that clue. A word lost whole is a {?} of its own:
"the {?} {?} dog" with {"3-down": [{"lost": 3, "restored": "old", "from": F}, {"lost": 5, "restored": "black", "from": F}]}.

A count the print has lost wholly or partly is `damagedCount`, the bracket as printed with MARK for each lost place
("\u25af2"); `enumeration` then holds the count the light gives it, `countFrom` "grid", and no page shows that one."""
import re
import unicodedata

from groups import entry_id, is_pointer

#: One lost letter. No filed puzzle prints it; a white square (Nation 1601's "X \u25a1") is a clue's own sign.
MARK = "\u25af"
#: The most letters one place may have lost, where nothing is restored there.
MOST = 2
#: The name `damagedClues` gives the one text of a page whose clues are a story (`runningClues`), whose lights have no clue of their own.
STORY = "story"
UNREAD = re.compile(r"\{\?\}|\[\?\]")
RUN = re.compile(MARK + "+")
#: A run of letters and marks: what stands between spaces, hyphens, apostrophes and stops.
WORD = re.compile(rf"(?:[^\W\d_]|[\u0300-\u036f]|{MARK})+")


#: What the reader of a preamble is told of a word its print has lost (Listener 2380): MARK there is a whole word, of how many
#: letters nobody can say, and is never guessed.
WORD_LOST = "[a word unreadable in print]"
LONE_UNREAD = re.compile(r"(?<!\w)\{\?\}(?!\w)")


def preambles_agreed(texts):
    """`texts` (the preamble each reader typed) with MARK for each {?} that stands for a word, where two or more are all of them typed
    with the same words and the {?} between the same two; `texts` themselves where not, or where more than MOST words are lost."""
    def words(text):
        return ["".join(ch for ch in part.lower() if ch.isalnum()) for part in LONE_UNREAD.split(text)]
    said = [words(text) for text in texts]
    if len(texts) < 2 or not 1 < len(said[0]) <= MOST + 1 or any(one != said[0] for one in said):
        return texts
    return [LONE_UNREAD.sub(MARK, text) for text in texts]


def preamble_faults(text):
    """What is wrong with the lost words of a preamble."""
    if MARK not in (text or ""):
        return []
    lone = re.findall(rf"(?<!\w)(?<!{MARK}){MARK}(?!\w)(?!{MARK})", text)
    return ([f"preamble: a {MARK} there is a whole word the print lost, and stands alone"] if len(lone) != text.count(MARK) else []) \
        + ([f"preamble: {text.count(MARK)} words lost: read the page again"] if text.count(MARK) > MOST else [])


def lost_in(text):
    """[how many letters each damaged place of `text` lost], in order."""
    return [len(run) for run in RUN.findall(text or "")]


def marked(text, places):
    """`text` as typed with the marks of `places` (a clue's `damagedClues`) for its {?}s; `text` itself where there are
    not as many of one as of the other. A pointer is put whole, as `places` restore it ("{?}ee 2 down" is "See 2 down"):
    the tests of a pointer read its words, which the marks would hide, and lay() marks it again."""
    if len(UNREAD.findall(text or "")) != len(places):
        return text
    if all(restored(place) for place in places):
        left = iter(places)
        if is_pointer(whole := UNREAD.sub(lambda _: next(left)["restored"], text), counted=True):
            return whole
    left = iter(places)
    return UNREAD.sub(lambda _: MARK * next(left)["lost"], text)


def remarked(text, places):
    """A pointer that marked() put whole, with the marks of its `places` again, each where its restored letters
    stand. Any other text as it is, and so one that has them in two places (the lost e of "See"), which lay() then holds."""
    if MARK in text or not all(restored(place) for place in places) or not is_pointer(text, counted=True):
        return text
    out, at = "", 0
    for place in places:
        if text.count(place["restored"], at) != 1:
            return text
        found = text.index(place["restored"], at)
        out, at = out + text[at:found] + MARK * place["lost"], found + place["lost"]
    return out + text[at:]


def read_otherwise(text, places, others):
    """The names of `others` ({name: text}, every typing of and look at the clue) that cannot be the damaged clue `text` with its
    `places`: one has a word the other lacks, or reads letters at a place said to be lost that are not those restored there. What
    a reader left as {?} may be anything. Without this a word that stands on the page beside a lost one went unfiled, unsaid."""
    def letters(said):
        said = "".join(ch for ch in unicodedata.normalize("NFKD", said.lower()) if not unicodedata.combining(ch))
        return "".join(ch for ch in said if ch.isalnum() or ch == MARK)
    whole = iter(places)
    filled = RUN.sub(lambda run: next(whole, {}).get("restored", run[0]), text)
    shown = letters(text), letters(filled)
    return [name for name, said in others.items()
            if not any(re.fullmatch(".+".join(map(re.escape, map(letters, UNREAD.split(said)))), one) for one in shown)]


def lay(puzzle, places):
    """Put `places` ({"3-down": [{"lost": 1}]}) on the clues they name as `damaged`; why the page is held, or None."""
    clues = {entry_id(e): e.get("clue") or {} for e in puzzle["entries"]}
    lines = puzzle.get("offGrid") or []
    if STORY in places and puzzle.get("runningClues") is True and len(lines) == 1:
        clue = clues[STORY] = lines[0]["clue"]  # a word lost whole has one mark already (preambles_agreed)
        spots, left = re.compile(f"{UNREAD.pattern}|{MARK}"), iter(places[STORY])
        if len(spots.findall(clue["text"])) == len(places[STORY]):
            clue["text"] = spots.sub(lambda _: MARK * next(left)["lost"], clue["text"])
    for light, said in places.items():
        if text := clues.get(light, {}).get("text"):
            clues[light]["text"] = remarked(text, said)
        if lost_in(clues.get(light, {}).get("text")) != [place["lost"] for place in said]:
            return f"held: the damage told of {light} is not where its readers typed {{?}}"
        clues[light]["damaged"] = said
        if why := clue_faults(clues[light]):
            return f"held: {light}: {why[0]}"
    return None


def restored(place):
    """Whether the damaged `place` says what stood there, and on whose word."""
    return "restored" in place and "from" in place


def words_of(clue):
    """(word, the places of `damaged` that its runs of marks are) of each word of the clue's text."""
    text, places = clue.get("text") or "", clue.get("damaged") or []
    for m in WORD.finditer(text):
        at = len(RUN.findall(text[:m.start()]))
        yield m[0], places[at:at + len(RUN.findall(m[0]))]


def clue_faults(clue):
    """What is wrong with a clue's marks and its `damaged`."""
    text, places = clue.get("text") or "", clue.get("damaged") or []
    out = []
    if lost_in(text) != [place.get("lost") for place in places]:
        out.append(f"the text marks {lost_in(text)} lost letters and `damaged` lists {[p.get('lost') for p in places]}")
    if any(n > MOST and not (k < len(places) and restored(places[k])) for k, n in enumerate(lost_in(text))):
        out.append(f"more than {MOST} letters are lost in one place, and they are not restored")
    out += [f"a whole word is lost ({word}) and not restored" for word, at in words_of(clue)
            if not word.strip(MARK) and not (at and restored(at[0]))]
    for place in places:
        if ("restored" in place) != ("from" in place):
            out.append("`restored` letters and `from`, where they come from, go together")
        elif "restored" in place and (len(place["restored"]) != place.get("lost") or not place["restored"].isalpha()):
            out.append(f"{place['restored']!r} is not {place.get('lost')} letters (an apostrophe or hyphen stays in the text, "
                       "between two places; a lost figure cannot be restored)")
    if "damagedCount" in clue:
        lost, count = clue["damagedCount"], clue.get("enumeration") or ""
        seen = r"\d+".join(map(re.escape, RUN.split(lost)))
        if MARK not in lost:
            out.append(f"`damagedCount` {lost!r} marks nothing lost")
        if clue.get("countFrom") != "grid" or not re.fullmatch(seen, count):
            out.append(f"the count {count!r} is not one `damagedCount` {lost!r} leaves, or not marked as the grid's")
    return out


def faults(puzzle):
    """clue_faults of every clue of `puzzle`, each named."""
    entries = puzzle.get("entries") or []
    named = [(entry_id(e), e.get("clue") or {}) for e in entries]
    named += [(f"{entry_id(e)}, a further clue", clue) for e in entries for clue in e.get("alsoClued") or []]
    named += [(f"clue line {k}", item.get("clue") or {}) for k, item in enumerate(puzzle.get("offGrid") or [], 1)]
    return [f"{name}: {why}" for name, clue in named if "damaged" in clue or "damagedCount" in clue or MARK in (clue.get("text") or "")
            for why in clue_faults(clue)]


def told(clue):
    """What a run that solves or hints the clue is told of its damage, or None."""
    if not clue.get("damaged"):
        return None
    known = "".join(f" In place {k} {p['restored']!r} is restored, from {p['from']}." for k, p in enumerate(clue["damaged"], 1)
                    if "restored" in p)
    return (f"the print itself is damaged: each {MARK} is one lost letter, which no copy shows. It is no misreading and no page "
            f"mends it, so do not withhold the clue for it. Quote its words with the {MARK} as they stand; a note that names a "
            f"lost letter says in the same sentence that it is restored.{known}"
            + (" Wordplay that takes letters from a restored word gives its part, quoted with the marks, `gives`: the "
               "restored word." if known else ""))


#: Keys of an annotation that hold the answer and its letters, no words of the clue.
LETTERS = frozenset(["answer", "gives", "letters", "spelling", "type", "op", "solution"])
#: ... and those that quote the clue.
QUOTES = frozenset(["text", "words", "linkWords"])
QUOTED = re.compile(r"(?<!\w)[\"'\u2018\u201c]([^\"\u201c\u201d]+?)[\"'\u2019\u201d](?!\w)")
SAID = re.compile(r"\b(?:restor|lost|damag|illegib|missing)", re.IGNORECASE)


def plain(text):
    """`text` with no accents and no capitals."""
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch)).casefold()


def strings(value, key=None):
    """(key, string) of every string in the annotation `value` that is not of LETTERS."""
    if isinstance(value, dict):
        for k, v in value.items():
            if k not in LETTERS:
                yield from strings(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v, key)
    elif isinstance(value, str):
        yield key, value


def hint_faults(clue, ann):
    """Each word of a damaged `clue` that its hint `ann` gives whole, as if the print showed it: in what it quotes of the
    clue always; in its own sentences where they put it in quotation marks, or it is in a script English is not in, and
    they do not say that a letter is restored. A word lost whole is the one word restored there, not any of its length."""
    words = WORD.findall(clue.get("text") or "")
    if not any(MARK in w for w in words):
        return []
    shown = {plain(w) for w in words}
    whole = re.compile("|".join(
        re.escape(plain(at[0]["restored"])) if not w.strip(MARK) and at and restored(at[0]) else plain(w).replace(MARK, r"[^\W\d_]")
        for w, at in words_of(clue) if MARK in w))

    def filled(text):
        return [w for w in WORD.findall(text) if plain(w) not in shown and whole.fullmatch(plain(w))]
    found = []
    for key, text in strings(ann):
        if key in QUOTES:
            found += filled(text)
        elif not SAID.search(text):
            found += [w for w in filled(text) if not w.isascii()]
            found += [w for q in QUOTED.findall(text) for w in filled(q) if w.isascii()]
    return [f"{word!r} is quoted as if the print showed it, and a letter of it is lost: quote it with the {MARK}, or say in the "
            f"same sentence that the letter is restored" for word in dict.fromkeys(found)]
