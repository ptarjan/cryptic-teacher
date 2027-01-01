"""One puzzle's page: its clues, breakdowns, walkthroughs and pager.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import json
import re
from datetime import date
from typing import NamedTuple
from urllib.parse import urlparse

import build_abbreviations  # one glossary, rendered into every page that shows it
import clue_types  # the one list of clue types, their labels and blurbs
from enjoyment_stats import listed
import provenance  # solution_detail(), source_url()
import series as series_meta  # what each series IS; see tools/series.py
from shims import blog_annotation, has_blog_hints  # one glob, one reader for every tool
import annotation  # ABBR_ASKED: the abbreviation lookups a page re-checks
# Which clue a puzzle's card shows, and how to describe it. Imported rather than
# reimplemented: the alt text has to describe the picture that was actually
# drawn, and only the generator knows which clue that was.
from make_og_card import alt_text as card_alt
from source_rows import words_counted
import cube  # the clues of a Through list
import damaged_print  # a word the print lost
import groups  # item_entry(): a shared head's further clues
import lettered  # a light's name where the page prints letters
import passage_lights  # the underlined portions of a passage
import third_way
from groups import entry_id
from page_html import (
    BASE, PUZZLE_FOOTER, ROOT, asset, breadcrumb_ld, cesc, clue_html_text, esc, head, ld, masthead, site_card_alt,
    site_url, solve_url)
from page_rows import datestr, kind, number_day, position, publisher
from page_badges import diff_badge, harder_than, joy_badge, setter_fans_badge, setter_fans_said
from puzzle_style import UNRATED
from page_lists import listing_key, listing_path, series_name, series_path, type_key
from page_ratings import setter_link


# ---------------------------------------------------------------- puzzle page

#: Said beside what tools/letter_facts.py read off the letters: it is not the blogger's.
FROM_LETTERS = " <i>worked out from the letters</i>"


def clue_heading(e, pid, anchor, words=False):
    """The opening of a clue's article: its words, its number and the way into the solver on it. `words` is
    clue_html_text's."""
    # Bare elements, one line per clue: web/site.css styles them by position
    # under .s-list, because this runs once per clue on the site and a class on
    # each piece was the bulk of what the pages weighed.
    # The clue's own words are its heading. Most of these pages' search
    # impressions are somebody typing one clue, and a heading is what a search
    # engine matches a result's title and its jump-to link against; the
    # article's id is that link's anchor, which landing.js marks on arrival.
    # Under it, the number, the answer and the way into the solver on this
    # clue, its hint ladder ready: most search visitors cannot be told which
    # clue they came for, so every row carries it.
    num = e.get("lineName") or f"{e['number']} {e['direction']}"
    return [f'<article id="{esc(anchor or entry_id(e))}">',
            # A clue the paper printed blank still heads its row with something.
            f'<h3>{clue_html_text(e["clue"], words) or ("One of the clues below" if "lines" in e["clue"] else "No clue printed")}'
            + "</h3>",
            f'<p><span>{esc(num)}</span>'
            + (f' <a rel="nofollow" href="{solve_url(pid, entry_id(e))}">Try with hints</a>' if pid else "")
            + '</p>']


def definition_line(ann, inferred):
    """The definition and the clue type, one line; none without a definition."""
    if not ann.get("definitions"):
        return []
    kind = clue_types.labels(ann.get("type"))
    # The type is a word from the lesson ("charade", "container"), so its
    # label is the way to the lesson that defines it.
    dfns = " and ".join(f'<dfn>{cesc(d["text"])}</dfn>' for d in ann["definitions"])
    return [f'<p>Definition: {dfns}'
            + (FROM_LETTERS if "definitions" in inferred else "")
            + (f' · <small><a href="{BASE}/learn/">Clue type</a>: '
               f'{esc(kind)}</small>' if kind else "")
            + "</p>"]


def pieces_lines(ann):
    """How the answer is built: each block of wordplay, then the pieces put together."""
    out = []
    blocks = ann.get("blocks") or []
    if blocks:
        rows = "".join(
            f"<li><mark>{cesc(b.get('clueFragment'))}</mark> "
            + (f"→ {esc(b['soundsLike'])} said aloud " if b.get("soundsLike") else "")
            + f"→ <b>{esc(b.get('gives'))}</b>"
            + (f" <i>{esc(b.get('note'))}</i>" if b.get("note") else "")
            # a piece tools/letter_facts.py split the answer into is not the blogger's
            + (FROM_LETTERS if b.get("inferred") else "")
            + "</li>" for b in blocks)
        out.append(f'<p><em>Wordplay, piece by piece:</em></p><ul>{rows}</ul>')
    # The pieces in answer order, so a container's split shows too (LE + ICE + ST
    # + ER): tests/test_formula_math.js checks every such line spells the answer.
    pieces = (ann.get("assembly") or {}).get("pieces")
    if pieces and not ann.get("fromBlog"):
        out.append("<p><em>Put together:</em> " + " + ".join(esc(p) for p in pieces)
                   + f" = <b>{esc(''.join(pieces))}</b></p>")
    return out


