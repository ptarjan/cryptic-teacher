"""The abbreviations and indicators the learn pages list, and the clue example each word links to.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import functools
import json
import re
from datetime import date

import clue_types  # the one list of clue types, their labels and blurbs
import series as series_meta  # what each series IS; see tools/series.py
import page_cache  # last build's puzzle pages, reused when nothing moved
from groups import entry_id
# Which (type, key) pairs a clue's indicators give: shared with the burn's
# indicator cover (tools/indicator_cover.py).
from indicator_keys import clue_pairs
from page_html import ROOT, esc, solve_url


# -------------------------------------------------------------- abbreviations

_NOT_AZ09 = re.compile(r"[^A-Z0-9]")


def letters_of(s):
    """A block's `gives` and a glossary key reduced to the same comparable form."""
    return _NOT_AZ09.sub("", (s or "").upper())


def fragment_re(word):
    """The word as it may appear in a clue fragment: whole, singular or plural.

    Nothing looser. A link from the glossary is a promise that the clue at the
    other end uses this convention, and a solver who follows "car" into a clue
    about care has been sent somewhere worse than nowhere.
    """
    tail = "(?:es)?" if re.search(r"(?:s|x|z|ch|sh)$", word) else "s?"
    return re.compile(r"\b" + re.escape(word) + tail + r"\b")


def clue_blocks(blocks, puz, page):
    """Add one puzzle's annotated wordplay to blocks, {letters: [candidate]},
    for clue_links() to choose from.

    Every candidate is verified against the puzzle page this same run writes,
    anchor included, so the glossary can never outlive the clue it cites. It is
    called with each page as it is rendered, because the pages are not kept.
    """
    for e in puz["entries"]:
        ann = e.get("annotation") or {}
        if f'id="{esc(entry_id(e))}"' not in page:
            continue
        prose = ann.get("explanation") or {}
        depth = len((prose.get("walkthrough") or "") + (prose.get("definitionFit") or ""))
        for b in ann.get("blocks") or []:
            frag = (b.get("clueFragment") or "").lower()
            key = letters_of(b.get("gives"))
            if key and frag:
                blocks.setdefault(key, []).append(
                    (frag, depth + len(b.get("note") or ""),
                     (series_meta.puzzle_day(puz) or date.min).toordinal(), puz["id"], entry_id(e)))


def clue_links(senses, blocks):
    """word -> the URL of one annotated clue whose wordplay uses that convention; `blocks` is glossary_blocks().

    A word matches a block when the block's letters are one of that word's
    senses and the block's clue fragment contains the word. Words no clue can be
    shown to use stay plain text; the glossary lists more conventions than the
    archive has yet demonstrated, and a link nobody can check is a false
    claim.

    Where several clues qualify: the one in the puzzle carrying the fewest
    glossary links so far, so the glossary's rows lead into the whole archive
    rather than all into one puzzle; then the fullest annotation; then the
    newest puzzle. Nothing is broken by chance — an unstable choice would make
    the nightly rebuild commit churn.
    """
    used, out = {}, {}
    # Each letters' clues by fragment, so a fragment many clues share is searched once a word.
    for word in sorted(senses):
        pat = fragment_re(word)
        found = [c for k in senses[word] for frag, clues in blocks.get(letters_of(k), {}).items()
                 if word in frag and pat.search(frag) for c in clues]
        if not found:
            continue
        _, _, _, pid, eid = min(found, key=lambda c: (used.get(c[3], 0), -c[1], -c[2],
                                                      c[3], c[4]))
        used[pid] = used.get(pid, 0) + 1
        out[word] = solve_url(pid, eid)
    return out


# ----------------------------------------------------------------- indicators

