#!/usr/bin/env python3
"""Turn cached timesforthetimes.co.uk posts into clue and answer records.

The Times withholds its grids, but this blog prints, for every puzzle, the
clue NUMBER under an Across or Down heading and the ANSWER. Number, direction
and answer length are the whole input to tools/reconstruct_grid.py, so these
records are what a Times grid gets rebuilt from. From about 2017 the posts
carry the clue TEXT and its enumeration too, which is what makes the puzzle
teachable rather than merely drawable.

Three eras of markup, one parser: the posts are flattened to lines and read as
a stream, because every era puts the number, the clue and the answer on lines
of their own once the tags are gone — a 2025 table cell, a 2020 <br>-separated
paragraph and a 2010 table row differ in tags and not in shape.

Reads the cache `tools/fetch_wp_blog.py timesforthetimes` writes; never the network.
"""
import argparse
import html
import itertools
import json
import re
import sys
import unicodedata
from pathlib import Path
import clue_text
import downloads
import media_manifest
from groups import pointer_target

#: The lights this parser cannot read, transcribed from their posts.
BY_EYE = Path(__file__).resolve().parent / "data" / "timesforthetimes_lights.json"

CACHE = downloads.TIMESFORTHETIMES
POSTS = CACHE / "posts"
OUT = CACHE / "parsed.jsonl"

SERIES = {
    11: "Daily Cryptic",
    12: "Quick Cryptic",
    21: "Weekend Cryptic",
    14: "Jumbo Cryptic",
    13: "Mephisto",
    24: "Monthly Club Special",
    26: "Other Crosswords",
}

#: How many entries each series really has, give or take a blogger who skipped
#: one. Outside this range the post is reported, never emitted: a parser that
#: quietly under-extracts is indistinguishable from a blogger who wrote less.
PLAUSIBLE = {
    "Daily Cryptic": (24, 34),
    "Quick Cryptic": (20, 30),
    "Weekend Cryptic": (24, 34),
    # No ceiling: a Jumbo's grid is sized from its count (times_grids.size),
    # and an anniversary Superjumbo (1423) prints 90 lights on 27x27.
    "Jumbo Cryptic": (40, None),
    "Mephisto": (24, 42),
    "Monthly Club Special": (24, 42),
    "TLS Crossword": (24, 36),
}

#: Tags that end a line of reading, whatever era drew them.
BREAKS = re.compile(r"</?(?:br|p|div|tr|td|th|li|h[1-6]|table|tbody)\b[^>]*>",
                    re.I)
TAG = re.compile(r"<[^>]+>")
#: A clue can open with a time or a decimal -- "5:37, perhaps, is when most
#: are watching?" -- and that is clue text, not clue number 5. Nor is a longer
#: number a clue number: "1066 Pevensey event" is not clue 10.
NUMBERED = re.compile(r"^(\d{1,2})(?!\d|[.:]\d)\s*[.):]?\s*(.*)$")
#: An answer is the line's leading run of capitals, ended by whichever mark
#: the wordplay hangs off — a dash, an equals sign, a colon or a semicolon. A
#: plain hyphen ends it only when a space is on either side of it, or
#: WELL-KNOWN truncates to WELL: "NISAN -Granny NAN" is a dash typed short. A
#: full stop ends it when a sentence follows, "IDEA. Less than perfect
#: (IDEA)l", or wordplay in capitals does: "ADOPT. AD=notice", "ACT UP. A – CT
#: – UP" -- but not after an initial, "T + R. ELLIS", "A N.Y. WAY =", nor after
#: an abbreviation the answer goes on past, "ST. HELENA – S for Society".
ANSWER = re.compile(
    r"^([A-Z][A-Z0-9'\u2019()\[\]+,. \-]{1,70}?)"
    r"(?:\s*(?:[\u2013\u2014=;:]|-\s|-\s*$|$)|\s+-|\s*[?!]\s*[\u2013\u2014]"
    r"|\.\s+(?=[A-Z][a-z])|(?<=[A-Z]{2})\.\s+(?=[A-Z']+\s*=|[A-Z]\s*[\u2013\u2014-]))")
#: Wordplay written into the answer itself: S(L)OUGH, YOR[I+C]K, RICE,PAPER.
#: The letters in order are the answer — the brackets are the blogger showing
#: their working, and the comma is the space between two words.
ANSWER_MARKUP = re.compile(r"[()\[\]+.]")
#: …except when the comma is what ends the answer, as in "NARCOSIS, anagram of
#: CAR". A word of the answer is printed in capitals; the wordplay that follows
#: a comma is prose, so the case of the next word settles which one it is.
WORDPLAY_COMMA = re.compile(r",\s+(?=[a-z])")
#: A deleted letter written in lower case inside the answer: SWANSON[g], IN(v).
DROPPED_LETTERS = re.compile(r"[\[(][a-z]+[\])]")
#: A mark that already ends a printed answer outside of any aside -- see
#: ANSWER above. Found ahead of an aside, it means the printed answer ended
#: before the aside was ever reached: "RED,LEICESTER -- (I ELDER
#: reversed)-CE-STER(n)" stops at the dash with the comma still part of the
#: answer, so nothing about the aside that follows is this module's to read.
HARD_TERMINATOR = re.compile(r"[–—;]")
#: A parenthetical the blogger wrote as commentary on a fragment, not as part
#: of the answer: "(= 'amount of business')" glosses what a charade piece
#: means, "(canvasser, i.e. painter)" is an aside. Wordplay written INTO the
#: answer -- S(L)OUGH, (GIN)* -- is always upper case inside the parens; a
#: lower case letter anywhere inside is what marks this one as prose instead.
#: This also matches DROPPED_LETTERS' short pure-letter markers -- (v), (w)
#: -- but _aside_cut below leaves anything it cannot place safely untouched,
#: so DROPPED_LETTERS, run after, still takes them.
ASIDE = re.compile(r"\([^()]*[a-z][^()]*\)")
#: An aside that names the clue's type -- "AIRMAIL (cryptic definition)",
#: "TOSH (2 defs)", "SHOW-JUMPERS (1 def, 1 literal interpretation)" -- says
#: nothing about the letters, so a printed answer standing alone before it
#: ends there.
CLUE_TYPE = re.compile(
    r"^\((?:\d|one|two|three|double|triple|cryptic|straight|&\s*lit)"
    r"[^()]*\bdef", re.I)
#: Deleted letters, marked two ways across the eras, are not in the answer.
#: A deletion never crosses a cell, paragraph or line break: "</s>e<s>" types
#: its strike tags backwards, and a strike that runs on to the next "</s>"
#: deletes every clue between.
DELETED = re.compile(
    r"<(s|strike|del)\b[^>]*>(?:(?!</?(?:td|tr|p|li|br|div)\b).)*?</\1>",
    re.I | re.S)
#: A braced deletion never crosses a line: "{bu}RI{ed{" mistypes its closing
#: brace, and a brace that may run on to the next "}" deletes every clue between.
#: In a clue line -- one ending in its enumeration -- braces mark the hidden
#: word instead, "dishe{s a la Mi}lanese (6)", and only the braces go.
BRACED = re.compile(r"\{[^{}\n]*\}")
#: A struck clue's correction: "<del>old clue</del>. Clue was later amended to
#: read: new clue". The strike is gone by now; this lead-in goes with it.
AMENDED = re.compile(r"^[.\s]*(?:(?:this|the clue|clue)\s+(?:was\s+)?(?:later\s+)?"
                     r"amended\b[^:]{0,40}?\bto(?:\s+read)?:?\s*)", re.IGNORECASE)
#: An enumeration still open at the end of a line: "(7-", "(4,".
OPEN_ENUM = re.compile(r"\(\d{1,2}(?:[,\-\u2013\s]+\d{1,2})*[,\-\u2013]$")
#: A clue's enumeration: word lengths, none of them longer than a grid is
#: wide. "Special Providence (1930)" ends in a year, not in a count; "( 3,4)"
#: is a space typed inside the bracket; "(5,1’4)" breaks a word at its apostrophe
#: (left unread, the count the answer gives was appended after it).
ENUM = re.compile(r"\(\s*(\d{1,2}(?:[,\-–\u2011'’′\s]+\d{1,2})*)[,\-–\s]*\)\s*$")
#: An enumeration typed at a clue's end but not in ENUM's shape: unclosed,
#: closed by a brace ("(3,5}", "(6)}"), dotted, or followed by punctuation.
LOOSE_ENUM = re.compile(r"\s*[({]\s*(\d{1,2}(?:[,\-\u2013.\s]+\d{1,2})*)\s*\)?\}?[\s.,;:]*$")
#: A count in words, Mephisto's "(9, three words)": the clue already has one.
WORDED_ENUM = re.compile(r"\(\s*\d{1,2}\b[^()]*\bwords?\b[^()]*\)[\s.,;:]*$")
#: A clue that covers two or more lights heads its list of them: "10/11",
#: "1,5", "4, 9", "9 & 27", "16 and 8", "20/17a", "59/53ac", "1/29/19dn",
#: "6/6dn", "3 & 18A.". A suffix names the light's direction; without one the
#: light runs in the direction of the heading it was printed under, which is
#: why 6/6dn is two different lights and 10/10 is not a linked clue at all.
LINK_HEAD = re.compile(
    r"^(\d{1,2})\s*(across|ac|a|down|dn|d)?"
    r"((?:\s*(?:,|/|&|and)\s*\d{1,2}\s*(?:across|ac|a|down|dn|d)?\b){1,3})",
    re.I)
LINK_PART = re.compile(r"(\d{1,2})\s*(across|ac|a|down|dn|d)?\b", re.I)
DIRECTION_OF = {"a": "across", "ac": "across", "across": "across",
                "d": "down", "dn": "down", "down": "down"}
#: What a linked head leaves before the clue starts: "4 & 29: A notable…".
LINK_TAIL = re.compile(r"^[\s.:;)\-–—]+")
#: A number cell with a stray mark typed into it -- "(10", ".7" -- is still
#: that number's cell. Never a closed pair: "(4)" alone is an enumeration.
STRAY_NUMBER = re.compile(r"^(?:\(\s*(\d{1,2})|\.\s*(\d{1,2})\.?)$")
#: A number cell can name its direction too -- "12d", "20a", "5ac" -- and is
#: still a bare number cell, not clue number 12 with clue text "d".
BARE_SUFFIX = re.compile(r"^(across|ac|a|down|dn|d)\.?$", re.I)
#: "1a Maybe saw stolen goods being returned (4)": the suffix glued to the
#: number with the clue after it on the same line. Glued only, because "1 A
#: moral purge ..." is clue 1 opening with the word "A".
#: "3 Across – Grumble about old male (8)": the direction spelt out, then a
#: spaced dash, is the same suffix. Not "24 Down: source of the unexpected?
#: (4)", whose clue opens "Down:", nor "34 DOWN-HEARTED", an answer.
GLUED_SUFFIX = re.compile(
    r"^\d{1,2}(?:(ac|dn|a|d)\b\.?\s+|\s+(across|down)\s+[–—-]\s+)(?=\S)", re.I)


