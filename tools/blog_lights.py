"""Which light each answer of a Guardian puzzle goes in, by fifteensquared's post on it.

A post goes through the puzzle under an Across and a Down heading, each clue
opening with its number and printing the answer in capitals. Only the numbers
and directions are read, against answers already in hand: rows() says where
the post puts each of `words`. tools/file_answer_lists.py settles a tied grid
by them. Reads the posts tools/fetch_fifteensquared.py saved; no network.
"""
import functools
import html
import re

import clue_text
import downloads
import media_manifest

POSTS = downloads.FIFTEENSQUARED / "posts"
#: fetch_fifteensquared's category of the Guardian's daily cryptics.
GUARDIAN = 7

HEADING = re.compile(r"\W*(across|down)\b(?:\s+clues?)?\W*$", re.I)
#: A clue's number as it opens a line: "7.", "12", "8d", "9,19,20", "1/5 down".
NUMBER = re.compile(r"\s*(\d{1,2})((?:\s*(?:[,/&+]|and)\s*\d{1,2}\s*(?:a|d|ac|dn|across|down)?\b)*)"
                    r"\s*(?:(?:a|d|ac|dn|across|down)\b)?(?![\d'’%])[\s.):,–-]*(.*)", re.I | re.S)
#: A run of capitals, its words spaced, hyphened or apostrophed.
CAPITALS = re.compile(r"[A-Z][A-Z'’‘ .-]*[A-Z]|[A-Z]")
#: A stray mark typed inside an answer: "HARD=BOILED", "ATHL;ETIC".
SLIP = re.compile(r"(?<=[A-Z])[=;“”](?=[A-Z])")
#: The highest clue number a post is believed on.
TOP = 45


def segments(text):
    """[(light, text)] of a post's clues in order; the light is None for one
    that numbers several (a linked answer, whose parts it does not split)."""
    out, way, last, light = [], None, 0, None
    lines = text.split("\n")
    for at, line in enumerate(lines):
        head = HEADING.match(line)
        # DOWN and ACROSS are answers too, set alone under an open light.
        if head and not (light and clue_text.heading_word_answers(
                line, None, next((int(n.group(1)) for n in map(NUMBER.match, lines[at + 1:]) if n), None), last)):
            way, last, light = head.group(1).lower(), 0, None
            continue
        m = NUMBER.match(line) if way else None
        # A number that does not rise is the write-up's own ("2 definitions").
        if m and last < int(m.group(1)) <= TOP:
            last = int(m.group(1))
            light = [None if m.group(2).strip() else (last, way), [m.group(3)]]
            out.append(light)
        elif light:
            light[1].append(line)
    return [(k, "\n".join(lines)) for k, lines in out]


def rows(text, words):
    """[(ANSWER, number, direction)] for the `words` a post's clues print: the
    first run of capitals in a clue's part that is, or opens with, one of them
    ("EMPEROR E[nglish] + MP")."""
    want, out = set(words), []

    def answer(run):
        parts = [re.sub(r"[^A-Z]", "", w) for w in run.split()]
        opened = ("".join(parts[:k]) for k in range(len(parts), 0, -1))
        return next((w for w in opened if len(w) > 2 and w in want), None)

    for light, part in segments(text):
        hit = next(filter(None, map(answer, CAPITALS.findall(SLIP.sub("", part)))), None) if light else None
        if hit:
            out.append((hit, *light))
    return out


@functools.lru_cache(maxsize=None)
def _index():
    """{puzzle number: [post id]} of the Guardian posts saved."""
    from blog_facts import post_numbers
    out = {}
    for r in media_manifest.posts(POSTS).values():
        if GUARDIAN in (r.get("categories") or ()):
            for n in post_numbers(html.unescape(r["title"])):
                out.setdefault(n, []).append(r["id"])
    return out


def guardian(number, words):
    """rows() of the post on Guardian `number`, [] when none is saved."""
    from blog_facts import MARKS, flatten, load_post
    found = []
    for post in _index().get(number, ()):
        try:
            text = flatten(load_post(POSTS / f"{post}.json")["content"])
        except OSError:
            continue
        got = rows(re.sub(f"[{MARKS}]", "", text), words)
        if len(got) > len(found):
            found = got
    return found