def indicator_lines(ann, inferred):
    """The indicators: ours each with its note, a blog's as a bare list."""
    out = []
    # Skip any indicator without a written note rather than print an empty one.
    noted = [i for i in ann.get("indicators") or () if i.get("note")]
    if noted:
        rows = "".join(f'<li><mark>{cesc(i["text"])}</mark> — {esc(i["note"])}</li>' for i in noted)
        out.append(f'<p><em>Indicators:</em></p><ul>{rows}</ul>')
    # A blog's marked indicators carry no note of their own; the app lists them
    # bare too.
    if ann.get("fromBlog") and ann.get("indicators"):
        out.append('<p><em>Indicators:</em> '
                   + build_abbreviations.LIST_SEP.join(f'<mark>{cesc(i["text"])}</mark>' for i in ann["indicators"])
                   + (FROM_LETTERS if "indicators" in inferred else "")
                   + "</p>")
    return out


def blog_credit(inferred, blog_note):
    """Whose words a blog's clue shows, and which of them were read off the letters. With no `blog_note` the page
    has said the first."""
    read = listed([name for key, name in (("definitions", "definition"), ("type", "clue type"),
                                          ("indicators", "indicators")) if key in inferred]).capitalize()
    if blog_note:
        return ['<p class="muted">'
                + (f"{read} worked out from the letters, the rest marked up from the blogger\'s write-up; "
                   if read else "Marked up from the blogger\'s write-up; ")
                + 'our own explanation is not written yet.</p>']
    if read:
        return [f'<p class="muted">{read} worked out from the letters, '
                'not the blogger\'s.</p>']
    return []


def no_explanation(e):
    """The line under a clue that nothing explains."""
    # Two different silences, and telling them apart is the whole point —
    # the same split app.js makes off clue.missing. "No explanation yet"
    # promises a ladder that is coming; a clue the paper printed blank has
    # no ladder ever, because there is no clue. Say which, or the reader
    # hunts the grid for wordplay that was never printed.
    # A blank clue printed on purpose still yields its answer. Without the
    # reason the page shows an answer and no way to get to it, so the
    # hand-written clue.missingNote carries it; the annotation queue never
    # writes one, having no words to read.
    if e["clue"].get("redacted"):
        return '<p class="muted">This clue is redacted by the puzzle\'s own device, so there is no wordplay to explain.</p>'
    if e["clue"].get("unsourced"):
        return ('<p class="muted">The paper printed a clue here, but no copy we have found has its words, '
                'so we have neither the clue nor its answer.</p>')
    if "lines" in e["clue"]:
        return '<p class="muted">The page ties no clue to this light: finding which it answers is part of the puzzle.</p>'
    if e["clue"].get("missing"):
        if e.get("lineName"):
            return '<p class="muted">The page prints no clue for this light, only its ' + (
                "number in the grid.</p>" if lettered.half(e) else "letter in the grid, which other clues use.</p>")
        why = (esc(e["clue"]["missingNote"]) if "missingNote" in e["clue"]
               else "With no clue, there is no wordplay to explain.")
        return f'<p class="muted">The paper printed no clue here. {why}</p>'
    return '<p class="muted">No explanation yet.</p>'