def glued_suffix(ln):
    """(the clue after a suffix glued to its number, the suffix's direction),
    or None for a line without one."""
    m = GLUED_SUFFIX.match(ln)
    return m and (ln[m.end():].strip(), DIRECTION_OF[(m.group(1) or m.group(2)).lower()])
#: "See 15", "See 3 (9)", "See 12 across", "See 12a", "(See 16 Across) (3)" — a
#: light whose clue lives on another light. tools/normalise_linked_enumerations.py
#: reads the same shape; this is how the whole corpus spells a continuation.
#: Nothing but the pointer (groups.POINTER): "See 2 if confused ... (7)" opens
#: the same way and is a clue of its own.
def is_continuation_line(text):
    return pointer_target(text, counted=True) is not None
#: "See 12a": a pointer with its direction glued on. "See 12 Down": one named.
GLUED_POINTER = re.compile(r"^\s*See\s+(\d+)([ad])\s*$", re.IGNORECASE)
NAMED_WAY = re.compile(r"^\s*See\s+\d+\s*(?:across|down|ac|dn|a|d)\b", re.IGNORECASE)
#: Where one word of an answer ends and the next begins, as printed. An
#: apostrophe is inside a word (CAT O' NINE TAILS is four words); a comma is a
#: word break in the eras that print RICE,PAPER.
WORD_BREAK = re.compile(r"[ ,\-–—]+")
#: No light in any of these puzzles, blocked or barred, is shorter than this.
#: A "split" that hands a light one or two letters has found a word break that
#: is not a light break — A,TSIXES,AND,SEVENS is one light and four words.
MIN_LIGHT = 3
#: Blog slugs put the puzzle number first: times-29572-…, qc-1255-by-hurley,
#: monthly-club-special-20231-…. The title is the fallback when it does not.
NUMBER_IN = re.compile(r"(\d{3,5})")
#: A month and its year, which a slug or title may print before the number:
#: april-2015-club-monthly-20175. The year is not the puzzle's number.
MONTH_YEAR = re.compile(r"(?i)\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[\W_]+(?:19|20)\d\d\b")
#: The Quick Cryptic's first 99 have one or two digits, too short for
#: NUMBER_IN, so a slug or title with no longer number reads the one that
#: follows "Quick Cryptic" or "QC": "quick-cryptic-number-3-…",
#: "Times Quick Cryptic – 91 by Teazel".
QUICK_NUMBER = re.compile(
    r"\b(?:quick[\s-]*cryptic|qc)\b[\W_]*(?:(?:no|number)\b[\W_]*)?(\d{1,4})\b", re.I)


def unbrace(ln):
    """A clue line keeps its braced letters; any other line loses them."""
    kept = BRACED.sub(lambda m: m.group(0)[1:-1], ln)
    return kept if ENUM.search(kept) else BRACED.sub("", ln)


#: A blogger's note after a clue's count: "Mean to be camping? (6) / Edit:
#: post-publication the clue was changed to: Meaning of "camping"? (6)".
EDITED = re.compile(r"^(.*?\(\s*\d[\d,\-\u2013\s]*\))\s*/?\s*\b(?:edit|update)\b\s*:?\s*(.*)$",
                    re.IGNORECASE)
CHANGED_TO = re.compile(r"\b(?:changed|amended)\b[^:]{0,40}?\bto(?:\s+read)?\s*:\s*(.+)$",
                        re.IGNORECASE)
#: The blogger's mark between definition and wordplay, "Better / lake in North
#: America": a slash with a space beside it. A slash between two words,
#: "AC/DC", "and/or", is the setter's and stays.
#: The whole run goes at once, "Dance/ /attire" too, so tidying is idempotent.
DEF_SLASH = re.compile(r"\s*(?:\s/+|/+\s)[\s/]*")
#: A space the markup left before punctuation: "<strong>Unhappy</strong> </em>,"
#: reads "Unhappy , sulky"; "<strong>bishop</strong> </em>?" reads "bishop ?".
#: An ellipsis is left alone: ". . ." is how some clues print it; so is a
#: quoted letter, "drop 's' from".
SPACED_MARK = re.compile(r"(?<=[^\s.])\s+(?=[,?!;:](?:\s|$)|[\u2019']s\b(?![\u2019']))")

#: The blogger's brackets: link words the clue prints, "Opera[’s] curious
#: piano", "Has a job [in] factory", lose the brackets; an aside, "[sic]",
#: "[two-word answer]", or a count retyped in them, goes whole.
BRACKETED_ASIDE = re.compile(r"\s*\[(?:sic|[^\[\]]*\bwords?\b[^\[\]]*|\d[\d,\-\s]*)\]", re.IGNORECASE)
LINK_WORDS = re.compile(r"\[([^\[\]]*)\]")
#: A count the blog typed broken just before the clue's count: "(4,4)/i>",
#: "(6>", "6,3)", "(9", "(11j". It goes when its numbers are the count's and a
#: bracket shows it a count: "Channel 5 (5)" ends in the channel.
STUCK_COUNT = re.compile(r"\s+[({\[]?\s*(\d{1,2}(?:\s*[,\-\u2013.]\s*\d{1,2})*)\s*[)}\]>]?[^\s()'\"‘’“”]{0,3}"
                         r"(?=\s*\(\s*\d[^()]*\)\s*$)")


def unstuck(ln):
    """`ln` without a broken copy of its count before the count (STUCK_COUNT)."""
    m, count = STUCK_COUNT.search(ln), ENUM.search(ln)
    if not (m and count and re.search(r"[(){}\[\]>]", m.group())
            and re.findall(r"\d+", m.group(1)) == re.findall(r"\d+", count.group(1))):
        return ln
    return f"{ln[:m.start()]} {ln[m.end():].lstrip()}"


def tidy(ln, link_words=True):
    """A clue line as the paper printed it: a post-publication correction
    the blogger appended replaces the clue it corrects, and the blogger's
    definition slashes, brackets and the markup's stray spaces go.
    `link_words=False` leaves words in brackets as they are, for a blog whose
    brackets add the blogger's own words ("and [where] pilots still do
    [fly]"), not the clue's."""
    m = EDITED.match(ln)
    if m:
        changed = CHANGED_TO.search(m.group(2))
        ln = changed.group(1) if changed and ENUM.search(changed.group(1)) else m.group(1)
    ln = BRACKETED_ASIDE.sub("", ln)
    if link_words:
        ln = LINK_WORDS.sub(r"\1", ln)
    ln = DEF_SLASH.sub(" ", ln).strip()
    return unstuck(SPACED_MARK.sub("", ln))


# A paragraph between two cells of a row is invalid HTML, which a browser
# hoists out of the table, so the reader never sees it in the row. Read in
# place it is a line between a clue number and its clue: Sunday Times 5236's
# `<td>24</td> <p>IECE</p> <td>Acknowledge trouble…` filed IECE as 24 down's
# answer, the grid refused it, and no Sunday Times after 5235 arrived.
STRAY_CELL_P = re.compile(r"(</td>)\s*<p\b[^>]*>[^<]*</p>\s*(?=<td\b)", re.I)


def lines(rendered):
    """Flatten post HTML to the lines the era-independent reader walks."""
    text = DELETED.sub("", rendered)
    text = STRAY_CELL_P.sub(r"\1", text)
    text = BREAKS.sub("\n", text)
    text = TAG.sub("", text)
    text = html.unescape(text)
    # Some 2014 posts are double-encoded: "&amp;nbsp" survives one unescape as
    # "&nbsp", glued to the answer it indents.
    text = re.sub(r"&nbsp;?", " ", text)
    text = text.replace("\t", "\n").replace("\xa0", " ")
    # An enumeration broken over a tag, "(7-" then "2)", is one line: its tail
    # read alone is a bare clue number 2.
    out, open_at = [], None
    for ln in (re.sub(r"\s+", " ", ln).strip() for ln in text.split("\n")):
        ln = AMENDED.sub("", unbrace(ln))
        if open_at is not None and re.match(r"\d", ln):
            out[open_at] += ln
            open_at = None
            continue
        out.append(ln)
        if ln:
            open_at = len(out) - 1 if OPEN_ENUM.search(ln) else None
    return out


def puzzle_number(post):
    """The puzzle's number, off the slug or else the title.

    A slug WordPress made up itself is the post id -- "50707-2" -- and says
    nothing about the puzzle, so the title answers instead, where a number may
    be printed with its thousands comma: "Times 27,365". WordPress fixes the
    slug from the first title typed, so a title that differs from it for a
    reason we know (corrects_slug) is the one the blogger corrected. With no
    number of three digits or more in either, a Quick Cryptic's short number
    (QUICK_NUMBER).
    """
    m = NUMBER_IN.search(MONTH_YEAR.sub("", post.get("slug", "")))
    title = html.unescape(post.get("title", {}).get("rendered", ""))
    t = NUMBER_IN.search(MONTH_YEAR.sub("", re.sub(r"(?<=\d),\s?(?=\d{3}\b)", "", title)))
    if (not m or int(m.group(1)) == post.get("id")
            or (t and corrects_slug(m.group(1), t.group(1)))):
        m = t
    if not m:
        m = QUICK_NUMBER.search(title) or QUICK_NUMBER.search(post.get("slug", ""))
    return int(m.group(1)) if m else None


#: A week of daily numbers: how far a post begun as a copy of last week's is from its slug.
WEEK_OF_NUMBERS = 6


def corrects_slug(slug, title):
    """Is the digit string `title` the blogger's correction of `slug`? It is
    where it is longer ("Times 28,373" under times-28-373-..., "Times 29536"
    under times-1038-...), at most a week of numbers off ("Times 29412" under
    last Saturday's times-cryptic-29406-...), or one typing slip off: a digit
    changed, or two adjacent digits swapped. Any other number is not the
    puzzle's: a shorter one is mistyped ("Times 26;971"), and one further off
    is something the title mentions."""
    if len(title) != len(slug):
        return len(title) > len(slug)
    if abs(int(title) - int(slug)) <= WEEK_OF_NUMBERS:
        return True
    diff = [i for i in range(len(slug)) if slug[i] != title[i]]
    return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1
                              and slug[diff[0]] == title[diff[1]] and slug[diff[1]] == title[diff[0]])


