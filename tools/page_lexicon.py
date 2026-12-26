"""/learn/, /abbreviations/ and /indicators/, and the clue examples their words link to.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import functools
import json
import re
from datetime import date

import build_abbreviations  # one glossary, rendered into every page that shows it
import clue_types  # the one list of clue types, their labels and blurbs
import series as series_meta  # what each series IS; see tools/series.py
import page_cache  # last build's puzzle pages, reused when nothing moved
from groups import entry_id
# Which (type, key) pairs a clue's indicators give: shared with the burn's
# indicator cover (tools/indicator_cover.py).
from indicator_keys import clue_pairs
from page_html import BASE, FOOTER, ROOT, breadcrumb_ld, esc, head, ld, masthead, solve_url


# ----------------------------------------------------------------- learn page

def learn_page():
    """Render tools/tutorial.html as the lesson, at /learn/.

    That fragment is the whole lesson and this is its only home.
    """
    inner = (ROOT / "tools" / "tutorial.html").read_text(encoding="utf-8")
    # The page leads with its own h1, so every heading in the fragment moves up
    # one: sections become h2, subsections h3. One pass, because two would run
    # the headings it had just rewritten through the next rule.
    inner = re.sub(r"<(/?)h([234])\b", lambda m: f"<{m.group(1)}h{int(m.group(2)) - 1}", inner)
    # The glossary has its own URL. Repeating it here would put
    # the same table on two indexable pages competing for the same query, so the
    # lesson points at it instead.
    inner = re.sub(
        re.escape(build_abbreviations.MARK_START) + ".*?" + re.escape(build_abbreviations.MARK_END),
        '<h2 id="abbreviations">Common abbreviations</h2>\n'
        "<p>Setters often swap a word for its standard abbreviation. <em>Street</em> gives "
        "<code>ST</code>, <em>company</em> gives <code>CO</code> and <em>sailor</em> gives "
        "<code>AB</code>, short for able seaman. These are not secret codes made up for crosswords. "
        "They are the abbreviations a dictionary lists (Chambers, the one most setters use, has "
        "nearly all of them), plus a few fixed sets such as Roman numerals, chemical symbols and "
        "compass points. So when a short piece puzzles you, look the word up: the abbreviation will "
        "be there. The same few hundred come up again and again, mostly in charades, so they soon "
        "become familiar: "
        f'<a href="{BASE}/abbreviations/">see all '
        f'{len(build_abbreviations.by_word())} abbreviations used in these puzzles &rarr;</a></p>',
        inner, flags=re.S)

    # The indicator lists are the corpus's, ranked, not a hand-picked few.
    inner = re.sub(r"<!-- indicators: (\w+) -->", learn_indicators, inner)
    # "How to solve cryptic crosswords" is the phrase people search; the page
    # sat on page two (position ~18) under a title that never said "solve".
    title = "How to solve cryptic crosswords: a beginner's guide with examples"
    desc = ("Every cryptic clue is a definition plus wordplay. Learn to spot which is "
            "which, then the main clue types (anagram, charade, container, hidden word, "
            "homophone and more), each with a worked example.")
    canonical = f"{BASE}/learn/"
    crumbs = [("Cryptic Teacher", "/"), ("How cryptic clues work", "/learn/")]
    page_ld = {"@context": "https://schema.org", "@type": "Article",
               "headline": title, "url": canonical, "description": desc,
               "author": {"@type": "Person", "name": "Paul Tarjan",
                          "url": "https://paultarjan.com/"},
               "isAccessibleForFree": True}
    body = [
        masthead(crumbs),
        '<main class="static-main tutorial-static">',
        "<h1>How to solve cryptic crosswords</h1>",
        inner,
        f'<p class="s-cta"><a class="cta" href="{BASE}/">Now try a real puzzle, '
        f'with hints &rarr;</a></p>',
        "</main>",
    ]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER

# --------------------------------------------------------- abbreviations page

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


# How many readings the "Most common" list shows: the head a new solver should
# learn first. The rest are in the A-to-Z list below it, each with its count.
COMMON_TOP = 40


def abbreviations_page(blocks):
    """The glossary as a document of its own.

    A lookup table is a destination, not a chapter: somebody who wants to know
    what CH means in a crossword is not reading a beginner's guide, and a query
    that specific deserves a URL that answers it in the first screen. Rendered
    from build_abbreviations.table() through the same function that writes the
    in-app table, so the page a search lands on and the row a hint jumps to
    cannot disagree.
    """
    senses = build_abbreviations.by_word()
    n = len(senses)
    links = clue_links(senses, blocks)
    title = f"Cryptic crossword abbreviations — {n:,} of them, A to Z"
    desc = (f"All {n:,} abbreviations cryptic crossword setters use in these puzzles, listed "
            "by word: street is ST, company is CO, right is R. Every one comes from a real "
            f"published puzzle, and {len(links):,} of them link to a clue that uses it, "
            "explained.")
    canonical = f"{BASE}/abbreviations/"
    crumbs = [("Cryptic Teacher", "/"), ("How cryptic clues work", "/learn/"),
              ("Abbreviations", "")]
    page_ld = {"@context": "https://schema.org", "@type": "DefinedTermSet",
               "name": "Cryptic crossword abbreviations", "url": canonical,
               "description": desc,
               "hasDefinedTerm": [
                   {"@type": "DefinedTerm", "name": w,
                    "description": f"stands for {', '.join(sorted(senses[w]))}",
                    "url": f"{canonical}#{build_abbreviations.anchor(w)}"}
                   for w in sorted(senses)]}
    body = [
        masthead(crumbs),
        '<main class="static-main tutorial-static">',
        "<h1>Cryptic crossword abbreviations</h1>",
        "<p>Setters often swap a word for a short, fixed set of letters. <em>Street</em> "
        "becomes <code>ST</code>. <em>Company</em> becomes <code>CO</code>. Each is the "
        "standard abbreviation a dictionary gives for its word (Chambers, the one most setters "
        "use, lists nearly all of them), so a piece you do not recognise can be looked up. "
        "The same few hundred come up again and again, so they are the quickest thing a new "
        "solver can learn.</p>",
        "<p>You will meet them most in charades, where the answer is built from small "
        "pieces: <em>company</em> + <em>street</em> gives CO + ST, which is COST. Some words "
        "stand for more than one set of letters. Try each one until the pieces build a word "
        "that matches the definition.</p>",
        "<p>Find the word from your clue; the letters it stands for are next to it, "
        "most used first, each with the number of clues in these puzzles that use it. "
        "Every one is an abbreviation Wiktionary or Wikipedia's list of crossword "
        "abbreviations gives and a clue "
        "here uses, plus the codes in the sets below.</p>",
        f"<p>{len(links):,} of the words are links to a real clue that uses that "
        "abbreviation, explained step by step.</p>",
        '<h2 id="most-common">Most common</h2>',
        f"<p>The {COMMON_TOP} abbreviations clues use most, with how many clues used "
        "each. Learn these first.</p>",
        build_abbreviations.common_html(senses, COMMON_TOP),
        '<h2 id="families">Families to learn whole</h2>',
        "<p>Some abbreviations come in sets. Learn the set once and you know every "
        "member. The sets, and the members of each, run most used first.</p>",
        build_abbreviations.families_html(),
        '<h2 id="a-to-z">A to Z</h2>',
        build_abbreviations.table_html(senses, links),
        f'<p class="s-cta"><a class="cta" href="{BASE}/learn/">New to cryptics? '
        f'Learn how the clues work &rarr;</a></p>',
        "</main>",
    ]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER

# ------------------------------------------------------------ indicators page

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
    for a clue we have not annotated (fetch_puzzle.with_blog_facts).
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


# How many of a type's indicators /learn/ shows: the head, where a beginner's
# time goes. The long tail is one link away on /indicators/.
LEARN_INLINE = 6


def learn_indicators(m):
    """A /learn/ marker, <!-- indicators: TYPE -->, as that clue type's own
    line: its most used indicators, with how many clues used each, and a link
    to the type's full list on /indicators/. Each lesson section carries its
    own, rather than one table of every type at the end of the lesson."""
    t = m.group(1)
    if t not in INDICATOR_TYPES:
        raise SystemExit(f"tools/tutorial.html marks indicators for {t!r}, which "
                         "/indicators/ has no section for (INDICATOR_TYPES).")
    top = ranked_indicators(t)[:LEARN_INLINE]
    if not top:
        return ""
    label = type_label(t)
    words = build_abbreviations.LIST_SEP.join(
        f'<em>{esc(indicator_label(k))}</em>{build_abbreviations.count_html(c)}' for k, c in top)
    return (f'<span class="learn-inds">Most used {label} indicators: {words} '
            f'&middot; <a href="{BASE}/indicators/#{t}">all {label} indicators &rarr;</a></span>')


def indicator_label(key):
    """indicators.json's key as a reader would write it."""
    return re.sub(r"\bspooner(s?)\b", lambda m: "Spooner" + ("’s" if m.group(1) else ""),
                  key.lower())


