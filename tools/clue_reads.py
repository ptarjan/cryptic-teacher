"""Clues that are not solved from the words printed at their number: `clue.reads`.

    "clue": {"text": "SGTN IANH DIIM EASR AHH", "enumeration": "4", "reads": {"text": "Is he right and is heard in Ghana?"}}
    "clue": {"text": "Measures perfectly", "enumeration": "13", "reads": {"text": "Measures heat", "tailAt": "11-across"}}

`text` stays as printed; `reads.text` is the clue the solver arrives at, which the hints quote (annotation.as_read). It
stands only where `preambleGrants` gives the clue `clueReads`, and only where the print proves it (problems):

  * in code (Listener 1503): the puzzle's `clueCode` is the code word, and `reads.text` put in the code letter for
    letter is what the page prints. The code is columnar: the words are written in rows under the code word and the
    columns read off in the alphabetical order of its letters (encoded). Or it changes each letter for another by one rule
    (Listener 3622): `clueCode` is then the letter each is printed as, {"A": "X", "B": "C", ...}, two of which may be
    alike. Two clues or more must read by it, as one alone would fit many readings. Where the page uses several such ciphers
    (Listener 3302), `clueCode` is a list of those maps, and the print proves each clue's reading by exactly one (ciphers);
  * its second part printed at another number (Listener 779): `tailAt` is the clue whose print ends with that part. The
    first part is this clue's own, both are in one list, and what is left of the other clue is its own first part;
  * its words turned round ("has had its words cyclically rotated", Listener 4243), which the grant's own `words` say
    (rotated): `reads.text` is the printed words, each as printed, begun at another of them. A loose clue line (`offGrid`)
    may read so too, and in neither other way;
  * put together from parts of two printed lines ("bring part of each clue into juxtaposition with part of another",
    Listener 1741), which the grant's own `words` say (TORN): the light's `lines` names the two, `reads.text` is the
    start or end of one and then the start or end of the other, each part counted the light's length by the number its
    line gives for it (the first for a start, the second for an end), and each line is its start, one light's, and its
    end, another's.

A fill (tools/apply_solution.py) gives `"reads"` beside a clue's answer, and `"clueCode"` beside the entries; the number a
second part is printed at is worked out (filed).
"""
import re

import enumeration
import preamble_grants
from groups import entry_id, further, off_grid

KEY, CODE = "reads", "clueCode"


def letters(text):
    return re.sub(r"[^A-Z0-9]", "", str(text or "").upper())


def encoded(text, code):
    """`text` in the code `code`: its letters each as the map has it ("?" where it has none), or, for a code word, the letters of `text` written in rows under `word`, its columns read off in the alphabetical order of the word's
    letters, equal ones from the left (Listener 1503's example: "Kate takes a liberty ..." under WARDEN is
    AEESH EATLR TLYIA ...)."""
    plain = letters(text)
    if isinstance(code, dict):
        return "".join(ch if ch.isdigit() else code.get(ch, "?") for ch in plain)
    word, wide = code, len(code)
    return "".join(plain[i::wide] for i in sorted(range(wide), key=lambda i: (word[i], i)))


def text_of(entry):
    """The words `entry`'s clue is solved from: its `reads`, else what is printed."""
    clue = (entry or {}).get("clue") or {}
    return (clue.get(KEY) or clue).get("text") or ""


def clue_of(entry):
    """`entry`'s clue as it is solved: the printed one, or one whose `text` is what it reads as, with nothing said of
    the printed words."""
    clue = (entry or {}).get("clue") or {}
    if KEY not in clue:
        return clue
    return {**{k: v for k, v in clue.items() if k not in (KEY, "italics", "breaks", "damaged", "asPrinted")}, "text": clue[KEY]["text"]}


#: How a preamble says each clue's words are printed from another of them on, and then from the first.
ROTATED = re.compile(r"(?i)\bwords\s+(?:cyclically\s+(?:rotated|permuted)|rotated\s+cyclically)\b")


def rotated(puzzle, i):
    """Whether a clueReads grant of clue `i` says the words of its clues are rotated."""
    return any(ROTATED.search(g.get("words") or "")
               and preamble_grants.allows({**puzzle, "preambleGrants": [g]}, preamble_grants.CLUE_READS, i)
               for g in puzzle.get("preambleGrants") or [])