WEEKDAY = r"(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b"
NAME = rf"(?!{WEEKDAY})[A-Z][\w'’]*"
#: The byline sits between the title's first number and the title's own dash or
#: colon: "QC 2426 from Hurley: Make your peace", "Times Quick Cryptic No
#: 919 – by Teazel", "1348by Tracy". A struck-out name or an aside right after
#: "by" is skipped for the one after it. The name is up to three capitalised
#: words ("Robert Price", "Bob and Margaret"), ending before a weekday.
BYLINE = re.compile(
    r"\D*\d[\d,]*\s*(?:[–—-]\s*(?=by\b))?(?:[^–—:]*?\b)?(?:by|By|from)\s+"
    r"(?:<del>.*?</del>\s*|\([^)]*\)\s*)?"
    rf"({NAME}(?: (?:and )?{NAME}){{0,2}})")
#: Or the title opens with the setter's full name, then the number: "Dean Mayer
#: 4910 – déjà vu all over again". Two words, neither one the paper's own
#: ("Sunday Times 4940", "Times Cryptic 29301").
PAPER_WORD = (r"(?i:Times|Sunday|Saturday|Cryptic|Quick|QC|ST|TLS|Daily|Weekend|Jumbo"
              r"|Club|Monthly|Crossword|No|Number)\b")
NAME_FIRST_BYLINE = re.compile(
    rf"\s*((?!{PAPER_WORD}){NAME} (?!{PAPER_WORD}){NAME})\s+\d")
#: Titles that spell a setter two ways.
SETTER_ALIAS = {"Tracey": "Tracy", "Margaret and Bob": "Bob and Margaret"}


def setter_from_title(title):
    """The setter the post's title names, or None: the blog is the only
    source of a Times Quick or Sunday Times byline."""
    title = html.unescape(title or "")
    m = BYLINE.match(title) or NAME_FIRST_BYLINE.match(title)
    return m and SETTER_ALIAS.get(m.group(1), m.group(1))


#: The Times Cryptic passed 20000 decades before the blog began, and the Quick
#: Cryptic has yet to reach 4000, so a puzzle number says which of the two a
#: post is when its category disagrees.
TIMES_CRYPTIC_FROM = 20000
QUICK_BELOW = 4000
QUICK_TITLE = re.compile(r"\bquick\s+cryptic\b", re.I)
#: The Times Literary Supplement's weekly crossword, ~1,100 in 2016, blogged
#: under "Other Crosswords" and sometimes under Daily. The title leads with it;
#: a daily's title that only mentions the TLS ("Times 28107 - it's not the
#: TLS") does not.
TLS_TITLE = re.compile(r"^\s*TLS\b")
#: The Sunday Times passed 4,000 before the blog began and the Times Jumbo has
#: yet to reach it, so a Weekend post under 4,000 titled Jumbo is the Jumbo.
SUNDAY_TIMES_FROM = 4000
JUMBO_TITLE = re.compile(r"\bjumbo\b", re.IGNORECASE)


def filed_series(post, series, number):
    """The series a post's category files it under, corrected by its number.

    The category is set by hand and is sometimes wrong: a Times Cryptic filed
    as a Quick Cryptic gets rebuilt on a 13x13 grid it cannot fit. A number
    only a Times Cryptic reaches moves it back; a Quick Cryptic filed as a
    daily moves only when its title says Quick Cryptic as well, because a
    daily's number read off a title can come out short. A TLS post files as
    the TLS wherever it sits, and a Times Jumbo filed as a Weekend post moves
    back by its title and number.
    """
    if series == "Quick Cryptic" and number and number >= TIMES_CRYPTIC_FROM:
        return "Daily Cryptic"
    title = html.unescape(post.get("title", {}).get("rendered", ""))
    if (series in ("Other Crosswords", "Daily Cryptic") and TLS_TITLE.match(title)
            and not (number and number >= TIMES_CRYPTIC_FROM)):
        return "TLS Crossword"
    if (series == "Weekend Cryptic" and number and number < SUNDAY_TIMES_FROM
            and JUMBO_TITLE.search(title)):
        return "Jumbo Cryptic"
    if (series == "Daily Cryptic" and number and number < QUICK_BELOW
            and QUICK_TITLE.search(title)):
        return "Quick Cryptic"
    return series


def _aside_cut(rest, kept_so_far, prefix, m):
    """Where to cut for one aside, or None to leave it untouched.

    A real terminator (a dash, a semicolon) ahead of the aside already ended
    the printed answer earlier in the line -- "RED,LEICESTER -- (I ELDER
    reversed)-CE-STER(n)" stops at the dash, comma and all, so the aside is
    commentary on the CLUE and is not ours to read.

    A comma ahead of it, short of that, already opened a wordplay clause --
    "SPOON-FEED, SPOON (the golf club) + FEED" restates the answer's own
    fragments in upper case once the derivation starts, so the whole clause
    from the comma on is cut. This is WORDPLAY_COMMA's own rule (a comma
    opens the derivation), applied also to a derivation that capitalises
    its restated fragments -- UNLESS an earlier, untouched aside
    already sits in the kept text, because then the comma is not the first
    sign of trouble and cutting back to it would still keep that aside's own
    unresolved parenthesis.

    A gloss written "(= ...)" is definitional -- "TURN OVER (= 'amount of
    business')" -- and the answer can run on past it when a '+' follows,
    because that is how this corpus writes a second charade fragment on:
    "... + A NEW LEAF". Anything else after a '=' gloss is where the printed
    answer stops (a bare '=' is already one of the marks that ends one); the
    gloss becomes a semicolon rather than nothing, so the regex has a
    terminator to find there instead of running on or hunting for one that
    was never there.

    Any OTHER aside -- "(canvasser, i.e. painter)" -- is commentary on a
    fragment already written in upper case, never a gloss of its own, so it
    never grants a continuation either; it only ends the answer, and only
    when the text since the last cut is a single '+'-joined run with no
    earlier untouched aside. That combination is what tells a charade still
    being built ("N + A + GOYA (canvasser, i.e. painter)") apart from an
    answer some bloggers restate right after stating it in full ("AWARD A +
    WARD (rev of DRAW...)", "MANNISH M (married) ANN (name of woman)..."),
    where nothing marks where the restatement should stop and the whole
    line is refused rather than guessed at.

    None of the above ever applies to an aside fused straight onto a letter
    with no space, on either side. Before it: "M(otor) S(hip) = MODEMS" is a
    charade of abbreviations, each gloss naming what the ONE letter in front
    of it stands for, not a definition to read past or stop at -- the answer
    is already complete in the fragments themselves, same as DROPPED_LETTERS'
    own short markers. After it: "ST + A + (i)MPEDE" drops the 'i' and runs
    straight into "MPEDE", not into more of this module's answer, and
    touching it here would cut the answer off before the letters the
    deletion glues onto. Nor does any of this apply inside a still-open
    square bracket: "BRI[O + CH(eck)]E" nests a gloss INSIDE an insertion,
    and the insertion, not the gloss, is what decides where this stretch of
    the answer ends.
    """
    combined = kept_so_far + prefix
    if (rest[m.end():m.end() + 1].isalnum()
            or (prefix and prefix[-1].isalnum())
            or (not prefix and kept_so_far and kept_so_far[-1].isalnum())
            or combined.count("[") > combined.count("]")):
        return None
    if HARD_TERMINATOR.search(prefix):
        return None
    if (not kept_so_far and CLUE_TYPE.match(m.group(0))
            and re.fullmatch(r"[A-Z][A-Z'\u2019 \-]*[A-Z]\s*", prefix)):
        return prefix, ";"
    comma = prefix.find(",")
    if comma != -1:
        kept = kept_so_far + prefix[:comma]
        # A period ahead of the comma is itself already a break between the
        # answer and its derivation -- "CUTLASS. CUTL,A,S,S (a couple of
        # Seconds)" -- so the comma is inside the derivation's own listing,
        # not the boundary that starts it, and cutting back to it would
        # still keep part of that listing.
        if "(" in kept or "." in kept:
            return None
        # The word right after the comma has to be a REPEAT of something
        # already in the kept answer for the comma to be where a derivation
        # starts. "BEST,RADDLES(hurdles)" is a genuine two-word answer --
        # RADDLES is not anywhere in BEST -- so the comma stays exactly the
        # kind of word break RICE,PAPER already relies on, and cutting there
        # would throw away the second word instead of an aside. A fragment
        # under MIN_LIGHT letters is too short to trust either way --
        # "GAL,A,GE=(earth) goddess" would misread its own single "A" as a
        # repeat of the "A" already sitting inside "GAL" -- so it is treated
        # as not a repeat, same as a longer one that plainly is not. And it
        # has to repeat a WHOLE earlier word, not just share letters with
        # one -- "AWAY -A, WAY (path)" builds AWAY out of A and WAY, and WAY
        # is plain substring of AWAY without restating anything.
        word = re.match(r"[A-Z]+", prefix[comma + 1:].lstrip())
        if (not word or len(word.group()) < MIN_LIGHT
                or word.group() not in WORD_BREAK.split(kept)):
            return None
        return prefix[:comma], ";"
    if rest[m.start() + 1] == "=":
        after = rest[m.end():].lstrip()
        return prefix, (" " if after.startswith("+") else ";")
    if "+" in prefix and "(" not in kept_so_far:
        # Every '+'-joined fragment before the aside has to be a single
        # token, not just the first: "C + ASUS BE (anag) + ILL (rev)" would
        # otherwise pass on "C" alone and still cut ASUS BE off, the same
        # restatement risk AWARD's "AWARD A + WARD (rev...)" already guards
        # against, just one fragment further in.
        parts = [seg.strip() for seg in prefix.split("+")]
        if all(parts) and all(" " not in seg for seg in parts):
            # "TRIP + O (round) + LI" is already, visibly, a charade in
            # progress -- a '+' both sides of the aside -- so a '+' after it
            # is one more fragment of the SAME charade, not a new one, and
            # the answer reads on past it exactly as a '(= ...)' gloss does.
            after = rest[m.end():].lstrip()
            return prefix, (" " if after.startswith("+") else ";")
    return None


def _drop_asides(rest):
    """Cut every aside the printed answer can be read past, per _aside_cut."""
    out, pos = [], 0
    for m in ASIDE.finditer(rest):
        prefix = rest[pos:m.start()]
        cut = _aside_cut(rest, "".join(out), prefix, m)
        if cut is None:
            out.append(prefix)
            out.append(m.group(0))            # not ours to touch: put it back
        else:
            kept, filler = cut
            out.append(kept)
            out.append(filler)
        pos = m.end()
    out.append(rest[pos:])
    return "".join(out)


