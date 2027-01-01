"""The lights a running text cites by number and count, "the 23D of 48B (5)" (tools/story_clues.py, tools/barred_lights.py)."""
import re

WAYS = {"a": "across", "b": "across", "r": "across", "ac": "across", "d": "down", "u": "down", "dn": "down",
        "ar": "across", "du": "down", "acr": "across", "dnr": "down"}
#: One cite: "48B", "38 ac rev", "18 dn. rev", "1 dns", "61 rev", "8AR", "8DU", "22"; a letter may stand before it ("un23"), never a figure;
#: a way letter may take the ending of the word its light is, "9Ds", "41Dd".
ONE = r"\d{1,2}(?!\d)(?:\s?(?:[Aa]c|[Dd]n)(?:Rs?\b|s?\b(?:\.?\s+rev\b)?)|(?:AR|DU)\b|\s+rev\b|[ABDRU](?:(?=[sd]\b)|(?![A-Za-z])))?"
#: Cites read on as one answer, "60A+28D (4)", with the count of them all, or of each word, "11U (2, 2, 3)"; and the two numbers a slanting light runs between,
#: "11-59 diag", "'11-67' (3 words diagonal: 1, 4, 8)".
#: A lettered cite may follow an initial, "Way 13A B.38A the Way"; a bare number after a stop is a decimal or "No.38".
CITE = re.compile(rf"(?:(?<![\d,.])|(?<=\b[A-Z]\.)(?=\d{{1,2}}[ABDRU](?![A-Za-z])))({ONE}(?:[-\u2013+.&]{ONE})*)(?!\d|[.,]\d|\.?\s+Q\.\s|-letter)"
                  r"(?:([\s'\u2019]*(?:\(\d words )?diag(?:onal)?\b(?:\s?: ?([\d, ]+)\))?)|\s?\((\d+(?:, ?\d+)*)\))?")
PART = re.compile(r"(\d{1,2})\s?([Aa]cR|[Dd]nR|[Aa]c|[Dd]n|AR|DU|[ABDRU])?s?(\.?\s*rev)?")


def cites(text):
    """[([(number, way or None, backwards)], count or None, whether it is a slanting light, where)] of `text`."""
    return [([(int(n), WAYS.get((way or "").lower()), bool(rev) or way in ("B", "R", "U", "AR", "DU") or way.endswith("R")) for n, way, rev in PART.findall(m[1])],
             sum(map(int, re.findall(r"\d+", m[4] or m[3] or ""))) or None, bool(m[2]), m.start()) for m in CITE.finditer(text)]