def clue_html(e, blog_note=True, pid=None, puz=None, anchor=None):
    """One clue: text, answer, and whatever explanation exists for it.

    blog_note=False when the page says once, above the clues, that every
    explanation on it is marked up from the blog, so each clue need not.

    Un-annotated puzzles fall through to clue-and-answer only. That is thinner
    than an annotated page but it is not filler — it is the specific thing
    somebody searching "guardian cryptic 30073 answers" wants, and it is
    honestly labelled rather than padded out.

    `anchor` is the article's id when it is not the light's own: a shared
    head's further clue (groups.further) is item_entry()'s entry under "28-across~2",
    the id the app gives its virtual lead.
    """
    ann = e.get("annotation") or blog_annotation(e, puz) or {}
    answer = (None if ann.get("fromBlog") else ann.get("answer")) or annotation.whole_answer(e, puz) or ""  # a linked lead shows its whole answer
    # A definition, type or indicators tools/letter_facts.py read off the letters are not the blogger's.
    inferred = (e.get("blog") or {}).get("inferred", ()) if ann.get("fromBlog") else ()
    prose = ann.get("explanation") or {}
    bits = [*clue_heading(e, pid, anchor, words_counted(puz)), *definition_line(ann, inferred)]
    if ann.get("seeClueText"):
        # A bare "See N" light (tools/see_clue.py): the clue at N, which names it, is its only clue.
        bits.append(f'<p>This light prints only a pointer. The clue at '
                    f'{esc(ann["seeClue"].replace("-", " "))} names it: {cesc(ann["seeClueText"])}</p>')
    bits += indicator_lines(ann, inferred)
    if ann.get("fromBlog"):
        bits += blog_credit(inferred, blog_note)
    # The surface first, the same order and for the same reason as the app's
    # walkthrough rung: what the clue pretends to be about, then what it is doing.
    if prose.get("surface"):
        bits.append(f'<p class="s-walk"><em>What it seems to say:</em> {esc(prose["surface"])}</p>')
    if not ann:
        bits.append(no_explanation(e))

    # Everything that spells the answer goes in `spoiler`, closed inside one
    # <details> at the end of the clue: the text stays in the HTML for search
    # engines, a tap (no script) shows it, and a solver is not spoiled by
    # scrolling. tests/test_static_answers_hidden.py fails on any answer outside.
    spoiler = [f'<p><b>{esc(answer)}</b></p>'] if answer else []
    # One sentence on why the ANSWER means the DEFINITION — app.js's "Why
    # that's the answer" rung, minus the answer/definition repeated back at
    # the reader (both are already on the page a line up).
    if prose.get("definitionFit"):
        spoiler.append(f'<p><em>Why it fits:</em> {esc(prose["definitionFit"])}</p>')
    spoiler += pieces_lines(ann)
    if prose.get("walkthrough"):
        spoiler.append(f'<p><em>How it works:</em> {esc(prose["walkthrough"])}</p>')
    if spoiler:
        bits.append('<details><summary>Reveal answer</summary>' + "".join(spoiler) + "</details>")
    bits.append("</article>")
    return "".join(bits)


def app_return(pid):
    """Send a tab the app sent here, or a reload of a tab that was solving here, into the app.

    The app keeps /puzzles/<id>/ in the address bar, because that is what gets
    copied and what previews with this page's card, so a reload lands here. The
    app sets sessionStorage "ct:app:<id>" when it opens the puzzle; crawlers and
    fresh visitors carry no flag and get this page. Only a reload or back/forward
    returns: following a link (an "answers" link from a listing) is a request
    for the write-up, flag or not. `../../` is the site root from every
    /puzzles/<id>/ page, on any host.

    "ct:go:<id>" is set by the app as it navigates here from a ?p= link that
    names the puzzle by number or old id (boot.js). The browser calls that
    "navigate", like a followed link, so the flag says it, and is good for one load.
    """
    key = json.dumps(f"ct:app:{pid}")
    go = json.dumps(f"ct:go:{pid}")
    app = json.dumps(f"../../?p={pid}")
    return ("<script>try{var n=performance.getEntriesByType(\"navigation\")[0],g=sessionStorage.getItem(" + go + ");"
            "if(g)sessionStorage.removeItem(" + go + ");"
            "if(g||n&&(n.type==\"reload\"||n.type==\"back_forward\")&&sessionStorage.getItem(" + key + ")){"
            "var c=new URLSearchParams(location.search).get(\"c\");"
            "location.replace(" + app + "+(c?\"&c=\"+encodeURIComponent(c):\"\"))}"
            "}catch(e){}</script>\n")


def landing_script(pid):
    """landing.js, which marks the clue a search visitor came for and offers the
    rest of the crossword with hints under it. Most visitors from Google typed a
    single clue; this is the one place on the page that knows which."""
    return f'<script src="{asset("landing.js")}" data-p="{esc(pid)}" defer></script>\n'


def page_row(meta):
    """The part of a puzzle's index row that its page prints, or None without
    a row. puzzle_page() sees nothing else of the row, and page_key() hashes
    exactly this, so a stored page is reused until something it shows moves.
    The rest of the row (the difficulty index and basis, tags, the file stamp)
    moves as puzzles arrive without changing a byte of the page."""
    if not meta:
        return None
    diff = meta.get("difficulty") or {}
    band = diff.get("band")
    row = {"listing": listing_key(meta), "annotated": bool(meta.get("annotated")),
           "band": band, "percentile": diff.get("percentile") if band else None}
    if meta.get("unrated") and not band:
        row["unrated"] = meta["unrated"]
    if meta.get("joy"):
        row["joy"] = meta["joy"]
    if meta.get("setterFans"):
        row["setterFans"] = meta["setterFans"]
    return row