def printed_answer(rest):
    """This line's answer as the blogger printed it, or None if it is a clue.

    The word breaks are kept: a linked clue is split between its lights AT a
    word break, and the printing is where those breaks are.
    """
    # A grid square holds a bare letter: ETAGERE is what ÉTAGÈRE writes in.
    rest = "".join(c for c in unicodedata.normalize("NFKD", rest)
                   if not unicodedata.combining(c))
    rest = DROPPED_LETTERS.sub("", WORDPLAY_COMMA.split(_drop_asides(rest), 1)[0])
    m = ANSWER.match(rest)
    if not m:
        return None
    word = ANSWER_MARKUP.sub("", m.group(1))
    letters = re.sub(r"[^A-Z]", "", word)
    if len(letters) < 3 or len(word) > 60:
        return None
    return word


#: One word of a printed answer as answer_by_enum reads it: capitals, with an
#: apostrophe inside (O'ER), ended by anything that is not a lower-case letter.
CAPS_WORD = re.compile(r"[\s,\-\u2013\u2014]*([A-Z][A-Z'\u2019]*)(?![a-z])")
#: One word of answer_by_enum's fallback: capitals, not glossed by a bracket.
GLOSSLESS_WORD = re.compile(r"[ \-]*([A-Z][A-Z'\u2019]+)(?![a-z(\[])")
#: The clue words a piece of a charade stands for, quoted in brackets after it:
#: "MARY ('Contrary gardener') LAND ('to come down')" spells MARYLAND.
QUOTED_GLOSS = re.compile(r"\s*\(\s*[\u2018\u201c'\"][^()]*[\u2019\u201d'\"]\s*\)")
#: An answer typed in ordinary case -- "Champion - double definition",
#: "Estonia - E and STONIA" -- counts only with the dash after it, because a
#: line of wordplay opens with an ordinary word too: "Anagram of..." is (7).
TITLE_WORD = re.compile(r"[\s\-]*([A-Za-z][A-Za-z'\u2019]*)")
TITLE_END = re.compile(r"\s*[\u2013\u2014-]\s")


#: A first name, bracketed or not, typed ahead of an answer in capitals.
NAME_FIRST = re.compile(r"\(?[A-Z][a-z]+\)?\s+(?=[A-Z]{2})")


def answer_by_enum(line, enum):
    """The answer on the line after a clue, read off its enumeration.

    Some answers are printed with nothing after them to end on -- "AGENCIES GEN
    (information) inside...", "BOND, James Bond", "CHOP CHOP! - CHOP * 2",
    "\u2018TIS -many...", "Range - fury" -- so printed_answer, which needs
    capitals and a mark to stop at, finds no answer at all. The clue's
    enumeration is a second source for where it stops: the leading words ARE
    the answer when their letter counts are, word for word, the counts the
    enumeration gives. Anything short of an exact match is not an answer.

    It also overrules a printed answer of the wrong length: "ESSAY  ESSAY(ed)",
    "HOCKEY. C=caught", "ALIBI  CD" run the wordplay on with no dash between,
    and the answer is the part the enumeration counts.
    """
    counts = [int(n) for n in re.findall(r"\d+", enum or "")]
    if not counts:
        return None
    line = "".join(c for c in unicodedata.normalize("NFKD", line)
                   if not unicodedata.combining(c))
    line = line.lstrip("\u2018\u201c'\"")
    # A name can stand in front of the answer, "Jean COCTEAU – CO + ..." or
    # "(Desmond) TUTU – TU", and then the dash after the answer is required.
    named = NAME_FIRST.match(line)
    tries = [(CAPS_WORD, None, 0), (TITLE_WORD, TITLE_END, 0)]
    if named:
        tries.append((CAPS_WORD, TITLE_END, named.end()))
    for word_re, ender, start in tries:
        words, pos = [], start
        for n in counts:
            m = word_re.match(line, pos)
            if not m or len(re.sub(r"[^A-Za-z]", "", m.group(1))) != n:
                break
            words.append(m.group(1).upper())
            pos = m.end()
        else:
            if ender is None or ender.match(line, pos):
                return " ".join(words)
    # The blog's enumeration can be the one mistyped -- "POM POM" under (6),
    # "GRACENOTE" under (5,4) -- so leading capitals that count the
    # enumeration's total are the answer too. A word the blogger glosses,
    # "U(niversity)", is wordplay, and ends the search; so does a dash or a
    # one-letter word, which is where the prose starts: "TEA ROSE A neat...".
    # A piece followed by the clue words it stands for in quotes, "MARY
    # ('Contrary gardener') LAND ('to come down')", is a charade spelled out
    # in order, and reading carries on past the quote.
    total, got, pos, glossed = sum(counts), [], 0, False
    while sum(map(len, got)) < total:
        m = GLOSSLESS_WORD.match(line, pos)
        if not m:
            return None
        got.append(re.sub(r"[^A-Z]", "", m.group(1)))
        pos = m.end()
        gloss = QUOTED_GLOSS.match(line, pos)
        if gloss:
            glossed, pos = True, gloss.end()
    if sum(map(len, got)) != total:
        return None
    if glossed:
        # Glossed pieces break where the wordplay does, not the answer: the
        # enumeration says where its words end.
        letters, ends = "".join(got), list(itertools.accumulate(counts))
        return " ".join(letters[a:b] for a, b in zip([0] + ends, ends))
    return " ".join(got)


#: Marks a blogger types ahead of the answer: ".LEADERSHIP.", "*NOEL –" (a
#: themed light), "{NATIONALISM)", "[UNASPIRING –", "(on edit): BURN –".
LEAD_MARKS = re.compile(r"^(?:\s*\(on edit\)\s*:)?[\s.*{\[]+", re.I)
#: A struck letter, "[-f]ELL", "BUMBLE BEE[-b]": not in the answer.
STRUCK = re.compile(r"\[-[a-z]+\]")
#: An apostrophe bracketed as the blogger's working: "I[’]LL SAY".
BRACKETED_APOSTROPHE = re.compile(r"\[([\u2019'])\]")
#: An answer in ordinary case, ended by a dash or an equals sign: "gallycrow
#: –", "s kosh – KOS...", "xanthan gum –", "Adrianne = the inner letters".
PLAIN_ANSWER = re.compile(r"^([A-Za-z][a-z'\u2019 \-]*?[a-z])\s*(?:[\u2013\u2014=]|-\s|-$)")
#: Prose ahead of the answer in capitals: "The very beautiful NEFERTITI",
#: "The YELLOW BOOK was", "Simon ARMITAGE (not yet...)", "A cryptic
#: definition of AVERSION THERAPY". Words that build wordplay ("An anagram
#: of TOAST", "Hidden in GHANA USE") are not prose a printed answer follows.
PROSE_LEAD = re.compile(
    r"^(?:(?i:(?:a\s+)?(?:cryptic|double)\s+definition\s+of\s+)"
    r"|(?:\(?[A-Z]?[a-z][a-z\u2019']*\)?\s+){1,5})(?=[A-Z]{2})")
WORDPLAY_WORDS = frozenset(
    "anagram anagrams of in inside into around about round reversed reversal "
    "reverse back hidden sounds sound like homophone plus and with without "
    "after before is are gives giving from containing contains by then to on "
    "under over put take place remove first last letters letter initial "
    "half part minus less".split())
#: Single words a hint opens with that are never its answer.
PROSE_WORDS = frozenset(
    "anagram charade hidden homophone definition cryptic double triple "
    "lurker spoonerism reversal container insertion deletion".split())
#: A charade printed piece by piece, each with its meaning after an equals
#: sign: "SUBJECT = one that's ruled, MATTER = to be important",
#: "KEY=Caribbean island,PAD=home", "A,P=page,EX=from".
GLOSSED_PIECE = re.compile(r"\s*([A-Z][A-Z\u2019'.]*)(?=\s*[=,.\u2013\u2014]|\s+-\s|\s*$)")
NEXT_PIECE = re.compile(r",(?=\s*[A-Z][A-Z\u2019'.]*(?:\s*[=,.]|\s*$))")


#: A line that is only capital pieces, each run of them glossed in square brackets, and the joiners
#: that keep their order: "C LOUSE [caught | scoundrel] with AU [gold]".
BRACKET_GLOSS = re.compile(r"\[[^\[\]]*\]")
SPELLED_GLOSSED = re.compile(
    r"\s*(?:[A-Z][A-Z'’]*(?:\s+[A-Z][A-Z'’]*)*\s*\[[^\[\]]*\]\s*(?:(?:with|and|plus|then)\s+)?)+")
#: An answer typed short, then its wordplay in capitals: "HE – HE MP" for
#: HEMP (4). The printed letters, and what follows the dash.
SHORT_ANSWER = re.compile(r"^\s*([A-Z][A-Z'\u2019 ]*?)\s*(?:[\u2013\u2014=:]|-\s)\s*(.+)$")
#: A word in capitals, whole: not the capital that opens "Member".
CAPS_PIECE = re.compile(r"(?<![A-Za-z'\u2019])[A-Z]+(?![a-z])")
#: An answer with one letter slipped into lower case: "RESEMBLiNG (men,
#: gerbils)*".
CASE_SLIP = re.compile(r"[\s\-]*([A-Za-z][A-Za-z'\u2019]*)")


def _by_enum(letters, enum):
    """Letters broken where the enumeration breaks: "GALLYCROW", "5-4" ->
    "GALLY-CROW"."""
    out, pos = "", 0
    for i, part in enumerate(re.split(r"(\d+)", enum)):
        if i % 2:
            out += letters[pos:pos + int(part)]
            pos += int(part)
        elif out and i < len(re.split(r"(\d+)", enum)) - 1:
            out += "-" if re.search(r"[\-\u2013]", part) else " "
    return out


