"""/learn/, /abbreviations/ and /indicators/. The words they list and the clues those link to are page_lexicon's.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import re

import build_abbreviations  # one glossary, rendered into every page that shows it
from page_html import BASE, ROOT, esc, solve_url, static_page
from page_lexicon import (
    INDICATOR_KINDS, INDICATOR_TYPES, INDICATORS, KIND_TITLES, clue_links, indicator_label, indicator_lexicon,
    ranked_indicators, role_lexicon, type_label)

# How many readings the "Most common" list shows: the head a new solver should
# learn first. The rest are in the A-to-Z list below it, each with its count.
COMMON_TOP = 40

# How many of a type's indicators /learn/ shows: the head, where a beginner's
# time goes. The long tail is one link away on /indicators/.
LEARN_INLINE = 6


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
        "<h1>How to solve cryptic crosswords</h1>",
        inner,
        f'<p class="s-cta"><a class="cta" href="{BASE}/">Now try a real puzzle, '
        f'with hints &rarr;</a></p>',
    ]
    return static_page(title, desc, canonical, crumbs, page_ld, body, lesson=True)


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
    ]
    return static_page(title, desc, canonical, crumbs, page_ld, body, lesson=True)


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
    body += [f'<p class="s-cta"><a class="cta" href="{BASE}/learn/">New to cryptics? '
             f'Learn how the clues work &rarr;</a></p>']
    return static_page(title, desc, canonical, crumbs, page_ld, body, lesson=True)