INDICATORS = ROOT / "tools" / "data" / "lexicons" / "indicators.json"
# Page order and the one-line lesson for each clue_types name indicators.json keys.
INDICATOR_TYPES = {
    "anagram": "Mix up the letters of the fodder next to it. <em>Out</em>, <em>new</em> "
               "and <em>drunk</em> all say the letters are in a mess.",
    "container": "Put one piece inside another. <em>About</em>, <em>holding</em> and "
                 "<em>wearing</em> say which piece goes round which.",
    "reversal": "Read a piece backwards. <em>Back</em> and <em>returned</em> are the "
                "usual words; in a down clue, <em>up</em> and <em>raised</em>.",
    "hidden_word": "The answer is written out in the clue, running across the words. "
                   "<em>Some</em> and <em>part of</em> tell you to look for it.",
    "homophone": "The answer sounds like another word. <em>We hear</em>, "
                 "<em>reportedly</em> and <em>on the radio</em> point at sound.",
    "deletion": "Take letters away. <em>Almost</em> and <em>endlessly</em> drop the last "
                "letter; <em>headless</em> drops the first.",
    "letter_selection": "Take only some letters. <em>Initially</em> gives first letters, "
                        "<em>finally</em> last ones, and <em>regularly</em> every other one.",
    "charade": "Put pieces side by side. These words tell you the order: "
               "<em>following</em> and <em>behind</em> put one piece after another.",
    "spoonerism": "Swap the first sounds of two words, as Dr Spooner was said to do: "
                  "<em>tons of soil</em> for <em>sons of toil</em>.",
}
assert set(INDICATOR_TYPES) <= set(clue_types.NAMES)

# Ops the blog-voted indicators.json never names but our annotations do, read
# from tools/data/indicator_roles.json (tools/build_indicator_roles.py): the
# annotated corpus's count of each indicator word per op. They follow the
# types above, after the lexicon's own.
ROLE_INDICATOR_TYPES = {
    "substitution": "Swap one piece for another. <em>For</em>, <em>replacing</em> and "
                    "<em>instead of</em> say which letters come out and which go in.",
    "cycling": "Move the end letters round to the other end. <em>Cycling</em>, "
               "<em>first to last</em> and <em>back to front</em> turn ROTA into OTAR.",
    "palindrome": "The answer reads the same both ways. <em>Either way</em> and "
                  "<em>whichever way you look at it</em> say so.",
}
ROLE_MIN_USES, ROLE_MIN_SHARE = 20, 0.5
INDICATOR_TYPES.update(ROLE_INDICATOR_TYPES)
assert set(INDICATOR_TYPES) <= set(clue_types.NAMES)

# The kinds of letter selection and deletion, from tools/data/indicator_kinds.json
# (tools/build_indicator_roles.py): {page section: (parent type, kind key, label,
# lesson)}. They are not clue types, so each has a label of its own and sits
# on the page after its parent; a clue links to one when its indicator is
# that parent's and the corpus files the word under that kind.
INDICATOR_KINDS = {
    "first_letters": ("letter_selection", "letter_selection:first", "first-letter",
                      "Take the first letter of each word. <em>Initially</em>, <em>at first</em> "
                      "and <em>leader of</em> point at the start."),
    "last_letters": ("letter_selection", "letter_selection:last", "last-letter",
                     "Take the last letter. <em>Finally</em>, <em>ultimately</em> and "
                     "<em>end of</em> point at the finish."),
    "middle_letters": ("letter_selection", "letter_selection:middle", "middle-letter",
                       "Take the letter or letters in the middle. <em>Heart of</em>, "
                       "<em>centre of</em> and <em>core of</em> point inside."),
    "outer_letters": ("letter_selection", "letter_selection:outer", "outer-letter",
                      "Take the first and last letters. <em>Extremely</em>, <em>case of</em> "
                      "and <em>on vacation</em> point at both ends."),
    "alternate_letters": ("letter_selection", "letter_selection:alternate", "alternate-letter",
                          "Take every other letter. <em>Regularly</em>, <em>oddly</em> and "
                          "<em>periodically</em> say to skip one, then take one."),
    "nth_letter": ("letter_selection", "letter_selection:nth", "numbered-letter",
                   "Take the letter at a stated place, such as the second or the fifth. "
                   "These words name where."),
    "head_deletion": ("deletion", "deletion:head", "head-deletion",
                      "Drop the first letter. <em>Headless</em>, <em>topless</em> and "
                      "<em>beheaded</em> take the start off."),
    "tail_deletion": ("deletion", "deletion:tail", "tail-deletion",
                      "Drop the last letter. <em>Mostly</em>, <em>almost</em> and "
                      "<em>short</em> take the end off."),
    "heart_deletion": ("deletion", "deletion:heart", "heart-deletion",
                       "Drop the middle letter or letters. <em>Heartless</em>, "
                       "<em>gutted</em> and <em>disheartened</em> take the centre out."),
    "outer_deletion": ("deletion", "deletion:outer", "outer-deletion",
                       "Drop the first and last letters, leaving the inside."),
    "named_deletion": ("deletion", "deletion:named", "named-letter deletion",
                       "Take out the piece the clue names, wherever it sits, as <em>loveless</em> "
                       "takes out LOVE. <em>Without</em>, <em>leaving</em> and <em>not</em> only say "
                       "to remove; the named piece decides where the letters come from."),
}
# The kinds of deletion that say where the cut is; a deletion word with none of
# them is a named-piece deletion.
POSITIONAL_DELETIONS = ("deletion:head", "deletion:tail", "deletion:heart", "deletion:outer")
# The h3 under a family's h2 for each kind.
KIND_TITLES = {
    "first_letters": "First letters", "last_letters": "Last letters",
    "middle_letters": "Middle letters", "outer_letters": "Outer letters",
    "alternate_letters": "Alternate letters", "nth_letter": "Nth letter",
    "head_deletion": "Head", "tail_deletion": "Tail", "heart_deletion": "Heart",
    "outer_deletion": "Outer", "named_deletion": "Named piece",
}
assert set(KIND_TITLES) == set(INDICATOR_KINDS)
# The page lists a kind after its parent, in the order above.
_ordered = {}
for _t, _blurb in INDICATOR_TYPES.items():
    _ordered[_t] = _blurb
    _ordered.update({k: v[3] for k, v in INDICATOR_KINDS.items() if v[0] == _t})