def unverified_note(paper, ours):
    """The sentence under a page whose answers a model solved (provenance.unverified):
    the prize wording only for a recent puzzle awaiting the paper's key, else that we
    have not found the printed solution, with how many of the answers the paper's own
    settle and how many a write-up gave, each counted apart."""
    p, w, k = ours["paper"], ours["writeup"], ours["ours"]
    n = p + w
    if ours["kind"] == "prize":
        return (f"This is a recent {esc(paper)} prize crossword: readers send in their solutions to win a prize, "
                "so the paper publishes the answers about a week later. Until it does, these answers are our "
                "own solve. Every one fits the letters it shares with the answers crossing it, but the paper "
                "has not confirmed them. When the official answers come out, this page switches to them.")
    if n:
        many = len(ours["blogs"]) > 1
        gave = f"{esc(' and '.join(ours['blogs']))}{' write-ups give' if many else chr(39) + 's write-up gives'}"
        if many:
            gave = f"the {gave}"
        if not w:
            who = f"The paper's own answers confirm {p} of {n + k} answers"
        elif not p:
            who = f"{gave[0].upper()}{gave[1:]} {w} of {n + k} answers"
        else:
            who = f"The paper's own answers confirm {p} of {n + k} answers and {gave} {w} more"
        return (f"{who}. The other {'one is' if k == 1 else f'{k} are'} our own solve: "
                f"{'it fits' if k == 1 else 'they fit'} the letters shared with the answers crossing "
                f"{'it' if k == 1 else 'them'}, but nothing has confirmed {'it' if k == 1 else 'them'}.")
    return (f"We haven't found the printed solution for this {esc(paper)} crossword, so these answers are our own "
            "solve. Every one fits the letters it shares with the answers crossing it, but none has been "
            "confirmed by the paper. Treat them as very likely right, not certain.")


class Names(NamedTuple):
    """What a puzzle's page calls it."""
    paper: str    # "Guardian", "Observer"
    pk: str       # the paper and its kind, "Guardian Cryptic"
    num: str      # its number as typed, "30111"
    pretty: str   # its number as read, "30,111"
    dw: str       # its day in full where the number is a date, else ""
    by: str       # " by <setter>", or ""


def page_names(puz):
    setter = puz.get("setter") or ""
    # A date-keyed number (the Canberra Times) is named by its day:
    # "No 920,106" is a date with thousands separators.
    day = number_day(puz)
    # "Everyman Crossword No 4,096 by Everyman" is the setter's pseudonym said
    # twice. Where the series name IS the byline — the Observer has kept Everyman
    # anonymous since 1945 — the attribution is already in the title, so drop it.
    # Also empty when the source shipped no byline at all — a null setter.
    by = "" if not setter or setter == kind(puz) else f" by {setter}"
    return Names(publisher(puz), series_meta.paper_kind(puz.get("series"), puz["number"]), str(position(puz)),
                 f"{position(puz):,}", f"{day:%A %-d %B %Y}" if day else "", by)


def page_title(n, annotated):
    # Paper and number first, then "answers": searches are "guardian 30111",
    # "times crossword 29653", "everyman 4170 answers", so the identifier is the
    # paper and its number as typed (no thousands comma), and the intent word
    # follows it rather than trailing behind "Crossword No". The setter stays
    # wherever there is one, because setter names get searched; that costs the
    # characters "clue by clue" spends where there is no setter.
    # "explained" is a claim about the page. An un-annotated page prints the
    # answers and no wordplay, so its title stops at "answers": a title that
    # promises a walkthrough the page has not got earns the click once and the
    # bounce every time after.
    lead = "answers explained" if annotated else "answers"
    # Most of a puzzle page's search impressions are one clue's own words, not
    # its number (Search Console, Oct 2026), and the title cannot match those;
    # "every clue" is what tells that searcher their clue is on the page.
    return (f"{n.pk}, {n.dw} – {lead}" + (f" – crossword{n.by}" if n.by else "") if n.dw
            else f"{n.pk} {n.num} {lead} – crossword{n.by}" if n.by
            else f"{n.pk} {n.num} {lead} – every clue, with hints" if annotated
            else f"{n.pk} {n.num} {lead} – full crossword solution")