def answer_read_harder(line, enum):
    """The printed answer answer_by_enum cannot read, or None.

    Each shape here is one the blogs really print, and each must give exactly
    the letters the enumeration counts: marks ahead of the answer or struck
    letters inside it, an answer in ordinary case before its dash, prose
    ahead of an answer in capitals, and a charade printed as glossed pieces.
    """
    counts = [int(n) for n in re.findall(r"\d+", enum or "")]
    if not counts:
        return None
    total = sum(counts)
    line = "".join(c for c in unicodedata.normalize("NFKD", line)
                   if not unicodedata.combining(c))
    clean = BRACKETED_APOSTROPHE.sub(r"\1", LEAD_MARKS.sub("", STRUCK.sub("", line)))
    if clean != line:
        got = answer_by_enum(clean, enum)
        printed = printed_answer(clean)
        if got:
            return got
        if printed and enum_fits(printed, enum):
            return _by_enum(re.sub(r"[^A-Z]", "", printed), enum)
    plain = PLAIN_ANSWER.match(clean)
    # Capitalised, only one word: "Two definitions –", "Lego time –", "Nice
    # clue –" are the blogger talking, and "Anagram –" is wordplay.
    if plain and plain.group(1)[0].isupper() and (
            re.search(r"[\s\-]", plain.group(1))
            or plain.group(1).lower() in WORDPLAY_WORDS | PROSE_WORDS):
        plain = None
    if plain and len(re.sub(r"[^A-Za-z]", "", plain.group(1))) == total:
        return _by_enum(re.sub(r"[^A-Z]", "", plain.group(1).upper()), enum)
    lead = PROSE_LEAD.match(clean)
    prose = lead and re.findall(r"[a-z]+", lead.group(0).lower())
    # One small-letter word of the count's own length ahead of capitals is the
    # answer, and the capitals its wordplay: "hoise HOUSE (college) with...",
    # "buchu BUNCH UP, deprived of N and P".
    first_word = lead and lead.group(0).strip()
    if (first_word and len(counts) == 1 and first_word.isalpha() and first_word.islower()
            and len(first_word) == total and first_word not in WORDPLAY_WORDS | PROSE_WORDS):
        return first_word.upper()
    if prose and ("definition" in prose or not set(prose) & WORDPLAY_WORDS):
        words, pos = [], lead.end()
        for n in counts:
            m = CAPS_WORD.match(clean, pos)
            if not m or len(re.sub(r"[^A-Z]", "", m.group(1))) != n:
                break
            words.append(m.group(1))
            pos = m.end()
        else:
            if not re.match(r"[A-Za-z]", clean[pos:pos + 1]):
                return " ".join(words)
    first = GLOSSED_PIECE.match(clean)
    if first and re.match(r"\s*[=,]", clean[first.end():]):
        got, pos = [], 0
        while sum(map(len, got)) < total:
            m = GLOSSED_PIECE.match(clean, pos)
            if not m:
                return None
            got.append(re.sub(r"[^A-Z]", "", m.group(1)))
            pos = m.end()
            if sum(map(len, got)) >= total:
                break
            if clean[pos:pos + 1] != ",":
                nxt = NEXT_PIECE.search(clean, pos)
                if not nxt or "=" not in clean[pos:nxt.start()]:
                    return None
                pos = nxt.start()
            pos += 1
        if len(got) > 1 and sum(map(len, got)) == total:
            return _by_enum("".join(got), enum)
    # A charade printed with no answer line, only its pieces in capitals each run glossed in square
    # brackets and joined in order: "C LOUSE [caught | scoundrel] with AU [gold]" is CLOUSEAU (8).
    # Only order-keeping joiners count (not "in", "around"), the whole line must be pieces and
    # glosses, and the pieces must spell the enumeration's letters exactly.
    if SPELLED_GLOSSED.fullmatch(clean):
        spelled = "".join(CAPS_PIECE.findall(BRACKET_GLOSS.sub(" ", clean)))
        if len(CAPS_PIECE.findall(BRACKET_GLOSS.sub(" ", clean))) > 1 and len(spelled) == total:
            return _by_enum(spelled, enum)
    # Typed with one letter in lower case, "RESEMBLiNG (men, gerbils)*": the
    # words the enumeration counts, every letter but one a capital.
    words, pos = [], 0
    for n in counts:
        m = CASE_SLIP.match(clean, pos)
        if not m or len(re.sub(r"[^A-Za-z]", "", m.group(1))) != n:
            break
        words.append(m.group(1))
        pos = m.end()
    else:
        typed = "".join(words)
        if (sum(c.islower() for c in typed) == 1 and total >= 4
                and not re.match(r"[A-Za-z]", clean[pos:pos + 1])):
            return _by_enum(re.sub(r"[^A-Z]", "", typed.upper()), enum)
    # Typed short, "HE – HE MP" under (4): every capitalised word after the
    # dash, joined, counts the enumeration exactly and opens with what was
    # typed. That is the wordplay spelling the answer out in order.
    short = SHORT_ANSWER.match(clean)
    if short:
        typed = re.sub(r"[^A-Z]", "", short.group(1))
        spelled = "".join(CAPS_PIECE.findall(short.group(2)))
        if 0 < len(typed) < total == len(spelled) and spelled.startswith(typed):
            return _by_enum(spelled, enum)
    return None


#: A printed answer the blogger ended with a dash: "PINCH POINT - PINCH...".
#: That is the answer as they meant it, and an enumeration disagreeing with it
#: is the typo -- "(5)" for (5,5) -- so it is never cut down to fit.
DASH_ENDED = re.compile(r"^[^a-z\u2013\u2014]*?[A-Z!?.']\s*(?:[\u2013\u2014]|-\s)")


def enum_fits(printed, enum):
    """Has this printed answer the letter count its enumeration gives?"""
    counts = [int(n) for n in re.findall(r"\d+", enum or "")]
    return printed is not None and len(re.sub(r"[^A-Z]", "", printed)) == sum(counts)


def answer_line(line):
    """printed_answer, for a line that may instead be a clue.

    A clue can open in capitals -- "RIP, weightlifter? Sentimental stuff
    (4-6)", "WASP, say, taking the vote... (10)" -- and it ends in its
    enumeration, which the capitals it opens with do not have the length of.
    An answer printed with its count, "SLOUGH (6)", does.
    """
    printed = printed_answer(line)
    e = ENUM.search(line)
    if printed and e and not enum_fits(printed, e.group(1)):
        return None
    return printed


def printed_enumeration(printed):
    """ "ROLLER COASTER" -> "6,7", "SHOW-JUMPERS" -> "4-7"; None if no letters."""
    parts = re.split(r"([ ,\-\u2013\u2014]+)", printed)
    out = ""
    for i, part in enumerate(parts):
        if i % 2:
            out += "-" if re.search(r"[\-\u2013\u2014]", part) else ","
        else:
            n = len(re.sub(r"[^A-Z]", "", part))
            if not n:
                return None
            out += str(n)
    return out or None


def spaced_answer(printed):
    """ "RICE,PAPER" -> "RICE PAPER", "SHOW-JUMPERS" kept; None for one word.

    The letters-only answer loses the word breaks, and a count the blog typed
    wrong can only be rebuilt from them."""
    out, sep = "", ""
    for i, part in enumerate(re.split(r"([ ,\-\u2013\u2014]+)", printed)):
        letters = re.sub(r"[^A-Z]", "", part)
        if i % 2:
            sep = "-" if re.search(r"[\-\u2013\u2014]", part) else " "
        elif letters:
            out += (sep if out else "") + letters
    return out if re.search(r"[ -]", out) else None


def answer_words(printed):
    """The words of a printed answer: "YORKSHIRE DALES" -> ["YORKSHIRE", "DALES"]."""
    return [w for w in (re.sub(r"[^A-Z]", "", part)
                        for part in WORD_BREAK.split(printed)) if w]


#: An answer run straight on into its wordplay, with no mark to stop at: "IDYLLS reversal of DI, YLLS",
#: "CUSTARD (A CRUST)*". Read only on the line under a clue that prints no count, so nothing else says
#: where the answer ends (countless_answer).
RUN_ON = re.compile(r"^([A-Z][A-Z'\u2019]+(?:[ \-][A-Z][A-Z'\u2019]+)*)\s+(?=\([A-Z]|(?:reversal|anagram|hidden)\b)")


def countless_answer(line):
    """The capitals a run-on answer line opens with, three letters or more, else None."""
    m = RUN_ON.match(line)
    return m.group(1) if m and len(re.sub(r"[^A-Z]", "", m.group(1))) >= 3 else None


def typed_count(clue):
    """The count of a clue whose enumeration ends in a stray mark ENUM does not
    read, "(4,5).", as the enumeration it means; None if it has none."""
    loose = LOOSE_ENUM.search(clue or "")
    return re.sub(r"[.\s]+", ",", loose.group(1).strip()) if loose else None


#: How many of a post's counted clues must have their answer in ordinary case
#: on the next line for that to be the post's style, and what share of them.
PLAIN_MIN, PLAIN_SHARE = 10, 0.5


def answers_plain(rendered):
    """Does this post print its answers in ordinary case, "appalti \u2013 APP...",
    each on the line under its clue? Judged where the clue's own count proves
    the answer (answer_by_enum)."""
    counted = plain = 0
    for clue, below in zip(rendered, rendered[1:]):
        e = ENUM.search(clue)
        if e:
            counted += 1
            plain += bool(plain_answer(below) and answer_by_enum(below, e.group(1)))
    return plain >= PLAIN_MIN and plain >= PLAIN_SHARE * counted


def plain_answer(line):
    """The ordinary-case answer opening a line, up to its dash, or None."""
    m = PLAIN_ANSWER.match(line.lstrip("\u2018\u2019\u201c'\""))
    if not m or ENUM.search(line) or len(m.group(1).split()) > 4:
        return None
    return m.group(1).upper()


def link_lights(match, direction):
    """The lights a linked head names, in the order the answer runs through them.

    None when the numbers are not a linked head: two names for the same light
    ("10/10, but I'm in Denver airport") is a blogger writing prose, and the
    order the lights are printed in is the only thing that says which letters
    go where, so a repeat has nothing to say.
    """
    lights = [(int(match.group(1)),
               DIRECTION_OF.get((match.group(2) or "").lower(), direction))]
    for number, suffix in LINK_PART.findall(match.group(3)):
        lights.append((int(number),
                       DIRECTION_OF.get(suffix.lower(), direction)))
    return None if len(set(lights)) != len(lights) else lights


def link_suffixes(match):
    """The suffix each light of a linked head was printed with, "" for none,
    in link_lights' order."""
    return [match.group(2) or ""] + [s for _n, s in LINK_PART.findall(match.group(3))]


def place_continuations(entries, unsplit, guessed, pointers):
    """Turn a continuation a linked head numbered without a suffix to the
    other direction when the post prints its "See N" pointer to the same
    leader under that direction's heading: tls-1121's "16 & 6" in the Across
    list is YOKO at 16 across and ONO at 6 down, "6 (See 16 Across)" under
    Down; the pointer's own entry, blank or the same answer again, is the
    repeat one_entry_per_light drops. A linked answer left unsplit marks each continuation still unplaced as `guessed`, an index
    into its lights, for the grid to try both ways (times_grids.splits)."""
    def other(light):
        n, d = light
        return (n, "down" if d == "across" else "across")

    def turned(light, leader):
        flip = other(light)
        return light in guessed and light not in pointers and pointers.get(flip) == leader
    for e in entries:
        light = (e["number"], e["direction"])
        if continuation_target(e.get("clue")) is not None and turned(
                light, continuation_target(e["clue"])):
            e["direction"] = other(light)[1]
    for u in unsplit:
        lead = u["lights"][0][0]
        lights = [other(tuple(x)) if i and turned(tuple(x), lead) else tuple(x)
                  for i, x in enumerate(u["lights"])]
        u["lights"] = [list(x) for x in lights]
        left = [i for i, x in enumerate(lights) if i and x in guessed and x not in pointers]
        if left:
            u["guessed"] = left


