"""A page of verse (`openGrid` way `feet`, Listener 3320, "Dactyls and Spondees"): each numbered line of its clues is a hexameter, its
answers run together with a letter a syllable, and is cut in six feet. A foot is a dactyl of three letters or a spondee of two, the
fifth always a dactyl and the sixth a spondee, and a word ends after the first letter of the third foot or of the fourth. The
dactyls, in order, fill the rows and the spondees fill the columns, so every square is in one of each. The letters lost by elision
spell `elided`, which the preamble names."""
import re
from collections import Counter

#: The words of a preamble that give the page its way.
STATED = re.compile(r"\bhexameter contains six feet\b.*\bdactyls must be entered across; spondees down\b", re.S)
#: A clue's label: the line's number with its first letter, "3 (a)", or the letter alone, "(b)".
LABEL = re.compile(r"(?:(\d+) )?\(([a-z])\)")
FEET, DACTYL, SPONDEE = 6, 3, 2


def verses(puzzle):
    """The clue lines of each hexameter in turn, or None where the labels do not run 1 (a), (b) ... 2 (a) ..."""
    out = []
    for item in puzzle.get("offGrid") or []:
        m = LABEL.fullmatch(item.get("label") or "")
        if m and m[1] and m[2] == "a" and int(m[1]) == len(out) + 1:
            out.append([item])
        elif m and not m[1] and out and m[2] == chr(ord("a") + len(out[-1])):
            out[-1].append(item)
        else:
            return None
    return out


def counted(item):
    return sum(map(int, re.findall(r"\d+", (item.get("clue") or {}).get("enumeration") or "")))


def _foot(word, at, foot, gone, left):
    """[(the place after the foot, the places of its letters, the letters elided so far)] of each way `foot` reads in `word` on from
    `at`, where letters of the Counter `left` may be passed over."""
    states = [(at, (), gone)]
    for ch in foot:
        after = []
        for pos, places, lost in states:
            while pos < len(word):
                if word[pos] == ch:
                    after.append((pos + 1, (*places, pos), lost))
                lost = tuple(sorted((*lost, word[pos])))
                if Counter(lost) - left:
                    break
                pos += 1
        states = after
    return states


def _scanned(words, dactyls, spondees, start, left):
    """The states (dactyls used, spondees used, letters elided) in which the hexameter of `words` can end, begun in state `start`."""
    text, ends = "".join(words), set()
    for w in words:
        ends.add(len(w) + max(ends, default=0))
    states = {(0, *start, False)}
    for n in range(1, FEET + 1):
        after = set()
        for at, i, j, gone, cut in states:
            for feet, k, step in ((dactyls, i, (1, 0)), (spondees, j, (0, 1))):
                if k >= len(feet) or n == FEET - 1 and step[1] or n == FEET and step[0]:
                    continue
                for pos, places, lost in _foot(text, at, feet[k], gone, left):
                    caesura = n in (3, 4) and any(places[0] < end <= places[1] for end in ends)
                    after.add((pos, i + step[0], j + step[1], lost, cut or caesura))
        states = after
    out = set()
    for at, i, j, gone, cut in states:
        gone = tuple(sorted((*gone, *text[at:])))
        if cut and not Counter(gone) - left:
            out.add((i, j, gone))
    return out


def faults(puzzle):
    """What is wrong with a page of the way `feet`: its preamble does not say so, its lines are no hexameters or do not fill the grid,
    or, once solved, no cutting of the answers into feet gives the letters of the grid, with each printed number where its line's
    first dactyl or first spondee begins."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    preamble, elided, lines = puzzle.get("preamble") or "", puzzle["openGrid"].get("elided") or "", verses(puzzle)
    if not STATED.search(preamble):
        return ["openGrid feet: the preamble does not cut its lines in feet, dactyls across and spondees down"]
    if elided and not re.search(rf"\b{elided}\b", preamble):
        return [f"openGrid feet: the preamble does not name {elided}, the letters elided"]
    if not lines:
        return ["openGrid feet: the clues are not labelled as the parts of numbered lines, 1 (a), (b), 2 (a) ..."]
    if cols % DACTYL or rows % SPONDEE or len(lines) * FEET != cols * rows // DACTYL + cols * rows // SPONDEE:
        return [f"openGrid feet: {len(lines)} lines of six feet do not fill a grid of {cols} by {rows} both ways"]
    if (many := sum(counted(item) for line in lines for item in line)) != 2 * cols * rows + len(elided):
        return [f"openGrid feet: the counts come to {many}, not each of {cols * rows} squares twice and {len(elided)} letters elided"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not all(item.get("solution") for line in lines for item in line):
        return []
    held = {(e["position"]["x"] + k, e["position"]["y"]): ch for e in puzzle["entries"] for k, ch in enumerate(e["solution"])}
    if len(held) != cols * rows:
        return ["openGrid feet: the rows do not fill the grid"]
    across = [(x, y) for y in range(rows) for x in range(0, cols, DACTYL)]
    down = [(x, y) for x in range(cols) for y in range(0, rows, SPONDEE)]
    dactyls = ["".join(held[x + k, y] for k in range(DACTYL)) for x, y in across]
    spondees = ["".join(held[x, y + k] for k in range(SPONDEE)) for x, y in down]
    left, states = Counter(elided), {(0, 0, ())}
    for n, line in enumerate(lines, 1):
        printed = {(m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("text") == str(n)}
        states = {s for s in states if printed <= {*across[s[0]:s[0] + 1], *down[s[1]:s[1] + 1]}}
        if not states:
            return [f"openGrid feet: line {n} does not begin where the page prints its number"]
        words = [re.sub(r"[^A-Z]", "", item["solution"]) for item in line]
        states = {end for s in states for end in _scanned(words, dactyls, spondees, s, left)}
        if not states:
            return [f"openGrid feet: line {n}, {' '.join(words)}, is not the next six feet of the grid"]
    if (len(dactyls), len(spondees), tuple(sorted(elided))) not in states:
        return [f"openGrid feet: the letters elided are not those of {elided or 'no word'}"]
    return []