def page_description(n, puz, annotated):
    # The snippet leads with the same promise for the same reason, and still says
    # which of the three pages this is: explained clue by clue, marked up from a
    # blog's write-up, or answers only.
    # The kind keeps its capitals ("Penguin Book 5 Cryptic"): it is a name.
    # The short day ("Mon 19 Oct 2026") keeps the hint sentence inside the
    # ~155 characters a result shows.
    short = datestr(puz, series_meta.ROW_DATE_FMT)
    full = (f"{n.pk}, {n.dw}{n.by}" if n.dw else
            f"{n.pk} {n.num}{n.by}" + (f" ({short})" if short else ""))
    # The hint sentence is what an answers-only site cannot offer, said to the
    # searcher who typed one clue: every clue row links to the app's ladder,
    # which stops short of the answer until asked.
    if annotated:
        return (f"Every answer to {full}, with each clue's definition and wordplay explained, "
                "or a hint that stops short of the answer.")
    blog = puz.get("blog") if has_blog_hints(puz) else None
    if blog:
        return (f"Every answer to {full}, with the definitions and wordplay marked up "
                f"from the {blog['name']} write-up.")
    return (f"Every answer to {full}. Answers only for now: the clue-by-clue "
            "explanations are not written yet.")


def page_facts(puz, row):
    """The line of facts under the heading: setter, date, ratings and grid."""
    setter, when = puz.get("setter"), datestr(puz)
    noted = f' {esc(puz["setterNote"])}' if puz.get("setterNote") else ""
    facts = [f"Set by: <strong>{setter_link(setter)}</strong>{noted}"] if setter else []
    if when:
        facts.append(f"Published: <strong>{esc(when)}</strong>")
    if row and row["band"]:
        pct = row["percentile"]
        extra = f" ({harder_than(pct)})" if pct is not None else ""
        # A band is a word this site made up the meaning of, and a puzzle page is
        # where most people meet it first — arrived at from a search, having
        # never seen the archive index that explains it. So the label is the
        # link to that explanation rather than leaving "Brutal" to read as a
        # fact about the crossword.
        facts.append(f'<a href="{BASE}/difficulty/">Difficulty</a>: '
                     f'{diff_badge(row["band"])}{esc(extra)}')
    elif row and row.get("unrated"):
        facts.append(f'<a href="{BASE}/difficulty/#unrated">Difficulty</a>: not rated. '
                     f'{esc(UNRATED[row["unrated"]][1])}')
    if row and row.get("joy"):
        facts.append(f'<a href="{BASE}/enjoyment/">Enjoyment</a>: {joy_badge(row["joy"])}')
    elif row and row.get("setterFans"):
        facts.append(f'<a href="{BASE}/enjoyment/#setter-fans">Enjoyment</a>: {setter_fans_badge(row["setterFans"])}'
                     f' {esc(setter_fans_said(row["setterFans"]))}')
    facts.append(f'Grid: <strong>{puz["dimensions"]["cols"]}&times;'
                 f'{puz["dimensions"]["rows"]}</strong> squares')
    return facts


def pager(row, prev_p, next_p):
    """The links to the puzzles either side of this one in its series, and to the series: one short line."""
    # The neighbours are this puzzle's own series (see series_neighbours).
    nav = []
    if prev_p:
        nav.append(f'<a rel="prev" href="{BASE}/puzzles/{prev_p["id"]}/">'
                   '&larr; Newer</a>')
    if next_p:
        nav.append(f'<a rel="next" href="{BASE}/puzzles/{next_p["id"]}/">'
                   'Older &rarr;</a>')
    if row and nav:
        series, _ = row["listing"]
        nav.insert(1 if prev_p else 0,
                   f'<a href="{site_url(series_path(series))}">All {esc(series_name(series))} puzzles</a>')
    return nav


def article_data(n, puz, title, canonical):
    """The page as a schema.org Article."""
    article_ld = {
        "@context": "https://schema.org", "@type": "Article",
        # No "description": it would be the meta description a second time.
        "headline": title, "url": canonical,
        "author": {"@type": "Person", "name": "Paul Tarjan", "url": "https://paultarjan.com/"},
        "isAccessibleForFree": True,
        "about": {"@type": "Game", "name": f"{n.pk} Crossword" + (f", {n.dw}" if n.dw else f" No {n.pretty}")},
    }
    if datestr(puz):
        article_ld["datePublished"] = datestr(puz, "%Y-%m-%d")
    return article_ld