def indicators_page(found):
    """Every indicator the corpus has seen, by type, most used first.

    The counts are clues, off the solving blogs and this site's own annotations
    (tools/letter_facts.py --lexicons). An indicator links to one clue on a
    puzzle page that uses it (clue_indicators), explained by us where we can.
    """
    lex = indicator_lexicon()
    unknown = sorted(set(lex) - set(INDICATOR_TYPES))
    lex = {**lex, **role_lexicon()}
    types = [t for t in INDICATOR_TYPES if lex.get(t)]
    if unknown:
        raise SystemExit(f"{INDICATORS.relative_to(ROOT)} has indicator types the "
                         f"/indicators/ page does not explain: {', '.join(unknown)}. "
                         "Add each to INDICATOR_TYPES in tools/page_lexicon.py.")
    # A kind's words are already in its parent's list: counted once.
    counted = [t for t in types if t not in INDICATOR_KINDS]
    families = counted
    kinds_of = {t: [k for k in types if k in INDICATOR_KINDS and INDICATOR_KINDS[k][0] == t]
                for t in families}
    # A list ranks; it does not pad: a word with no example clue on a page this
    # run writes is left off.
    def ranked_indicators(t):
        return [(k, n) for k, n in globals()["ranked_indicators"](t) if (t, k) in found]

    total = sum(len(ranked_indicators(t)) for t in counted)

    def item(t, k, n):
        _, pid, eid = found[(t, k)]
        return (f'<a href="{solve_url(pid, eid)}">{esc(indicator_label(k))}</a>'
                + build_abbreviations.count_html(n))

    # Searches name the kind ("anagram indicators", "reversal indicators"), so
    # the title names the commonest kinds; the count moves to the snippet.
    title = "Cryptic crossword indicators: anagram, reversal, container and more"
    desc = (f"{total:,} cryptic crossword indicators, grouped by what they tell you to do "
            "(anagram, container, reversal, hidden word, homophone and more), ranked by "
            "how many real clues use them, each linked to a clue that does.")
    canonical = f"{BASE}/indicators/"
    crumbs = [("Cryptic Teacher", "/"), ("How cryptic clues work", "/learn/"),
              ("Indicators", "")]
    page_ld = {"@context": "https://schema.org", "@type": "DefinedTermSet",
               "name": "Cryptic crossword indicators", "url": canonical, "description": desc}
    body = [
        masthead(crumbs),
        '<main class="static-main tutorial-static">',
        "<h1>Cryptic crossword indicators</h1>",
        "<p>An indicator is the word in a clue that tells you what to do with the letters. "
        "In <em>Woman found in Oregon or Maine (5)</em>, the words <em>found in</em> say "
        "the answer is hidden in the words that follow: oregO<strong>N OR MA</strong>ine "
        "gives NORMA. Spot the indicator and you know what kind of clue you have.</p>",
        f"<p>These {total:,} indicators were counted in tens of thousands of solved clues, "
        "from solving blogs and from this site's own explanations. The number after each "
        "word is how many clues used it that way. The same word can do more than one job: "
        "<em>about</em> is a container, but it can also mean an anagram. "
        "Each word links to a real clue that uses it.</p>",
        "<p>Jump to: " + build_abbreviations.LIST_SEP.join(
            f'<a href="#{t}">{type_label(t)}</a>' + (
                " (" + ", ".join(f'<a href="#{k}">{KIND_TITLES[k].lower()}</a>' for k in kinds_of[t])
                + ")" if kinds_of[t] else "")
            for t in families) + "</p>",
    ]
    def words(t, ranked, lesson=None, heading=None):
        """An optional h3 and lesson, then the ranked Most used line and All N toggle."""
        top, rest = ranked[:15], ranked[15:]
        out = []
        if not ranked:
            return out
        if heading:
            out.append(f'<h3 id="{heading[0]}">{heading[1]}</h3>')
        if lesson:
            out.append(f"<p>{lesson}</p>")
        out.append("<p><strong>Most used:</strong> "
                   + build_abbreviations.LIST_SEP.join(item(t, k, n) for k, n in top) + "</p>")
        if rest:
            out += [f"<details><summary>All {len(ranked):,}</summary>",
                    "<p>" + build_abbreviations.LIST_SEP.join(item(t, k, n) for k, n in rest) + "</p>",
                    "</details>"]
        return out

    for t in families:
        body += [f'<h2 id="{t}">{type_label(t).capitalize()}</h2>',
                 f"<p>{INDICATOR_TYPES[t]}</p>"]
        subs = kinds_of[t]
        if not subs:
            body += words(t, ranked_indicators(t))
            continue
        used = set()
        for kind in subs:
            used |= set(lex[kind])
            body += words(kind, ranked_indicators(kind), INDICATOR_TYPES[kind],
                          (kind, KIND_TITLES[kind]))
        other = [(k, n) for k, n in ranked_indicators(t) if k not in used]
        if other:
            body += words(t, other, None, (f"{t}-other", "Other"))
    body +=[f'<p class="s-cta"><a class="cta" href="{BASE}/learn/">New to cryptics? '
             f'Learn how the clues work &rarr;</a></p>', "</main>"]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER
