"""Put a Guardian puzzle's printed stars back on its clues.

The page's JSON drops the "*" the paper prints by some clues, leaving a preamble
about "asterisked clues" that names none (cryptic-25340). The puzzle's own PDF,
linked from the same JSON, has them: "1,23*  Principle of ...", "4* A fool ...".

Where the stars cannot be had (no PDF, one that will not read, or a starred clue
in it that matches none of ours) the puzzle is filed all the same, its preamble
held back and marked `awaitsPreamble`: it is on the site, no annotator is sent
it, and `fetch_puzzle.py --refresh-unsolved` asks again, which brings preamble
and stars together. puzzle_integrity.check_new_stars is the refusal this answers.
"""
import io
import re
import unicodedata

import puzzle_integrity

# "24,8*  Setter", "4* A fool", "*6 Clue", "6 *Clue": a clue's number at the head
# of a line, with a star on one side of it.
HEAD = re.compile(r"(?m)^[ \t]*(\*)?[ \t]*(\d{1,2})(?:[ \t]*,[ \t]*\d{1,2})*"
                  r"(?:[ \t]*(?:across|down))?[ \t]*(\*)?")
# Enough of a clue's letters to tell it from the other light of the same number.
PREFIX = 20


def letters(text):
    """`text` as bare lower-case letters and figures: a PDF breaks words over
    lines and curls quotes."""
    return "".join(c for c in unicodedata.normalize("NFKD", text).lower() if c.isalnum())


def starred_entries(printed, entries):
    """The entries whose clue `printed` (a PDF's text) stars, matched by number
    and by the clue's own words, which settle across or down. None when it stars
    none, or a starred line is not exactly one entry's."""
    found = []
    for m in HEAD.finditer(printed):
        if not (m[1] or m[3]):
            continue
        after = letters(printed[m.end():m.end() + 200])
        hits = []
        for e in entries:
            want = letters(e["clue"].get("text") or "")[:PREFIX]
            if e["number"] == int(m[2]) and want and after.startswith(want):
                hits.append(e)
        if len(hits) != 1:
            return None
        found.append(hits[0])
    return found or None


def pdf_text(data):
    import pypdf
    return "\n".join(page.extract_text() or "" for page in pypdf.PdfReader(io.BytesIO(data)).pages)


def restore(puzzle, held, pdf_url, get):
    """Star the clues of `puzzle` (in place) where its preamble says some are and
    the page served none. A star the `held` file has on the same words stays;
    otherwise they are read off the PDF at `pdf_url`, fetched by `get(url)`."""
    def starred():
        return any("*" in (e["clue"].get("text") or "") for e in puzzle["entries"])

    if not puzzle_integrity.STARRED_CLAIM.search(puzzle.get("preamble") or "") or starred():
        return
    had = {(e["number"], e["direction"]): e["clue"].get("text") or ""
           for e in (held or {}).get("entries") or []}
    for e in puzzle["entries"]:
        text = had.get((e["number"], e["direction"]), "")
        if "*" in text and letters(text) == letters(e["clue"].get("text") or ""):
            e["clue"]["text"] = text
    if starred():
        return
    why, marked = "the page links no PDF", None
    if pdf_url:
        why = "its PDF stars no clue of ours"
        try:
            marked = starred_entries(pdf_text(get(pdf_url)), puzzle["entries"])
        except Exception as err:  # any failure to read it holds the preamble, never the puzzle
            why = f"its PDF could not be read ({type(err).__name__}: {err})"
    if marked:
        for e in marked:
            e["clue"]["text"] = "* " + e["clue"]["text"].lstrip()
        return
    puzzle.pop("preamble")
    puzzle["awaitsPreamble"] = True
    print(f"{puzzle['id']}: the preamble stars clues and {why}; filed with the preamble held back "
          f"(awaitsPreamble), --refresh-unsolved asks again")
