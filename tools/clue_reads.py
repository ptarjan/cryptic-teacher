"""Clues that are not solved from the words printed at their number: `clue.reads`.

    "clue": {"text": "SGTN IANH DIIM EASR AHH", "enumeration": "4", "reads": {"text": "Is he right and is heard in Ghana?"}}
    "clue": {"text": "Measures perfectly", "enumeration": "13", "reads": {"text": "Measures heat", "tailAt": "11-across"}}

`text` stays as printed; `reads.text` is the clue the solver arrives at, which the hints quote (annotation.as_read). It
stands only where `preambleGrants` gives the clue `clueReads`, and only where the print proves it (problems):

  * in code (Listener 1503): the puzzle's `clueCode` is the code word, and `reads.text` put in the code letter for
    letter is what the page prints. The code is columnar: the words are written in rows under the code word and the
    columns read off in the alphabetical order of its letters (encoded). Or it changes each letter for another by one rule
    (Listener 3622): `clueCode` is then the letter each is printed as, {"A": "X", "B": "C", ...}, two of which may be
    alike. Two clues or more must read by it, as one alone would fit many readings;
  * its second part printed at another number (Listener 779): `tailAt` is the clue whose print ends with that part. The
    first part is this clue's own, both are in one list, and what is left of the other clue is its own first part.

A fill (tools/apply_solution.py) gives `"reads"` beside a clue's answer, and `"clueCode"` beside the entries; the number a
second part is printed at is worked out (filed).
"""
import re

import preamble_grants
from groups import entry_id, further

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


def _halves(own, reads, other):
    """[(first part, second part)] that make `reads` of the start of the print `own` and the end of the print `other`,
    something of each left over. A cut may fall inside a word (Listener 779's "Medes" and "Roley": Medley, Roes)."""
    return [(reads[:n], reads[n:]) for n in range(1, len(reads))
            if own.startswith(reads[:n]) and other.endswith(reads[n:]) and len(own) > n and len(other) > len(reads) - n]


def problems(puzzle):
    """[(entry id, what is wrong)] of the puzzle's `reads`, and of a `clueCode` with none."""
    ids = {entry_id(e): e for e in puzzle.get("entries") or []}
    held = {i: e["clue"][KEY] for i, e in ids.items() if KEY in (e.get("clue") or {})}
    code, cuts = puzzle.get(CODE), {}
    others = [h for e in ids.values() for h in further(e)] + (puzzle.get("offGrid") or [])
    out = [("puzzle", f"`{KEY}` is only for a clue printed at a light's own number")] if any(
        KEY in (h.get("clue") or {}) for h in others) else []
    if code and not any("tailAt" not in r for r in held.values()):
        out.append(("puzzle", f"{CODE}, but no clue `{KEY}` out of it"))
    if isinstance(code, dict) and sum("tailAt" not in r for r in held.values()) == 1:
        out.append(("puzzle", f"{CODE} changes letter for letter, and one clue alone reads by it: it proves nothing"))
    named = "the letters given" if isinstance(code, dict) else code
    for i, reads in held.items():
        own, at = ids[i]["clue"].get("text") or "", reads.get("tailAt")
        if not preamble_grants.allows(puzzle, preamble_grants.CLUE_READS, i):
            out.append((i, f"`{KEY}`, but the puzzle's preamble, as read in preambleGrants, does not say this clue is in code "
                           f"or in two places ({preamble_grants.CLUE_READS}): it is solved from the words printed"))
        elif not at:
            if not code:
                out.append((i, f"`{KEY}` with neither the puzzle's {CODE} nor a `tailAt` to show it is what is printed"))
            elif encoded(reads["text"], code) != letters(own):
                out.append((i, f"{reads['text']!r} in the code of {named} is {encoded(reads['text'], code)}, "
                               f"and the page prints {letters(own)}"))
        elif at not in ids or at == i or at.partition("-")[2] != i.partition("-")[2]:
            out.append((i, f"tailAt {at!r} is not another clue of its list"))
        elif not (cut := _halves(own, reads["text"], ids[at]["clue"].get("text") or "")):
            out.append((i, f"{reads['text']!r} is not the start of {own!r} and the end of {at}'s clue"))
        else:
            cuts[i] = cut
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
        puzzle[CODE] = {letters(a): letters(b) for a, b in code.items()} if isinstance(code, dict) else letters(code)
    ids, out = {entry_id(e): e for e in puzzle.get("entries") or []}, []
    for i, given in fill.items():
        if i not in ids or not isinstance(given, dict) or not given.get(KEY):
            continue
        clue, text, at = ids[i]["clue"], " ".join(str(given[KEY]).split()), given.get("tailAt")
        if not at and not puzzle.get(CODE):
            homes = [j for j, e in ids.items() if j != i and j.partition("-")[2] == i.partition("-")[2]
                     and _halves(clue.get("text") or "", text, e["clue"].get("text") or "")]
            if len(homes) != 1:
                out.append(f"{i}: the second part of {text!r} is printed at {', '.join(homes) or 'no other clue of its list'}"
                           + (': say which, "tailAt": "11-across"' if homes else ""))
                continue
            at = homes[0]
        clue[KEY] = {"text": text, **({"tailAt": at} if at else {})}
    return out