INDICATOR_TYPES = _ordered


def type_label(t):
    """A page section's name: a clue type's label, or a kind's."""
    return INDICATOR_KINDS[t][2] if t in INDICATOR_KINDS else clue_types.label(t)


@functools.cache
def role_lexicon():
    """{type: {KEY: clues}} for ROLE_INDICATOR_TYPES and INDICATOR_KINDS: each
    word goes under the one op the annotated corpus files it under most (one op
    per indicator), where that is at least ROLE_MIN_USES uses and ROLE_MIN_SHARE
    of its uses. A kind is the one the word is filed under most within its op,
    on the same bar (its uses, and ROLE_MIN_SHARE of the word's uses of that op).
    A deletion word with no positional kind (head, tail, heart, outer) at the
    share bar goes under named_deletion: it only says "remove".
    Keys are indicators.json's (capitals), so a clue's indicator matches."""
    data = ROOT / "tools" / "data"
    roles = json.loads((data / "indicator_roles.json").read_text(encoding="utf-8"))
    kinds = json.loads((data / "indicator_kinds.json").read_text(encoding="utf-8"))
    out = {t: {} for t in (*ROLE_INDICATOR_TYPES, *INDICATOR_KINDS)}
    kind_page = {v[1]: t for t, v in INDICATOR_KINDS.items()}
    for word, counts in roles.items():
        top = max(counts, key=counts.get)
        if not (counts[top] >= ROLE_MIN_USES and counts[top] >= ROLE_MIN_SHARE * sum(counts.values())):
            continue
        if top in ROLE_INDICATOR_TYPES:
            out[top][word] = counts[top]
        mine = {k: n for k, n in kinds.get(word, {}).items() if k.partition(":")[0] == top}
        if mine:
            best = max(mine, key=mine.get)
            total = sum(mine.values())
            if best in kind_page and mine[best] >= ROLE_MIN_USES and mine[best] >= ROLE_MIN_SHARE * total:
                out[kind_page[best]][word] = mine[best]
            elif (top == "deletion" and total >= ROLE_MIN_USES
                  and not any(k in mine and mine[k] >= ROLE_MIN_SHARE * total
                              for k in POSITIONAL_DELETIONS)):
                # NOT, LEAVING, WITHOUT: the word only says "remove", and the
                # clue's named piece decides where the letters come from.
                out["named_deletion"][word] = mine.get("deletion:named", 0) or total
    return out


@functools.cache
def indicator_lexicon():
    """tools/data/lexicons/indicators.json: {type: {key: clues}}."""
    return json.loads(INDICATORS.read_text(encoding="utf-8"))