def page_opening(n, puz, row, first_eid):
    """The heading, the facts, where else the puzzle was printed, and the way into the solver."""
    return [
        f"<h1>{n.pk} Crossword" + (f", {n.dw}" if n.dw else f" No {n.pretty}") + "</h1>",
        f'<p class="s-facts">{build_abbreviations.LIST_SEP.join(page_facts(puz, row))}</p>',
        *(f'<p class="s-reprint">Also printed in the{esc(series_meta.publisher(r["series"], r["number"]))}'
          f' as No {r["number"]:,}' + (f', {date.fromisoformat(r["date"]):%A %-d %B %Y}' if r.get("date") else "")
          + '.</p>' for r in puz.get("source", {}).get("reprintedIn", ())),
        # The same words as every clue row's link, so the page has one way in,
        # and like them it names a clue (the first), which is what brings the
        # app's hint panel up ready on a phone.
        f'<p class="s-cta"><a class="cta" rel="nofollow" href="{solve_url(puz["id"], first_eid)}">Try with hints '
        f'&rarr;</a> <span class="muted">a nudge at a time, the answer only if you ask</span></p>',
    ]


#: A printed table with a box ruled round each cell.
BOXED = ' class="boxed"'


def as_printed(text):
    """Words of the preamble as HTML: those in italics so, and a word the print lost named as unreadable."""
    return groups.PREAMBLE_ITALIC.sub(r"<i>\1</i>", esc(text)).replace(damaged_print.MARK, f"<em>{damaged_print.WORD_LOST}</em>")


def special_instructions(puz):
    """The preamble under the heading, chosen and worded as the solver does it (web/app/open.js drawHeading,
    text.js preambleReportHTML): a `preambleReport` is labelled as not the printed wording, and one `beside` the printed
    preamble, which tells what the setter left to be found, is not shown."""
    report = puz.get("preambleReport")
    if report and not report.get("beside"):
        by = (f'as <a href="{esc(report["url"])}" rel="nofollow">a solver\'s blog</a> describes them'
              if report["from"] == "blog" else "as we worked them out from the answers")
        return [f'<p class="s-preamble"><b>Special instructions {by}</b> (not the printed wording): '
                f'{esc(report["text"])}</p>']
    if puz.get("preamble"):
        out, left = [], puz["preamble"]
        for table in groups.preamble_tables(puz.get("preambleTable")):
            head_, after, rest = left.partition(table["after"])
            if not after:   # a second table under the same words
                head_, rest = "", left
            rows = "".join("<tr>" + "".join(f"<td>{as_printed(cell)}</td>" for cell in row) + "</tr>" for row in table["rows"])
            out += [*([f'<p class="s-preamble">{as_printed((head_ + after).strip())}</p>'] if head_ + after else []),
                    f"<table{BOXED if table.get('boxed') else ''}>{rows}</table>"]
            left = rest
        return out + ([f'<p class="s-preamble">{as_printed(left.strip())}</p>'] if left.strip() else [])
    return []


def steps_list(puz):
    """`steps`, the numbered list the clues are the steps of, as the solver shows it (web/app/text.js stepsHTML)."""
    if not (steps := puz.get("steps")):
        return []
    foot = [f"{mark} {said}" for mark, said in steps.get("marks", {}).items()] \
        + [f"{', '.join(map(str, note['steps']))}. {note['text']}" for note in steps.get("notes", ())]
    numbers = steps.get("numbers", {})
    value = [f' value="{numbers[str(n)]}"' if str(n) in numbers else f' value="{n}"' if str(n - 1) in numbers else ""
             for n in range(1, len(steps["list"]) + 1)]    # the step after an odd number goes back to its own
    return ["<ol>" + "".join(f"<li{v}>{as_printed(step)}</li>" for v, step in zip(value, steps["list"])) + "</ol>",
            *(f'<p class="s-preamble">{as_printed(line)}</p>' for line in foot)]


def passage(puz):
    """`passage`, its underlined portions marked, as the solver shows it (web/app/text.js passageHTML)."""
    if not (lines := puz.get("passage")):
        return []
    return ['<p class="s-preamble">' + "<br>".join(passage_lights.marked(line, esc) for line in lines) + "</p>"]


def paper_error_note(puz):
    """`paperErrorNote`, labelled as the solver labels it (web/app/text.js paperErrorNoteHTML)."""
    if not (note := puz.get("paperErrorNote")):
        return []
    return [f'<p class="s-preamble"><b>Our note on a mistake in the paper</b> (not the paper\'s words): {esc(note)}</p>']


def answers_note(puz, paper):
    # A page that prints answers has to say where the answers came from. For a
    # prize puzzle solved here before the paper published its key, the answers
    # below are a machine's — right or wrong, and searchable either way, so the
    # claim gets qualified in the page itself rather than only in the data.
    ours = provenance.unverified(puz)
    if ours and ours["kind"] == "never" and not ours["paper"] + ours["writeup"]:
        # A reprint no job can fetch a key for. Promising official answers "as
        # soon as those appear" would be a promise nothing keeps: the book prints
        # its solutions only as answer-grid images, and it names no puzzle
        # number or date to look a key up by. Say that instead.
        return [
            '<p class="unofficial-note">These answers are our own solve. Every one fits the '
            "letters it shares with the answers crossing it, but none has been checked against "
            f"an official list of answers. The book that reprinted this {paper} crossword prints "
            "its solutions only as pictures of filled-in grids, with no puzzle number or date to "
            "match them by. Treat these answers as very likely right, not certain.</p>"]
    if ours:
        # Worded as the app's unverifiedNote() is (badges.js).
        return [f'<p class="unofficial-note">{unverified_note(paper, ours)}</p>']
    return []