def link_pieces(lights, printed, enum):
    """Which letters of a linked answer belong to which light, or None to refuse.

    A light boundary inside a linked answer is a WORD boundary — that is how
    this corpus reads every split answer — so the printed answer's own words
    are the only slice points there are. One word per light is therefore the
    one case the blog settles; with more words than lights it does not say
    which break is the light break, and nothing chooses between COME HELL /
    OR HIGH WATER and COME HELL OR HIGH / WATER. Refused, never guessed: a
    wrong split reconstructs a wrong grid that nobody can see is wrong.

    Fewer words than lights is not a linked answer at all — a light cannot be
    part of a word — so the line opened with numbers that meant something else
    ("4/7 of 19 is a very small amount") and is read as the clue its first
    number names.

    The enumeration is the cross-check, not the slicer: it and the answer come
    off different lines, so a disagreement between them means one was misread.
    It only gets a vote when it counts the whole answer, because a blogger who
    prints a linked clue's enumeration as the LEADING light's count alone —
    "(8)" over LAUGHING GEAR — is not disagreeing about anything.
    """
    words = answer_words(printed)
    if len(words) < len(lights):
        return [(lights[0], "".join(words))]
    if len(words) != len(lights) or min(len(w) for w in words) < MIN_LIGHT:
        return None
    counts = [int(n) for n in re.findall(r"\d+", enum or "")]
    if sum(counts) == sum(len(w) for w in words) and counts != [len(w) for w in words]:
        return None
    return list(zip(lights, words))


def continuation_target(clue):
    """The number a "See N" clue points at, or None if this clue is a real one."""
    return pointer_target(clue, counted=True)


#: How many lines after a clue its enumeration may pick the answer out of.
CLUED_REACH = 2

#: The number an unnumbered clue carries until number_orphans places it.
ORPHAN = 0


def number_orphans(entries, orphans=None):
    """Give each unnumbered clue the one number it can be, or drop it into
    `orphans` with the numbers printed `after` and `before` it, for the grid to
    place (times_grids.place_orphans).

    A list runs in number order, so an unnumbered clue printed between 11 and
    13 across is a light numbered 12 -- the one number between its neighbours
    that its direction does not already have; one opening its list is one
    of the numbers below the first. Of several such numbers, one the other
    direction has must start with the orphan's first letter, since both
    lights start in its cell. When that still leaves two the clue is
    dropped, and so is a whole-grid guess like "the one number no light
    carries": the missing number may be a different light the blogger left
    out, and a guessed number reconstructs a wrong grid.
    """
    kept = []
    for e in entries:
        if e["number"] != ORPHAN:
            kept.append(e)
            continue
        same = [x for x in entries if x["direction"] == e["direction"]]
        mine = same.index(e)
        before = [x["number"] for x in same[:mine] if x["number"] != ORPHAN]
        after = [x["number"] for x in same[mine + 1:] if x["number"] != ORPHAN]
        if orphans is not None:
            orphans.append(dict(e, after=before[-1] if before else 0,
                                before=after[0] if after else None))
        if not after:
            continue
        taken = {x["number"] for x in same}
        free = [n for n in range(before[-1] + 1 if before else 1, after[0]) if n not in taken]
        if len(free) > 1:
            # A number the other direction has starts in the same cell, so
            # its answer opens with the same letter; one neither direction
            # has could be a light the blogger left out, so it stays.
            other = {x["number"]: x["answer"] for x in entries
                     if x["direction"] != e["direction"] and x["number"] != ORPHAN}
            free = [n for n in free
                    if n not in other or other[n][:1] == (e["answer"] or "")[:1]]
        if len(free) == 1:
            e["number"] = free[0]
            kept.append(e)
            if orphans is not None:
                orphans.pop()
    entries[:] = kept


def one_entry_per_light(entries):
    """One light, one entry — two answers on one light is a list no grid fits.

    A linked group emits an entry for every light it covers and the blogger
    may ALSO have printed one of those lights on a line of its own. Where the
    two agree the repeat is dropped, and so is a blank answer beside one the
    post did print.

    Where they disagree, the light is already spoken for and the continuation
    is the one in the wrong place: the blog numbered it without a direction —
    "7/10", not "7/10dn" — so it took the direction of the heading its clue
    was printed under, and the other direction is the only one left for it.
    """
    seen, kept = {}, []
    for e in entries:
        key = (e["number"], e["direction"])
        if seen.get(key) == e["answer"] or (key in seen and not e["answer"]):
            continue
        if seen.get(key) == "":          # a clue read unanswered, then answered
            kept = [k for k in kept if (k["number"], k["direction"]) != key]
            del seen[key]
        if key in seen and continuation_target(e["clue"]) is not None:
            other = "down" if e["direction"] == "across" else "across"
            if (e["number"], other) not in seen:
                e["direction"] = other
                key = (e["number"], other)
        seen[key] = e["answer"]
        kept.append(e)
    entries[:] = kept


def trim_continuations(entries):
    """Take back the letters a leader printed that belong to another light.

    Some bloggers print a linked answer once under its leading light and then
    print it AGAIN under the continuation, whose clue is "See 3": LAUGHING
    GEAR at 3 down and GEAR at 18 across. Left alone that is one light four
    letters too long and one light counted twice, which is a light list no
    grid fits. The continuation's own printing is exact, so the leader gives
    those letters back.

    The leader is found by its letters, not by its direction: "See 3" does not
    say which 3, and the light whose answer ENDS in the continuation's answer
    is the one that is carrying it. A number where both directions would
    answer is left alone.
    """
    by_number = {}
    for e in entries:
        by_number.setdefault(e["number"], []).append(e)
    for e in entries:
        target = continuation_target(e["clue"])
        if target is None:
            continue
        leaders = [x for x in by_number.get(target, [])
                   if x is not e and len(x["answer"]) > len(e["answer"])
                   and x["answer"].endswith(e["answer"])]
        if len(leaders) == 1:
            leader = leaders[0]
            leader["answer"] = leader["answer"][:-len(e["answer"])]


def read_by_eye(rec, table):
    """rec with the lights `table` (a BY_EYE file) holds for its post laid over the parser's; a
    linked answer any of whose lights is named there is the table's whole, as is an unnumbered
    clue whose answer the table numbers. A "number" there is the puzzle's, for a title that misprints it,
    and a "series" the post's, for one filed under another paper's."""
    row = table.get(str(rec["post_id"]), {})
    rec = {**rec, **{k: row[k] for k in ("number", "series") if row.get(k)}}
    fix = {(int(k.split()[0]), k.split()[1]): v for k, v in row.items() if k not in ("_", "number", "series")}
    if not fix:
        return rec
    entries = [e for e in rec["entries"] if (e["number"], e["direction"]) not in fix]
    for (number, way), light in fix.items():
        if light:
            answer, count, clue, spaced, run = (*light, None, None)[:5]
            entries.append({"number": number, "direction": way, "answer": answer, "clue": clue,
                            "enumeration": count, **({"answer_spaced": spaced} if spaced else {}),
                            **({"run": run} if run else {})})
    entries.sort(key=lambda e: (e["direction"], e["number"]))
    numbered = {light[0] for light in fix.values() if light}
    left = {"unsplit": [g for g in rec.get("unsplit") or ()
                        if not any(tuple(x) in fix for x in g["lights"])],
            "orphans": [o for o in rec.get("orphans") or () if o["answer"] not in numbered]}
    return {**{k: v for k, v in rec.items() if k not in left}, "entries": entries,
            **{k: v for k, v in left.items() if v}}


def parse_post(post):
    """One post to its entries. Returns None for anything that is not a puzzle."""
    cats = post.get("categories", [])
    series = next((SERIES[c] for c in cats if c in SERIES), None)
    if series is None:
        return None

    orphans = []
    entries, unsplit = read_entries(lines(post["content"]["rendered"]), orphans)
    if not entries and not unsplit:
        return None
    number = puzzle_number(post)
    rec = {
        "post_id": post["id"], "date": post["date"][:10], "slug": post["slug"],
        "link": post.get("link"), "series": filed_series(post, series, number),
        "number": number,
        "title": html.unescape(post.get("title", {}).get("rendered", "")),
        "entries": entries,
    }
    if unsplit:
        rec["unsplit"] = unsplit
    if orphans:
        rec["orphans"] = orphans
    return read_by_eye(rec, json.loads(BY_EYE.read_text(encoding="utf-8")))