def turned(printed, reads):
    """Whether `reads` is the words of `printed` begun at another word than the first, a count in words after them left out."""
    own, said = enumeration.unworded(printed).split(), reads.split()
    return any(own[n:] + own[:n] == said for n in range(1, len(own)))


#: How a preamble says each printed line is a part of one clue and a part of another.
TORN = re.compile(r"(?i)\bpart\s+of\s+each\s+clue\b[^.]{0,60}?\bpart\s+of\s+another\b")


def torn_said(puzzle, i):
    """Whether a clueReads grant of light `i` says its clues are parts of two printed lines (TORN)."""
    return any(TORN.search(g.get("words") or "")
               and preamble_grants.allows({**puzzle, "preambleGrants": [g]}, preamble_grants.CLUE_READS, i)
               for g in puzzle.get("preambleGrants") or [])


def is_torn(puzzle, e):
    """Whether light `e` reads its clue out of two loose lines: the one `clue` that holds `reads` beside `lines`."""
    clue = e.get("clue") or {}
    return (KEY in clue and "tailAt" not in clue[KEY] and len(clue.get("lines") or []) == 2
            and torn_said(puzzle, entry_id(e)))


def torn_lines(puzzle):
    """The `offGrid` lines that are scraps of two clues (is_torn): each light's `reads` is the clue that is hinted, so a
    scrap, which defines neither of the answers whose clues it joins, is owed no hint of its own (Listener 1612)."""
    return {k for e in puzzle.get("entries") or [] if is_torn(puzzle, e) for k in e["clue"]["lines"]}


def _parts(text, lines, items, length):
    """Each way `text` is a start or end of one of the two clue `lines` and then a start or end of the other, each part one
    that its line counts `length` letters for: [((line, "start" or "end", its letters), the same of the other)]."""
    plain, out = letters(text), []
    for pair in (lines, lines[::-1]):
        for n in range(1, len(plain)):
            found = []
            for k, part in zip(pair, (plain[:n], plain[n:])):
                clue = items[k - 1].get("clue") or {}
                # The enumeration prints one count for each part, and a count of several words ("3,2,6") is their sum.
                whole, counts = letters(clue.get("text")), [sum(map(int, re.findall(r"\d+", c)))
                                                          for c in str(clue.get("enumeration") or "").split()]
                found.append([(k, side, len(part)) for side, fits, at in (("start", whole.startswith(part), 0), ("end", whole.endswith(part), 1))
                              if fits and len(part) < len(whole) and len(counts) == 2 and counts[at] == length])
            out += [(a, b) for a in found[0] for b in found[1]]
    return out


def torn_faults(puzzle, held):
    """[(entry id, what is wrong)] of the `reads` {entry id: reads} of lights whose clues are parts of two lines."""
    items = puzzle.get("offGrid") or []
    ids = {entry_id(e): e for e in puzzle.get("entries") or []}
    users = {}
    for i, e in ids.items():
        for k in (e.get("clue") or {}).get("lines") or []:
            users.setdefault(k, []).append(i)
    out, ways = [], {}
    for i, reads in held.items():
        a, b = lines = ids[i]["clue"]["lines"]
        if a == b or any(not 1 <= k <= len(items) or len(users[k]) != 2 or not set(users[k]) <= held.keys() for k in lines):
            out.append((i, f"lines {a} and {b}: each line is torn in two, so two lights name it, and each of them has its `{KEY}`"))
        elif not (found := _parts(reads["text"], lines, items, ids[i]["length"])):
            out.append((i, f"{reads['text']!r} is not a start or end of line {a} and one of line {b}, each counted {ids[i]['length']}"))
        else:
            ways[i] = found
    if out:
        return out
    sizes = {k: len(letters(items[k - 1]["clue"].get("text"))) for k in users if 1 <= k <= len(items)}

    def fit(left, used):
        if not left:
            return True
        for pair in ways[left[0]]:
            then = dict(used)
            for k, side, n in pair:
                other = then.get((k, "end" if side == "start" else "start"))
                if (k, side) in then or other is not None and other + n != sizes[k]:
                    break
                then[k, side] = n
            else:
                if fit(left[1:], then):
                    return True
        return False

    if not fit(sorted(ways, key=lambda i: len(ways[i])), {}):
        return [("puzzle", f"no cut of the lines gives each its start to one light's `{KEY}` and the rest of it to another's")]
    return []


