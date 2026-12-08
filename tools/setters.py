"""Which setters have a page (/setters/<slug>/), and under what name: the one rule.

A setter's name is what the puzzle files hold in `setter`. Two spellings that
differ only in case, accents, spacing or punctuation are one person, so a
pseudonym a setter uses in two papers is one page listing both. A byline that
names nobody (anonymous, unknown, an editor, the paper itself) has no page.
build_seo_pages.py draws the pages from groups(); tools/fetch_puzzle.py writes
table() into the index as `setterPages` so the app links a setter's name the
same way the pages do and never to a page that does not exist.
"""
import collections
import re
import unicodedata

import series as series_meta

#: Puzzles a setter needs in the archive to have a page.
MIN_PUZZLES = 5

#: Bylines that name nobody.
NOT_NAMES = {"anonymous", "anon", "unknown", "various", "n/a", "na", "none", "null", "staff", "unnamed",
             "tbc", "tba", "guest", "guest setter", "the setter", "setter", "?", "-"}
#: A byline with one of these words is a role, not a person.
ROLE_WORD = re.compile(r"\b(?:editor|editors|editorial|staff|team|desk)\b", re.IGNORECASE)


def clean(name):
    """The setter as written, with its whitespace tidied; "" for none."""
    return re.sub(r"\s+", " ", str(name or "")).strip()


def slug(name):
    """The URL part for a setter: lower case, accents folded, runs of anything else one hyphen."""
    folded = unicodedata.normalize("NFKD", clean(name)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")


def is_name(name, own=()):
    """Whether a byline names a person or a pseudonym. `own` are the paper names
    (publisher, kind) of the puzzle's series: a paper is not its own setter."""
    n = clean(name)
    return bool(slug(n)) and n.lower() not in NOT_NAMES and not ROLE_WORD.search(n) \
        and n.lower() not in {o.lower() for o in own}


def own_names(p):
    """The names of a puzzle's paper: what a byline that only repeats it says nothing past."""
    s = p.get("series") or "cryptic"
    if series_meta.is_book(s):
        return ()
    # Not the kind: "Everyman" is both a puzzle's kind and the pseudonym it is signed with.
    return (series_meta.publisher(s), series_meta.paper_kind(s))


def groups(puzzles, own=own_names):
    """{slug: (display name, [puzzles])} for every setter with MIN_PUZZLES or
    more. The display name is the spelling most puzzles use (ties: not all capitals, the longer,
    then alphabetical). `own(p)` gives the paper names of p's series."""
    spell = collections.defaultdict(collections.Counter)
    mine = collections.defaultdict(list)
    for p in puzzles:
        if is_name(p.get("setter"), own(p)):
            s = slug(p["setter"])
            spell[s][clean(p["setter"])] += 1
            mine[s].append(p)
    return {s: (min(spell[s], key=lambda n: (-spell[s][n], n.isupper(), -len(n), n)), ps)
            for s, ps in mine.items() if len(ps) >= MIN_PUZZLES}


def table(puzzles, own=own_names):
    """{setter as the files spell it: slug} for every setter with a page: what
    the index carries, so the app need not know the rule."""
    out = {}
    for s, (_, ps) in groups(puzzles, own).items():
        for p in ps:
            out[clean(p["setter"])] = s
            out[p["setter"]] = s
    return dict(sorted(out.items()))