def how_to_read(puz, annotated):
    """What the page holds for each clue, and how to use it."""
    if not annotated:
        return [
            "<p>Here is the answer to every clue, each behind a <em>Reveal answer</em> tap. The explanations for this puzzle are not "
            f'written yet; we add them a few puzzles at a time. <a href="{BASE}/puzzles/">All '
            "puzzles</a> are listed by paper and year, and the ones marked <strong>full "
            "hints</strong> are explained clue by clue.</p>"]
    out = [
        "<p>Every clue is below with its answer and how it works, each behind a <em>Reveal answer</em> tap. A cryptic clue has two "
        "parts: a <strong>definition</strong>, an ordinary meaning of the answer at the "
        "start or end of the clue, and <strong>wordplay</strong>, a second route to the "
        "same letters. <em>Indicators</em> are the words that say what to do with the "
        "letters, such as rearrange them or turn them backwards. Each clue also says "
        "<em>what it seems to say</em>, the innocent sentence it pretends to be.</p>"]
    types = type_key(puz)
    if types:
        out.append("<p>The clue types in this puzzle:</p><ul class=\"s-types\">"
                   + "".join(f"<li>{esc(t)}</li>" for t in types) + "</ul>")
    out.append(
        f'<p>Want to solve it first? <a rel="nofollow" href="{solve_url(puz["id"])}">Open it in the '
        "solver</a>: it gives the same explanation one hint at a time, so you see only "
        "as much as you need.</p>")
    return out


def source_line(puz):
    """The link to the page the puzzle was fetched from."""
    source_url = provenance.source_url(puz)
    if not source_url:
        return []
    # Link text is the host we actually fetched from, not a hardcoded
    # "theguardian.com" — the Independent's puzzles come from somewhere else
    # entirely, and crediting the wrong site is worse than not crediting one.
    host = re.sub(r"^www\.", "", urlparse(source_url).netloc)
    return [f'<p class="muted small-note">Original puzzle: '
            f'<a href="{esc(source_url)}" rel="nofollow">{esc(host)}</a></p>']


def is_blog_only(entries):
    """Whether the page has none of our own explanations and some of a blog's: it then says once that what it shows
    is the blog's, rather than on each of its thirty clues."""
    return not any(e.get("annotation") for e in entries) and any(e.get("blog") for e in entries)


def blog_only_note(puz, entries):
    blog = puz.get("blog") if has_blog_hints(puz) else None
    facts = [e.get("blog") or {} for e in entries]
    read = listed([name for name, hit in (
        ("definitions", any("definitions" in f.get("inferred", ()) for f in facts)),
        ("pieces", any(b.get("inferred") for f in facts for b in f.get("blocks", ()))),
        ("indicators", any("indicators" in f.get("inferred", ()) for f in facts))) if hit])
    return ('<p class="muted small-note">The definitions, pieces and indicators '
            "below are marked up from the "
            + (f"{esc(blog['name'])} write-up" if blog and blog.get("name")
               else "blogger\'s write-up")
            + (f", but for the {read} worked out from the letters" if read else "")
            + "; our own explanations are not written yet.</p>")


def clue_list(label, entries, puz, blog_note):
    """The section of one direction's clues."""
    out = [f'<section class="s-list"><h2>{label}</h2>']
    for e in entries:
        if lettered.names(e.get("label")) and "squareLabels" in puz and "numberedParts" not in puz:  # its number is ours, printed nowhere
            e = {**e, "lineName": f"{e['label']} {e['direction']}"}
        elif e.get("unnumbered") and not e["clue"].get("text"):  # so is this one's
            e = {**e, "lineName": f"An unnumbered light {e['direction']}"}
        elif cube.THROUGH.fullmatch(e.get("label") or "") or third_way.printed_number(puz, e):
            e = {**e, "lineName": e["label"]}
        out.append(clue_html(e, blog_note=blog_note, pid=puz["id"], puz=puz))
        # a light that heads more than one printed clue lists the others straight after it
        out.extend(clue_html(groups.item_entry(e, k), blog_note=blog_note, pid=puz["id"], puz=puz,
                             anchor=f"{entry_id(e)}~{k + 2}")
                   for k in range(len(groups.further(e))))
    out.append("</section>")
    return out