def _halves(own, reads, other):
    """[(first part, second part)] that make `reads` of the start of the print `own` and the end of the print `other`,
    something of each left over. A cut may fall inside a word (Listener 779's "Medes" and "Roley": Medley, Roes)."""
    return [(reads[:n], reads[n:]) for n in range(1, len(reads))
            if own.startswith(reads[:n]) and other.endswith(reads[n:]) and len(own) > n and len(other) > len(reads) - n]


#: A preamble that uses each of its ciphers as often as another, and one that says a cipher changes nothing (Listener 3302).
EVENLY = re.compile(r"(?i)\beach cipher has been used on the same number of clues\b")
CLEAR = re.compile(r"(?i)\bciphers\b[^.]{0,20}\bleaving every letter of the alphabet unchanged\b")


def ciphers(puzzle, coded):
    """[(entry id, what is wrong)] of a `clueCode` that is a list of maps, for the clues `coded` {entry id: clue}: each map is a
    cipher, no two letters printed alike, each clue is printed by exactly one of them and each of them prints two clues or more.
    Where the preamble shares the clues out evenly, each prints as many as another, and so many are printed in clear if it
    says one cipher is."""
    codes, used, out = puzzle[CODE], {}, []
    for k, code in enumerate(codes, 1):
        if len(set(code.values())) != len(code):
            out.append(("puzzle", f"{CODE} {k} prints two letters alike, and a cipher does not"))
    for i, clue in coded.items():
        print_, text = letters(clue.get("text")), clue[KEY]["text"]
        by = [k for k, code in enumerate(codes, 1) if encoded(text, code) == print_]
        if len(by) != 1:
            out.append((i, f"{text!r} is put into what the page prints, {print_}, by {len(by)} of the {len(codes)} ciphers of {CODE}, not by one"))
        else:
            used.setdefault(by[0], []).append(i)
    if out:
        return out
    counts = {k: len(used.get(k, ())) for k in range(1, len(codes) + 1)}
    out += [("puzzle", f"{CODE} {k} prints {n} clues, and under two prove nothing") for k, n in counts.items() if n < 2]
    said, sizes = puzzle.get("preamble") or "", set(counts.values())
    if EVENLY.search(said):
        if CLEAR.search(said):
            sizes.add(sum(1 for e in puzzle.get("entries") or [] if (e.get("clue") or {}).get("text")) - len(coded))
        if len(sizes) != 1:
            out.append(("puzzle", f"the preamble uses each cipher on the same number of clues, and here they print {sorted(sizes)}"))
    return out


#: A setter's note that a coded page prints in clear after the coded clue (Listener 1080: "Hsld drgs hrm (anag.)").
TAG = re.compile(r"\s*\(anag\.\)\s*$")


def tagged(text):
    """Whether `text` ends with TAG."""
    return bool(TAG.search(text))