def clue_indicators(found, puz, page):
    """Add one puzzle's indicators to found, {(type, key): candidate}, keeping
    for each a clue we annotated over one only a blog's facts explain, then a
    clue whose phrase is the key over one whose phrase only contains it, then
    the fullest annotation, then the newest puzzle.

    An indicator counts only under its own `for` (indicator_keys.clue_pairs),
    so "about" links to a container clue from the container list and not to
    an anagram that used it. Like clue_blocks(), every candidate is on a page this same run
    writes, and the page shows the indicator: a blog's facts are on it only
    for a clue we have not annotated (shims.with_blog_facts).
    """
    found.update(indicator_found(indicator_candidates(puz, page), found))


def indicator_candidates(puz, page):
    """clue_indicators()'s inputs from one page, before any lexicon: [(ours,
    depth, day, puzzle id, entry id, indicators)]. What the page cache stores,
    so a moved indicators.json re-matches a stored page without rendering it
    (tools/page_cache.py PER_ENTRY)."""
    out = []
    for e in puz["entries"]:
        ann = e.get("annotation") or e.get("blog") or {}
        if not ann.get("indicators") or f'id="{esc(entry_id(e))}"' not in page:
            continue
        prose = ann.get("explanation") or {}
        out.append((bool(e.get("annotation")),
                    len((prose.get("walkthrough") or "") + (prose.get("definitionFit") or "")),
                    series_meta.puzzle_day(puz) or date.min, puz["id"], entry_id(e),
                    [{k: i[k] for k in ("text", "for") if k in i} for i in ann["indicators"]]))
    return out


def indicator_found(cands, found=None, lexicon=None):
    """{(type, key): (rank, puzzle id, entry id)} for indicator_candidates()
    matched against indicators.json, best first into a copy of `found`."""
    found = dict(found or {})
    roles = role_lexicon() if lexicon is None else {}
    # The types only our own annotations name (substitution, cycling, palindrome)
    # match against the corpus's counts of their words.
    lex = {**indicator_lexicon(), **{t: roles[t] for t in ROLE_INDICATOR_TYPES}} if lexicon is None else lexicon
    for ours, depth, day, pid, eid, inds in cands:
        pairs = dict(clue_pairs(lex, inds))
        # A selection or deletion indicator also counts under its word's kind.
        for (t, key), exact in list(pairs.items()):
            for kind, (parent, _, _, _) in INDICATOR_KINDS.items():
                if parent == t and key in roles.get(kind, ()):
                    pairs[(kind, key)] = exact
        # A kind's words come from the annotated corpus's counts, which
        # indicators.json need not list under the parent (BEGINNING is a
        # first-letter word it has no letter_selection key for): match the
        # kind's own words under the parent's `for`.
        for kind, (parent, _, _, _) in INDICATOR_KINDS.items():
            if roles.get(kind):
                for (_, key), exact in clue_pairs({parent: roles[kind]}, inds).items():
                    pairs.setdefault((kind, key), exact)
        for (t, key), exact in pairs.items():
            rank = (ours, exact, depth, day)
            if (t, key) not in found or found[(t, key)][0] < rank:
                found[(t, key)] = (rank, pid, eid)
    return found


@functools.cache
def indicator_lexicon_hash():
    """What a stored page's indicator candidates were matched against: the
    lexicon and the corpus's counts of each word's role and kind."""
    data = ROOT / "tools" / "data"
    # Plus clue_pairs' code, which is not in the page fingerprint (OPAQUE): a
    # change to it matches the stored candidates again and renders nothing.
    import code_reach
    pairs = code_reach.key("indicator_keys", ["clue_pairs"])
    return "+".join([pairs] + [str(page_cache.file_hash(p)) for p in
                    (INDICATORS, data / "indicator_roles.json", data / "indicator_kinds.json")])


def ranked_indicators(t):
    """indicators.json's [(key, clues)] for type t, most used first."""
    return sorted({**indicator_lexicon(), **role_lexicon()}[t].items(), key=lambda kv: (-kv[1], kv[0]))


def indicator_label(key):
    """indicators.json's key as a reader would write it."""
    return re.sub(r"\bspooner(s?)\b", lambda m: "Spooner" + ("’s" if m.group(1) else ""),
                  key.lower())