def read_entries(rendered, orphans=None):
    """(entries, unsplit) off a post's flattened lines: every light the clue
    list names, with its clue, answer and enumeration, and the linked clues
    whose split the post does not settle. `orphans`, a list, takes the clues
    printed with no number that their place in the list does not settle."""
    entries, unsplit = [], []
    direction, lights, clue, enum, head_clue = None, None, None, None, None
    # A bare number cell owns the line after it: in the table eras the clue
    # (or the answer) sits in the next cell, and a clue that opens with a
    # number -- "24-hour periods", "10 pence secured", "3D viewer" -- is that
    # light's clue, not a new light.
    bare = False
    # Lines after a clue still read by its enumeration: the answer, or one
    # aside first ("…He's so sappy, I just can't help it!") and then it.
    just_clued = 0
    # A light is answered once, so a number line naming one that already has
    # its answer is the blogger's prose -- "1 SEN = 1/100th of a yen" under
    # 12's answer -- not the light again. A number that merely goes backwards
    # is left alone: that is a typo ("28" for 18), and refusing it would take
    # every light after the typo with it. A post with no Down heading at all,
    # or no heading of either kind, starts its Down list where the numbers
    # restart at 1 or 2.
    headed_down = any(clue_text.PLAIN_HEADING.match(ln) and clue_text.PLAIN_HEADING.match(ln).group(1).lower()
                      == "down" for ln in rendered)
    last, answered = 0, set()
    headed = {}
    # A linked group's lights and letters, so a second head naming the same
    # lights for the same answer is known for what it is.
    linked = {}
    # The lights a linked head named with no suffix, so took the heading's
    # direction, and the "See N" lines the post prints under a heading of
    # their own (tls-1121's "16 & 6" under Across, "6 (See 16 Across)" under
    # Down): place_continuations turns the one by the other.
    guessed, pointers = set(), {}
    plain_style = answers_plain(rendered)

    def flush(printed):
        nonlocal last, clue, enum
        if not lights or not printed:
            return
        # Some bloggers copy the clue without its enumeration. The answer
        # they print under it has the word breaks, so the count is theirs.
        # A count typed malformed -- "(10", "{10)", "(7),", "(3.4)" -- is replaced by
        # the well-formed one when its total is the answer's.
        if enum is None and clue and not is_continuation_line(clue):
            enum = printed_enumeration(printed)
            loose = LOOSE_ENUM.search(clue)
            if loose:
                typed = re.sub(r"[.\s]+", ",", loose.group(1).strip())
                if enum_fits(printed, typed):
                    enum = typed
                clue = f"{clue[:loose.start()]} ({enum})" if enum else clue
            elif enum and not WORDED_ENUM.search(clue):
                clue = f"{clue} ({enum})"
        # "(35)" over HAY FEVER: the blog dropped the comma from (3,5). Read
        # as the printed answer's words when their counts are its digits.
        words = printed_enumeration(printed)
        if (enum and words and re.fullmatch(r"\d+", enum) and not enum_fits(printed, enum)
                and re.sub(r"\D", "", words) == enum):
            enum = words
            m = ENUM.search(clue or "")
            clue = f"{clue[:m.start()]}({enum})" if m else clue
        if len(lights) > 1:
            # Toughie 172 clues FAIR GAME twice, "10a & 7d" under Across and
            # "7d & 10a" under Down ("two clues for the price of one"): the
            # same lights holding the same answer. The second head is another
            # clue to the group already read, not a new group running the
            # other way, which would put FAIR at 7d and GAME at 10a too.
            group = (frozenset(lights), re.sub(r"[^A-Z]", "", printed))
            if group in linked:
                return
            linked[group] = lights
        if lights[0][1] == (direction or "across"):  # a linked group sits at its leader
            last = max(last, lights[0][0])
        if len(lights) == 1:
            answered.add(lights[0])
        letters = re.sub(r"[^A-Z]", "", printed)
        pieces = ([(lights[0], letters)] if len(lights) == 1
                  else link_pieces(lights, printed, enum))
        if pieces is None:            # a linked clue whose split the blog
            unsplit.append({          # does not settle: the grid splits it
                "lights": [[n, d] for n, d in lights],
                "answer": letters, "enumeration": enum,
                "answer_printed": printed, "clue": tidy(clue) if clue else clue,
            })
            return
        # link_pieces handing back one light for a head that named several is
        # it saying those numbers were never a linked head, so the numbers are
        # part of the clue and go back into its text.
        text = head_clue if len(pieces) < len(lights) else clue
        text = tidy(text) if text else text
        spaced = spaced_answer(printed)
        leader = pieces[0][0][0]
        for i, ((n, d), piece) in enumerate(pieces):
            entries.append({
                "number": n, "direction": d, "answer": piece,
                # The corpus's leader form: the WHOLE answer's enumeration sits
                # on the light that carries the clue and every continuation
                # carries null, pointing back with the "See N" the blog writes.
                "clue": text if i == 0 else (f"See {leader}" if text else None),
                "enumeration": enum if i == 0 else None,
            })
            if (n, d) in headed:
                entries[-1]["heading"] = headed[(n, d)]
            if i == 0 and spaced:
                # Like the enumeration, the whole answer's word breaks sit
                # on the light that leads it.
                entries[-1]["answer_spaced"] = spaced
        if len(lights) > 1:
            entries[-len(pieces)].update(_head=lights[1:], _plain=clue)

    def unanswered():
        """A clue with its count whose answer the post never printed in a form
        this reader knows -- prose ("A hidden word IN Gha NA USE"), a name in
        mixed case -- is still a light: its count is its length, and the
        answer is left blank for the grid's crossings and the answer fill."""
        if lights and len(lights) == 1 and continuation_target(clue) is not None:
            pointers[lights[0]] = continuation_target(clue)
        if (lights and len(lights) == 1 and lights[0][0] != ORPHAN and clue and enum
                and not is_continuation_line(clue) and lights[0] not in answered):
            entries.append({"number": lights[0][0], "direction": lights[0][1],
                            "answer": "", "clue": tidy(clue), "enumeration": enum})
            if lights[0] in headed:
                entries[-1]["heading"] = headed[lights[0]]

    for ln in rendered:
        if not ln:
            continue
        stray = STRAY_NUMBER.match(ln)
        if stray:
            ln = stray.group(1) or stray.group(2)
        if lights and clue and enum:
            ln = clue_text.unslipped(ln, enum)
        # DOWN and ACROSS are answers too: under a clue still waiting for its
        # answer, a heading-shaped line its enumeration counts is that answer.
        if clue_text.PLAIN_HEADING.match(ln) and not (lights and clue and enum_fits(ln.upper(), enum)):
            heading = clue_text.PLAIN_HEADING.match(ln).group(1).lower()
            if direction is None and heading == "across":
                # Whatever came before the Across list is the blogger's
                # preamble -- "1ac END UP went straight in", then a glossary
                # line "DDCDH: DD/CD hybrid" to answer it -- not the puzzle.
                entries.clear()
                unsplit.clear()
                answered.clear()
            unanswered()
            if (heading == "down" and direction == "down" and entries
                    and not any(e["direction"] == "across" for e in entries)):
                # A second Down heading over a list that restarts: the first
                # was the Across list misheaded (TLS 1138 and 1132 both open
                # "<b>Down</b>"). Its lights run across.
                def turned(key):
                    return (key[0], "across") if key[1] == "down" else key
                for e in entries:
                    e["direction"] = "across"
                    e.pop("heading", None)
                for u in unsplit:
                    u["lights"] = [[n, "across"] for n, _ in u["lights"]]
                answered = {turned(k) for k in answered}
                headed = {turned(k): v for k, v in headed.items() if v != "down"}
                guessed = {turned(k) for k in guessed}
                pointers = {turned(k): v for k, v in pointers.items()}
                linked = {g: [turned(k) for k in ls] for g, ls in linked.items()}
            direction = heading
            last = 0
            lights, clue, enum = None, None, None
            continue
        rest, these = None, None
        owned, bare = bare, False
        clued = just_clued > 0 and lights is not None
        just_clued = max(just_clued - 1, 0)
        m = NUMBERED.match(ln)
        if owned and m and (not m.group(2) or BARE_SUFFIX.match(m.group(2))):
            owned = False             # another bare number: a new light
        # A linked head only counts inside a clue list. Before the first
        # heading the blogger is writing about the puzzle, and "23ac / 24ac
        # CHARACTER ACTORS" in a preamble is a remark, not a clue.
        m = LINK_HEAD.match(ln) if direction and not owned else None
        if m:
            these = link_lights(m, direction)
            rest = LINK_TAIL.sub("", ln[m.end():]).strip()
            if these:
                guessed.update(light for light, suffix in zip(these, link_suffixes(m))
                               if not suffix)
            if these and len(these) == 1 and m.group(2) and these[0][1] != direction:
                headed[these[0]] = direction
            # A line of prose can open with numbers too ("4, 11 & 15 were also
            # pretty similar"). What a clue line always ends in is its own
            # enumeration, and a bare head cell ends at the numbers, so
            # anything else after them is somebody talking about the puzzle.
            if rest and not (ENUM.search(rest) or printed_answer(rest)):
                these = None
        if these is None and not owned:
            m = NUMBERED.match(ln)
            if m:
                number, rest = int(m.group(1)), m.group(2).strip()
                way = direction or "across"
                suffix = BARE_SUFFIX.match(rest)
                glued = None if suffix else glued_suffix(ln)
                if suffix:
                    rest, way = "", DIRECTION_OF[suffix.group(1).lower()]
                elif glued:
                    rest, way = glued
                # A suffix against the heading it sits under ("24d" in the
                # Across list) is one of the two mistyped; the grid decides
                # (times_grids.as_headed), so the heading is kept beside it.
                # A head LINK_HEAD reads is held to the same above.
                if (suffix or glued) and direction and way != direction:
                    headed[(number, way)] = direction
                if (way == "across" and not headed_down and not (suffix or glued)
                        and number <= 2 < last):
                    direction, way, last = "down", "down", 0
                other = headed.get((number, way))
                if ((number, way) in answered and way == direction and other
                        and other != way and (number, other) not in answered):
                    # "1d Boat a metre in length" under Across, then "1d Safety
                    # device" under Down (ST 2691): the light now printed under
                    # its own heading settles it, so the earlier suffix was the
                    # typo and that light runs the way its heading said.
                    for e in entries:
                        if (e["number"], e["direction"]) == (number, way) and e.get("heading") == other:
                            e["direction"] = other
                            e.pop("heading")
                    answered.discard((number, way))
                    answered.add((number, other))
                    del headed[(number, way)]
                if (number, way) not in answered:
                    these = [(number, way)]
        if these is not None:
            unanswered()
            lights, clue, enum = these, None, None
            head_clue = ln if len(these) > 1 else None
            if not rest:              # a bare number cell; its row follows
                bare = True
                continue
            # "– ANSWER – clue (n)": taken only when the answer's letters are the count.
            led = clue_text.led_answer(rest) if len(these) == 1 else None
            e = led and ENUM.search(led[2])
            if e and enum_fits(led[1], e.group(1)):
                clue, enum = led[2], e.group(1).strip()
                flush(led[0])
                lights = None
                continue
            printed = answer_line(rest)
            if printed:               # number and answer on one line
                flush(printed)
                lights = None
                continue
            clue = rest               # number and clue text on one line
            e = ENUM.search(rest)
            enum = e.group(1).strip() if e else None
            just_clued = CLUED_REACH
            continue
        printed = answer_line(ln)
        # A linked answer may carry only its leading light's count, "(8)" over
        # LAUGHING GEAR, so only an answer with none is read off it there.
        if clued and (printed is None or (len(lights) == 1
                                          and not enum_fits(printed, enum)
                                          and not DASH_ENDED.match(ln))):
            printed = answer_by_enum(ln, enum) or answer_read_harder(ln, enum) or printed
        if printed is None and clued and enum is None and clue and len(lights) == 1:
            # "...sailors' bogy (4,5)." over "Davy Jones \u2013", or no count at
            # all in a post whose answers are all in ordinary case.
            count = typed_count(clue)
            if count:
                printed = answer_by_enum(ln, count)
            elif just_clued == CLUED_REACH - 1 and not WORDED_ENUM.search(clue):
                printed = countless_answer(ln) or (plain_answer(ln) if plain_style else None)
        if printed and lights is not None:
            flush(printed)
            lights, clue, enum = None, None, None
            continue
        # A clue cell broken by <br /> -- "…get together for" then
        # "programme (4,5)" -- is one clue, up to the fragment with its count.
        if lights is not None and clue and enum is None and clued and not is_continuation_line(clue):
            clue = f"{clue} {ln}"
            e = ENUM.search(clue)
            enum = e.group(1).strip() if e else None
            continue
        # The cell after a bare number is its clue even without an
        # enumeration, once it is not the answer.
        if lights is not None and clue is None and (
                ENUM.search(ln) or is_continuation_line(ln)
                or (owned and re.search(r"[a-z]", ln))):
            clue = ln                 # the clue arrived in its own cell
            e = ENUM.search(ln)
            enum = e.group(1).strip() if e else None
            just_clued = CLUED_REACH
        elif lights is None and direction and ENUM.search(ln):
            # A clue with no light of its own: its number was left off, or
            # was one already answered ("7" typed for 17). number_orphans
            # decides what it is once the whole list has been read.
            lights, clue = [(ORPHAN, direction)], ln
            enum = ENUM.search(ln).group(1).strip()
            just_clued = CLUED_REACH

    unanswered()
    number_orphans(entries, orphans)
    place_continuations(entries, unsplit, guessed, pointers)
    one_entry_per_light(entries)
    trim_continuations(entries)
    leader_form(entries)
    return entries, unsplit