def problems(puzzle):
    """[(entry id, what is wrong)] of the puzzle's `reads`, and of a `clueCode` with none."""
    lines = dict(off_grid(puzzle))
    ids = {entry_id(e): e for e in puzzle.get("entries") or []} | lines
    held = {i: e["clue"][KEY] for i, e in ids.items() if KEY in (e.get("clue") or {})}
    code, cuts = puzzle.get(CODE), {}
    others = [h for e in puzzle.get("entries") or [] for h in further(e)]
    out = [("puzzle", f"`{KEY}` is only for a clue printed at a light's own number")] if any(
        KEY in (h.get("clue") or {}) for h in others) else []
    torn = {i: r for i, r in held.items() if i not in lines and is_torn(puzzle, ids[i])}
    coded = [i for i, r in held.items() if "tailAt" not in r and not rotated(puzzle, i) and i not in torn]
    if code and not coded:
        out.append(("puzzle", f"{CODE}, but no clue `{KEY}` out of it"))
    if isinstance(code, dict) and len(coded) == 1:
        out.append(("puzzle", f"{CODE} changes letter for letter, and one clue alone reads by it: it proves nothing"))
    several = isinstance(code, list)
    if several and coded:
        out += ciphers(puzzle, {i: ids[i]["clue"] for i in coded if i not in lines})
    named = "the letters given" if isinstance(code, dict) else code
    for i, reads in held.items():
        own, at = ids[i]["clue"].get("text") or "", reads.get("tailAt")
        if not preamble_grants.allows(puzzle, preamble_grants.CLUE_READS, i):
            out.append((i, f"`{KEY}`, but the puzzle's preamble, as read in preambleGrants, does not say this clue is in code "
                           f"or in two places ({preamble_grants.CLUE_READS}): it is solved from the words printed"))
        elif i in torn:
            continue
        elif not at and rotated(puzzle, i):
            if not turned(own, reads["text"]):
                out.append((i, f"{reads['text']!r} is not the words of {own!r} begun at another of them"))
        elif i in lines:
            out.append((i, f"`{KEY}` of a loose clue line is only its own words rotated, and no grant says they are"))
        elif not at:
            if not code:
                out.append((i, f"`{KEY}` with neither the puzzle's {CODE} nor a `tailAt` to show it is what is printed"))
            elif several:
                continue    # ciphers has judged it
            elif tagged(reads["text"]) != tagged(own):
                out.append((i, f"the page prints {TAG.pattern} outside the code: {own!r} and {reads['text']!r} must both end with it, or neither"))
            elif encoded(TAG.sub("", reads["text"]), code) != letters(TAG.sub("", own)):
                out.append((i, f"{reads['text']!r} in the code of {named} is {encoded(TAG.sub('', reads['text']), code)}, "
                               f"and the page prints {letters(TAG.sub('', own))}"))
        elif at not in ids or at == i or at.partition("-")[2] != i.partition("-")[2]:
            out.append((i, f"tailAt {at!r} is not another clue of its list"))
        elif not (cut := _halves(own, reads["text"], ids[at]["clue"].get("text") or "")):
            out.append((i, f"{reads['text']!r} is not the start of {own!r} and the end of {at}'s clue"))
        else:
            cuts[i] = cut
    out += torn_faults(puzzle, torn) if torn else []
    for i in cuts:
        at = held[i]["tailAt"]
        if sharer := next((j for j in cuts if j != i and held[j]["tailAt"] == at), None):
            out.append((i, f"the second part printed at {at} is {sharer}'s too"))
        elif at not in held:
            out.append((i, f"takes the second part of {at}'s clue, which reads as if it kept it"))
        elif at in cuts and not any(ids[at]["clue"]["text"] == first + tail
                                    for first, _ in cuts[at] for _, tail in cuts[i]):
            out.append((i, f"its second part and {at}'s own first part are not all that is printed at {at}"))
    return out


def filed(puzzle, fill):
    """Put a fill's "clueCode" and each entry's "reads" on `puzzle`, both taken out of `fill` as the entries stay: [what
    is wrong]. A second part's number is the one clue of the list that ends with it, left out where several do (then the
    fill names it: "tailAt")."""
    if code := fill.pop(CODE, None):
        def held(one):
            return {letters(a): letters(b) for a, b in one.items()} if isinstance(one, dict) else letters(one)
        puzzle[CODE] = [held(one) for one in code] if isinstance(code, list) else held(code)
    ids, out = {entry_id(e): e for e in puzzle.get("entries") or []} | dict(off_grid(puzzle)), []
    for i, given in fill.items():
        if i not in ids or not isinstance(given, dict) or not given.get(KEY):
            continue
        clue, text, at = ids[i]["clue"], " ".join(str(given[KEY]).split()), given.get("tailAt")
        two = isinstance(given.get("line"), list) and len(given["line"]) == 2 and torn_said(puzzle, i)
        if not at and not puzzle.get(CODE) and not i.endswith("-offgrid") and not rotated(puzzle, i) and not two:
            homes = [j for j, e in ids.items() if j != i and j.partition("-")[2] == i.partition("-")[2]
                     and _halves(clue.get("text") or "", text, e["clue"].get("text") or "")]
            if len(homes) != 1:
                out.append(f"{i}: the second part of {text!r} is printed at {', '.join(homes) or 'no other clue of its list'}"
                           + (': say which, "tailAt": "11-across"' if homes else ""))
                continue
            at = homes[0]
        clue[KEY] = {"text": text, **({"tailAt": at} if at else {})}
    return out