def line_list(puz, blog_note):
    """The section of a `looseClues` puzzle's clue lines, tied to no light; nothing for any other puzzle."""
    if not puz.get("looseClues"):
        return []
    out = ['<section class="s-list"><h2>Clues</h2>']
    answered = dict(groups.off_grid(puz))
    for k, item in enumerate(puz["offGrid"], 1):
        if item.get("heading"):
            out.append(f"<h3>{esc(item['heading'])}</h3>")
        name = groups.line_name(puz, k)
        if (cid := f"{k}-{groups.OFF_GRID}") in answered:
            out.append(clue_html({**groups.line_entry(puz, cid), "lineName": name}, blog_note=blog_note, puz=puz))
            for n in range(2, 2 + len(item.get("alsoAnswers") or [])):    # the ids are the app's (entry.js offGridEntries)
                out.append(clue_html({**groups.line_entry(puz, f"{cid}/{n}"), "lineName": f"{name}, answer {n}"},
                                     blog_note=blog_note, puz=puz, anchor=f"{k}~{n}-{groups.OFF_GRID}"))
        else:
            out.append(f'<article id="{cid}"><h3>{clue_html_text(item["clue"])}</h3><p><span>{esc(name)}</span></p></article>')
    out.append("</section>")
    return out


def social_card(puz):
    """(the page's card, its alt text)."""
    # This puzzle's own social card, if one has been rendered. Existence on disk
    # is the condition rather than "is it annotated", because the page must not
    # advertise an image that isn't there — and asset() would fail on it anyway,
    # having nothing to hash.
    # And a card needs its alt: a PNG left on disk by an earlier build, for a
    # puzzle none of whose clues can carry a card now (card_alt is None), is
    # stale, so the page takes the site card rather than an image without alt.
    alt = card_alt(puz["id"], puz=puz) if (ROOT / f"og/{puz['id']}.png").exists() else None
    return (f"og/{puz['id']}.png", alt) if alt else ("og.png", site_card_alt())


def puzzle_page(puz, meta, prev_p, next_p):
    row = page_row(meta)
    del meta  # every read of the index row goes through page_row()
    n = page_names(puz)
    annotated = row and row["annotated"]
    # The page lives at its ID, not its number: two papers can reach the same
    # number and would then want the same directory. The bare-number URL still
    # works — legacy_redirects() keeps one at every number that was ever a page.
    canonical = f"{BASE}/puzzles/{puz['id']}/"
    title = page_title(n, annotated)

    if row:
        ls, ly = row["listing"]        # the listing page this puzzle is on
    crumbs = [("Cryptic Teacher", "/"), ("Puzzles", "/puzzles/"),
              *([(series_name(ls), series_path(ls)), (ly, listing_path(ls, ly))]
                if row else []),
              (n.dw or f"No {n.pretty}", "")]

    across, down = (sorted((e for e in puz["entries"] if e["direction"] == way), key=lettered.place)
                    for way in ("across", "down"))
    entries = across + down
    blog_only = is_blog_only(entries)
    nav = pager(row, prev_p, next_p)
    body = [
        masthead(crumbs),
        '<main class="static-main">',
        *page_opening(n, puz, row, entry_id(entries[0]) if entries else None),
        *special_instructions(puz),
        *steps_list(puz),
        *passage(puz),
        *paper_error_note(puz),
        *answers_note(puz, n.paper),
        *how_to_read(puz, annotated),
        *source_line(puz),
        *([blog_only_note(puz, entries)] if blog_only else []),
        *clue_list("Across", across, puz, not blog_only),
        *clue_list("Down", [e for e in down if cube.way_of(puz, e) == "down" and not third_way.printed_number(puz, e)], puz, not blog_only),
        *(clue_list("Through", through, puz, not blog_only) if (through := [e for e in down if cube.way_of(puz, e) == "through"]) else []),
        *(clue_list(third_way.called(puz), third, puz, not blog_only) if (third := [e for e in down if third_way.printed_number(puz, e)]) else []),
        *line_list(puz, not blog_only),
        *([f'<nav class="s-pager">{" ".join(nav)}</nav>'] if nav else []),
        "</main>",
    ]
    scripts = app_return(puz["id"]) + landing_script(puz["id"])
    data = ld(article_data(n, puz, title, canonical)) + ld(breadcrumb_ld(crumbs))
    return (head(title, page_description(n, puz, annotated), canonical, scripts + data, *social_card(puz))
            + "\n".join(body) + "\n" + PUZZLE_FOOTER)