def leader_form(entries):
    """Put the whole linked answer's count on the light its head leads.

    A blogger may print only the leading light's own count under a linked
    head -- "11a and 7d He and I are prominent members... (8)" over PERIODIC
    TABLE -- and may print the leader's letters alone, the continuation's on a
    line of its own: "2d & 3 Down ... (6)" MOULIN, then "3d See 2 Down (5)"
    ROUGE. Once every light the head names is a "See" pointing back at it, the
    head was a real link, so its numbers leave the clue, the leader counts the
    whole answer, one part per light in the head's order (each continuation's
    own count, else its answer's length, which the blog's split printed), and
    every continuation carries null. A head that names a light no pointer
    answers stays as the clue's text: "4/7 of 19 is..." is prose.
    """
    for lead in entries:
        head, plain = lead.pop("_head", None), lead.pop("_plain", None)
        if not head:
            continue
        rest = []
        for n, d in head:
            points = [e for e in entries if e["number"] == n and e is not lead
                      and continuation_target(e.get("clue")) == lead["number"]]
            points.sort(key=lambda e: e["direction"] != d)
            rest.append(points[0] if points else None)
        if None in rest:
            continue
        if plain is not None:
            lead["clue"] = plain
        own = lead.get("enumeration")
        if not own:
            continue
        if enum_fits(lead["answer"], own):
            whole = ",".join([own] + [e.get("enumeration") or str(len(e["answer"]))
                                      for e in rest])
            lead["enumeration"] = whole
            m = ENUM.search(lead["clue"] or "")
            if m:
                lead["clue"] = f"{lead['clue'][:m.start()]}({whole})"
        # A pointer loses its own count and its glued suffix ("See 12a (5)" is
        # "See 12 across"), and names the leader's direction where the other
        # light numbered N, the one in its own direction, would be read instead.
        twin = any(e["number"] == lead["number"] and e["direction"] != lead["direction"]
                   for e in entries)
        for e in rest:
            e["enumeration"] = None
            m = ENUM.search(e["clue"])
            text = e["clue"][:m.start()].rstrip() if m else e["clue"]
            glued = GLUED_POINTER.match(text)
            if glued:
                text = f"See {glued.group(1)} {DIRECTION_OF[glued.group(2).lower()]}"
            if twin and e["direction"] != lead["direction"] and not NAMED_WAY.match(text):
                text = f"{text} {lead['direction']}"
            e["clue"] = text


def leader_numbers(entries):
    """The numbers that lead a linked group, named by their continuations."""
    return {n for n in (continuation_target(e.get("clue")) for e in entries) if n}


def enum_agrees(entry, leaders=()):
    """Does the answer have the length its own enumeration claims?

    The two come from different halves of the post — the clue line and the
    answer line — so agreement is the one check that catches a misread answer
    without a human reading it. Entries with no enumeration cannot be checked,
    and neither can a light that LEADS a linked group: it holds the whole
    group's enumeration by the corpus's leader form and only its own letters,
    so the two disagree by design.
    """
    if not entry.get("enumeration") or entry.get("number") in leaders:
        return None
    want = clue_text.count_total(entry["enumeration"])
    return want == len(entry["answer"])


def plausible(rec):
    """Is the entry count one the series prints? The Sunday Times's Christmas
    puzzle is a Jumbo in the weekly's own numbering, so a Weekend post may
    have a Jumbo's count (times_grids.size rebuilds it at 23x23)."""
    n = len(rec["entries"])
    ranges = [PLAUSIBLE.get(rec["series"])]
    if rec["series"] == "Weekend Cryptic":
        ranges.append(PLAUSIBLE["Jumbo Cryptic"])
    return ranges[0] is None or any(lo <= n and (hi is None or n <= hi)
                                    for lo, hi in ranges)


#: This parser's cursor in the posts manifest (tools/media_manifest.py).
READER = "parse_timesforthetimes"


def post_order(post_id):
    """Where a post's record sits in OUT: its file name's order."""
    return f"{post_id}.json"


def run(write=True, limit=None, full=False):
    """Parse the posts into OUT. The post list is the SSD manifest
    fetch_wp_blog appends to, never a listing of the media disk; a run that
    writes reads only the posts added since the last one and merges their
    records into OUT, and reads them all (`full`) only when this parser
    changed, the manifest was rebuilt, or OUT is missing."""
    name = media_manifest.posts_name(POSTS)
    version = media_manifest.source_version("parse_timesforthetimes.py", "groups.py",
                                            "data/timesforthetimes_lights.json")
    new, whole, mark = media_manifest.unread(name, READER, version)
    whole = whole or full or bool(limit) or not write
    #: {file name: its OUT line}: the records an earlier run kept, when this one adds to them.
    held = {}
    if not whole:
        try:
            with open(OUT, encoding="utf-8") as f:
                held = {post_order(json.loads(ln)["post_id"]): ln for ln in f if ln.strip()}
        except FileNotFoundError:
            whole = True
    if whole:
        new = media_manifest.rows(name)
    files = sorted({POSTS / post_order(r["id"]) for r in new}, key=lambda f: f.name)
    if limit:
        files = files[:limit]
    if not files and whole:
        print(f"no cached posts in {POSTS} — run tools/fetch_wp_blog.py timesforthetimes")
        return None
    by_year, by_series, odd, unsplit = {}, {}, [], []
    kept = withtext = checked = agreed = 0
    out = {} if write else None
    for f in files:
        post = json.loads(f.read_text(encoding="utf-8"))
        rec = parse_post(post)
        if rec is None:
            continue
        ok = plausible(rec)
        year = rec["date"][:4]
        texts = sum(1 for e in rec["entries"] if e["clue"])
        full_text = texts >= len(rec["entries"]) * 0.8
        y = by_year.setdefault(year, [0, 0, 0])
        y[0] += 1
        y[1] += ok
        y[2] += ok and full_text
        s = by_series.setdefault(rec["series"], [0, 0, 0])
        s[0] += 1
        s[1] += ok
        s[2] += ok and full_text
        if not ok:
            odd.append((rec["slug"], rec["series"], len(rec["entries"])))
            continue
        kept += 1
        withtext += full_text
        for u in rec.get("unsplit", ()):
            unsplit.append((rec["slug"], rec["series"], u))
        leaders = leader_numbers(rec["entries"])
        for e in rec["entries"]:
            a = enum_agrees(e, leaders)
            if a is not None:
                checked += 1
                agreed += a
        if out is not None:
            out[f.name] = json.dumps(rec, ensure_ascii=False) + "\n"
    if out is not None:
        held.update(out)
        # Written aside and renamed in: a killed run leaves the last OUT whole.
        part = OUT.with_name(OUT.name + ".part")
        with open(part, "w", encoding="utf-8") as f:
            f.writelines(held[k] for k in sorted(held))
        part.replace(OUT)
        # A --limit run wrote a partial OUT: no cursor, so the next run reads all.
        if limit:
            media_manifest.cursor_path(name, READER).unlink(missing_ok=True)
        else:
            media_manifest.advance(name, READER, mark, version)
    return {"files": len(files), "kept": kept, "withtext": withtext,
            "checked": checked, "agreed": agreed, "unsplit": unsplit,
            "odd": odd, "by_year": by_year, "by_series": by_series}


def report(r):
    print(f"{r['files']} cached post(s) read")
    print(f"{r['kept']} puzzle(s) parsed with a plausible entry count")
    print(f"  {r['withtext']} with clue text, "
          f"{r['kept'] - r['withtext']} number+answer only")
    print(f"{len(r['odd'])} post(s) failed the entry-count check "
          f"(parsed, not emitted)")
    print(f"{len(r['unsplit'])} linked clue(s) the blog does not split "
          f"(no entry emitted for their lights)")
    if r["checked"]:
        pct = 100.0 * r["agreed"] / r["checked"]
        print(f"{r['agreed']}/{r['checked']} entries ({pct:.1f}%) have the "
              f"answer length their own enumeration claims")
    print("\nBY SERIES  (parsed / plausible / with clue text)")
    for s, (n, ok, t) in sorted(r["by_series"].items(), key=lambda kv: -kv[1][0]):
        print(f"  {s:<22} {n:>5} / {ok:>5} / {t:>5}")
    print("\nBY YEAR  (parsed / plausible / with clue text)")
    for y, (n, ok, t) in sorted(r["by_year"].items()):
        print(f"  {y}  {n:>4} / {ok:>4} / {t:>4}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status", action="store_true",
                    help="parse and report coverage without writing the output")
    ap.add_argument("--limit", type=int, help="read only the first N posts")
    ap.add_argument("--show", help="parse one cached post id or slug and print it")
    ap.add_argument("--odd", action="store_true",
                    help="list the posts that failed the entry-count check")
    a = ap.parse_args()

    if a.show:
        for f in POSTS.glob("*.json"):
            post = json.loads(f.read_text(encoding="utf-8"))
            if a.show in (str(post["id"]), post["slug"]):
                print(json.dumps(parse_post(post), ensure_ascii=False, indent=2))
                return 0
        print(f"no cached post {a.show}")
        return 2

    r = run(write=not a.status, limit=a.limit)
    if r is None:
        return 1
    report(r)
    if a.odd:
        print("\nFAILED THE ENTRY-COUNT CHECK")
        for slug, series, n in r["odd"][:80]:
            print(f"  {n:>3}  {series:<22} {slug}")
        print("\nLINKED CLUES LEFT UNSPLIT")
        for slug, series, u in r["unsplit"][:80]:
            where = " ".join(f"{n}{d[0]}" for n, d in u["lights"])
            print(f"  {where:<14} {u['answer']:<26} ({u['enumeration']}) "
                  f"{series:<16} {slug}")
    if not a.status:
        print(f"\nwrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
