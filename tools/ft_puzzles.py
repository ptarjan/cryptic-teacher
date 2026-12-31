#!/usr/bin/env python3
"""File the Financial Times cryptic from fifteensquared's write-ups.

    python3 tools/ft_puzzles.py                  # parse, rebuild, file what is new
    python3 tools/ft_puzzles.py --limit 50       # the newest 50 not yet tried
    python3 tools/ft_puzzles.py --budget-seconds 1800   # start no rebuild after 30 minutes
    python3 tools/ft_puzzles.py --dry-run        # count, write no puzzle

The FT's own site answers a script with a Cloudflare challenge, so the grid is
rebuilt from the clue numbers, the way the Times' is: fifteensquared prints
every FT puzzle's clues, numbers and answers (tools/fetch_fifteensquared.py
caches them), numbering is a function of the black squares, and
tools/times_grids.py's search runs it backwards. What files is held to
tools/file_times_puzzles.py's checks, by its own build().

Three steps, each reading the one before off disk, so a run killed anywhere
resumes: parse the cached posts into parsed.jsonl, rebuild grids into
grids.jsonl (newest first; every attempt logged, so a failure is not ground
again), file each grid into puzzles/.

Every era of the blog's markup is one reader. The post is flattened to lines,
and a light is the run of lines from its number to the next number: its clue
is the line that ends in an enumeration, and its answer the line whose capitals
that enumeration counts, in whichever order the blogger printed them.
"""
import argparse
import collections
import datetime
import functools
import html
import itertools
import json
import re
import sys
import time
from pathlib import Path

import clue_text
import downloads
import fetch_fifteensquared as fsq
import media_manifest
import file_blog_puzzles
import filing
import json_merge
import file_times_puzzles as ftp
import parse_timesforthetimes as tftt
import post_pictures
import puzzle_integrity
import series as series_meta
import times_grids as tg
from fetch_puzzle import puzzle_files, puzzle_path
from puzzle_io import read_puzzle_file
from puzzle_write import write_puzzle_file
from unit_more import backlog_left


SERIES = "ftcryptic"
#: The blog's category, and the label its records carry into times_grids.
CATEGORY = "FT"
CACHE = fsq.CACHE / "ft"
GENERATOR = "tools/ft_puzzles.py"

#: The FT's weekday cryptic runs 15x15 with 26 to 32 lights; a post parsed
#: outside this range lost or invented a light.
PLAUSIBLE = (22, 34)
#: A holiday jumbo runs under the weekday number and title (18,562): more lights than any 15x15 holds.
JUMBO = (tg.MOST_LIGHTS_15 + 1, tg.MOST_LIGHTS_23)
#: The most lights an FT holiday jumbo is known to print at 23x23: the grid 17,286's post pictures. Its own bound,
#: because tg.MOST_LIGHTS_23 also decides which Times Jumbos are 27x27, and those overlap it.
FT_JUMBO_MOST = 72
#: No clue number passes these: a number above is the blogger's prose.
MOST_NUMBER, MOST_NUMBER_JUMBO = 40, 80
SATURDAY = 5

#: Title shapes: "Financial Times 18,489 by XELA", "FT 16,342 / Mudd",
#: "Financial Times 18480 Mudd", "Financial Times by Gozo 13,975". The FT Weekend's Sunday and Jumbo puzzles are
#: their own numbering and sit in their own categories.
NUMBER = re.compile(r"\b(\d{1,2},\d{3}|\d{4,5})\b")
#: A jumbo of the weekday numbering says so: "FT 17,823 Jumbo crossword by Buccaneer".
OTHER_PUZZLE = re.compile(r"\b(?:sunday|(?<!\b\d\d,\d{3} )jumbo|weekend|polymath|genius)\b", re.IGNORECASE)
#: A hyphen between letters is part of the name ("Glow-worm"); any other
#: closes it ("Mudd - Ups and downs", "Sat 27-June-2015"), as does a double space.
#: A comma may stand before the "by" ("16,570, by DOGBERRY.").
SETTER = re.compile(r"\d(?:,(?=\s*by\b))?[\s\-–—:/]*(?:Jumbo crossword\s+)?(?:(?:[Ss]et )?by|from|/|[\-–—:])?\s*"
                    r"([A-Za-z](?:[\w'’. ]|(?<=[A-Za-z])-(?=[A-Za-z]))*?)\s*"
                    r"(?:(?<![A-Za-z])-|-(?![A-Za-z])|[–—:(]|\s{2}|$)")
#: A title naming the setter before the number: "Financial Times by Gozo 13,975".
SETTER_BEFORE = re.compile(r"\bby\s+([A-Za-z](?:[\w'’.]|(?<=[A-Za-z])-(?=[A-Za-z])| (?=[A-Za-z]))*?)\s*$")


def post_number(title):
    m = NUMBER.search(title)
    return int(m.group(1).replace(",", "")) if m else None


def post_setter(title):
    """The setter the title names, in the case the FT prints it: the blog
    capitalises some names (XELA) and not others (Julius)."""
    m = NUMBER.search(title)
    if not m:
        return None
    s = SETTER.match(title, m.end() - 1)
    name = s and s.group(1).strip(" .")
    if not name:
        s = SETTER_BEFORE.search(title[:m.start()])
        name = s and s.group(1).strip(" .")
    if not name or name.lower() in ("by", "prize"):
        return None
    return name.title() if name.isupper() else name


def tidy(ln):
    """tftt.tidy for a fifteensquared FT post: its bloggers' brackets add
    their own words to an elliptical clue ("Having paid, he [he] recovers"),
    so a bracket's words stay as they are, never merged into the clue."""
    return tftt.tidy(ln, link_words=False)


def heading(ln):
    m = clue_text.PLAIN_HEADING.match(ln)
    return m.group(1).lower() if m else None


#: Wordplay, not a clue: a capitalised word of three letters or more, or the
#: blog's working marks. A post that prints its clues without their counts
#: is read by telling the clue from the wordplay row beside it.
WORKING = re.compile(r"\b[A-Z]{3,}\b|[=+*<>\[\]{}]")
MARKS = re.compile(r"[=+*<>\[\]{}]")
#: The blogger's verdict on a clue, never the clue: "Double definition".
VERDICT = re.compile(r"^\W*(?:double|triple|dd\b|cd\b|cryptic|charade|anagram|hidden|"
                     r"reversal|homophone|&\s*lit|see\b|a (?:double|cryptic)|vote\W*$)", re.IGNORECASE)
#: A line that is all answer: capitals, spaces, hyphens, apostrophes.
WHOLE_ANSWER = re.compile(r"[A-Z][A-Z'’\-–\s]*[A-Z]!?")
#: An answer the wordplay ends on: "... + tub (clumsy one) = STUB".
EQUALS_ANSWER = re.compile(r"=\s*([A-Z][A-Z'’\-\s]*[A-Z])(?![a-z])")


def enum_of(printed):
    """The enumeration a printed answer spells: "SEA PERCH" is 3,5."""
    out = ""
    for tok in re.findall(r"[^\s\-–]+|[\-–]+|\s+", printed.strip()):
        if tok[0] in "-–":
            out += "-"
        elif tok.isspace():
            out += ","
        else:
            n = len(re.sub(r"[^A-Za-z]", "", tok))
            out += str(n) if n else ""
    return re.sub(r"^[,\-]+|[,\-]+$", "", re.sub(r"([,\-])[,\-]+", r"\1", out)) or None


def clue_like(ln, strict):
    """Could this line be a clue printed without its count? `strict` also
    turns away a capitalised word, for a line that could be the wordplay."""
    return (bool(re.search(r"[a-z]", ln)) and not VERDICT.match(ln)
            and not (WORKING if strict else MARKS).search(ln))


def head_of(ln, direction, last, bare=False, top=MOST_NUMBER):
    """(lights, rest) when this line opens a new light, else None.

    A light opens on its number, alone or followed by its clue or answer, and
    numbers rise within a direction: a number at or below the last one, or
    above `top`, is the blogger's prose ("1 SEN = 1/100th of a yen"), not a light.
    """
    ln = re.sub(r"^\s*\*+", "", ln)
    if ln.strip() == "0":
        # The paper misprinted the light's number (15393's 20 across): it
        # keeps the 0, which the grid renumbers (times_grids.numbered_by).
        return [(0, direction)], ""
    m = tftt.LINK_HEAD.match(ln)
    if m:
        lights = tftt.link_lights(m, direction)
        rest = tftt.LINK_TAIL.sub("", ln[m.end():]).strip()
        if lights:
            # Only the leader is listed under its heading: "24/29" under DOWN
            # is 29 across as often as down, so a light after the leader with
            # no suffix of its own has no direction (None).
            named = [s for _n, s in tftt.LINK_PART.findall(m.group(3))]
            lights = lights[:1] + [(n, d if s else None)
                                   for (n, d), s in zip(lights[1:], named)]
    else:
        m = tftt.NUMBERED.match(ln)
        if not m:
            return None
        rest = m.group(2).strip()
        way = direction
        suffix = tftt.BARE_SUFFIX.match(rest)
        glued = None if suffix else tftt.glued_suffix(ln)
        if suffix:
            rest, way = "", tftt.DIRECTION_OF[suffix.group(1).lower()]
        elif glued:
            rest, way = glued
        lights = [(int(m.group(1)), way)]
    if not lights or lights[0][0] <= last or lights[0][0] > top:
        return None
    if rest and not (tftt.ENUM.search(rest) or tftt.is_continuation_line(rest)
                     or tftt.answer_line(rest) or (bare and clue_like(rest, False))):
        return None
    return lights, rest


def answer_by_count(lines, enum, clue):
    """The answer a line spells to the count, when nothing marks it as the
    answer: a whole line "Facial" under (6), or "... = STUB" under (4)."""
    counts = [int(n) for n in re.findall(r"\d+", enum)]
    for ln in lines:
        if ln is clue:
            continue
        if re.fullmatch(r"[A-Za-z'’\-–\s]+[.!?]?", ln.strip()):
            words = re.findall(r"[A-Za-z'’]+", ln)
            if (len(words) <= len(counts)
                    and sum(len(re.sub(r"[^A-Za-z]", "", w)) for w in words) == sum(counts)):
                return " ".join(w.upper() for w in words)
        for m in reversed(list(EQUALS_ANSWER.finditer(ln))):
            if tftt.enum_fits(m.group(1), enum):
                return " ".join(m.group(1).split())
    return None


def read_bare(lines):
    """(clue, enumeration, printed answer) for a light whose clue has no count:
    the answer is a line of capitals alone, the clue the line before it, or
    else the line after it when the wordplay follows that. The count is the
    one the answer spells, written onto the clue as the blog would have."""
    for i, ln in enumerate(lines):
        if WHOLE_ANSWER.fullmatch(ln.strip()):
            printed = " ".join(ln.split())
            break
    else:
        return None, None, None
    enum = enum_of(printed)
    clue = None
    if i > 0 and clue_like(lines[i - 1], False):
        clue = lines[i - 1]
    elif i + 2 < len(lines) and clue_like(lines[i + 1], True):
        clue = lines[i + 1]
    if clue and enum:
        clue = f"{clue.strip()} ({enum})"
    return clue, enum, printed


def read_light(lines, bare=False):
    """(clue, enumeration, printed answer) out of one light's lines, the clue
    tidied of the blogger's slashes, asides and stray spaces (tidy)."""
    clue, enum, answer = (read_bare if bare else read_counted)(lines)
    return (tidy(clue) if clue else clue), enum, answer


def read_counted(lines):
    """read_light() for a light whose clue prints its count."""
    clue = enum = None
    for ln in lines:
        e = tftt.ENUM.search(ln)
        if e or tftt.is_continuation_line(ln):
            clue, enum = ln, e and e.group(1).strip()
            break
    if clue is None:
        lines, clue, enum = without_remark(lines)
    answer = None
    for ln in lines:
        if ln is clue:
            continue
        printed = (tftt.answer_by_enum(ln, enum) if enum else None) or tftt.answer_line(ln)
        if printed and (enum is None or tftt.enum_fits(printed, enum)):
            answer = printed
            break
    if answer is None and enum:
        answer = marked_answer(lines, enum, clue)
    if answer is None and enum:
        answer = answer_by_count(lines, enum, clue)
    if answer is None and enum:
        answer = slipped_answer(lines, enum, clue)
    if answer is None and enum:
        answer = wrapped_answer(lines, enum, clue)
    return clue, enum, answer


def without_remark(lines):
    """(lines, clue, enumeration) where the blogger typed on after the count,
    "(7). 'Honk' is slang for smell": the clue is the line next to the answer,
    cut after a count that is the answer's own. (lines, None, None) if none is."""
    for i, ln in enumerate(lines):
        if not WHOLE_ANSWER.fullmatch(ln.strip()):
            continue
        for j in (i + 1, i - 1):
            for m in re.finditer(r"\)", lines[j]) if 0 <= j < len(lines) else ():
                cut = lines[j][:m.end()]
                e = tftt.ENUM.search(cut)
                if e and cut[:e.start()].strip() and tftt.enum_fits(" ".join(ln.split()), e[1].strip()):
                    return [*lines[:j], cut, *lines[j + 1:]], cut, e[1].strip()
        break
    return lines, None, None


def marked_answer(lines, enum, clue):
    """An answer typed with the blog's anagram or homophone mark on it,
    "*SECATEURS" in the answer's cell. Only a line above the clue is read:
    "*USES CRATE" below it is the wordplay's letters, not the answer."""
    for ln in lines:
        if ln is clue:
            return None
        bare = re.sub(r"^\s*[*~]\s*|\s*[*~]\s*$", "", ln)
        if bare != ln and WHOLE_ANSWER.fullmatch(bare) and enum_of(bare) == enum:
            return " ".join(bare.split())
    return None


def slipped_answer(lines, enum, clue):
    """An answer cell with stray punctuation whose letters spell the count.
    Only a line above the clue is read, as in marked_answer."""
    want = sum(int(n) for n in re.findall(r"\d+", enum))
    for ln in lines:
        if ln is clue:
            return None
        ln = ln.strip()
        if clue_text.SLIPPED_ANSWER.fullmatch(ln) and len(re.sub(r"[^A-Z]", "", ln)) == want:
            return " ".join(ln.replace("_", " ").split())
    return None


def wrapped_answer(lines, enum, clue):
    """An answer the blog's table cell wrapped over lines ("TAKE DOWN" over
    "A PEG" under (5,4,1,3)): the first run of consecutive all-capital lines
    that spells the count. A run a letter out is kept as the blog printed it,
    for tools/data/blog_answers.json to correct, where a lone line a letter
    out is refused."""
    want = sum(int(n) for n in re.findall(r"\d+", enum))
    runs, run = [], []
    for ln in lines:
        if ln is not clue and WHOLE_ANSWER.fullmatch(ln.strip()):
            run.append(" ".join(ln.split()))
        else:
            runs.append(run)
            run = []
    runs.append(run)
    for slip in (0, 1):
        for run in runs:
            printed = " ".join(run)
            if len(run) > 1 and abs(len(re.sub(r"[^A-Z]", "", printed)) - want) == slip:
                return printed
    return None


#: An answer of three letters or more, a dash and then its parse in words.
MISCOUNTED = re.compile(r"[A-Z][A-Z'’\- ]+[A-Z] [–—] (?=[a-z])")


def complete(lines, bare=False):
    """Has this light its clue and its answer? A "See N" has no answer. One
    answered with a word the clue does not count (18448's 1 down, "(8)" over
    STEEPLE; 17286's "(2,4,5)" over "IN THE EVENT – anagram") has all the post gives it."""
    clue, enum, answer = read_light(lines, bare)
    if not clue:
        return False
    return (answer is not None or bool(tftt.is_continuation_line(clue))
            or bool(enum) and any(tftt.ENUM.search(a) and (WHOLE_ANSWER.fullmatch(b.strip()) or MISCOUNTED.match(b))
                                  for a, b in itertools.pairwise(lines)))


#: A clue's count on a line of its own, "(3- 7)".
COUNT_ALONE = re.compile(r"\(\s*\d{1,2}(?:[,\-–\s]+\d{1,2})*\s*\)")
#: A number typed onto its clue, "17Craftsman employed".
GLUED_NUMBER = re.compile(r"\d{1,2}[A-Z‘“'\"][^()]*[a-z]")


#: A count ending its line with a dot typed for a comma, "(3.4)".
DOTTED_COUNT = re.compile(r"(?<=[a-z?!.’'”\"] )\(\d{1,2}(?:[,\-–]\d{1,2})*\.\d{1,2}(?:[.,\-–]\d{1,2})*\)$")


def rejoined(lines):
    """`lines` with a count printed on its own line put back on the clue
    above it (18313's "Unfortunate wordplay for traders?"), and a dotted
    count given its commas (15350's 4 down)."""
    out = []
    for ln in lines:
        ln = DOTTED_COUNT.sub(lambda m: m[0].replace(".", ","), ln.rstrip())
        if (out and COUNT_ALONE.fullmatch(ln.strip()) and re.match(r"\d", out[-1])
                and re.search(r"[a-z]", out[-1]) and not tftt.ENUM.search(out[-1])):
            out[-1] = f"{out[-1]} {ln.strip()}"
        else:
            out.append(ln)
    return out


def unglued(ln, last, top):
    """`ln` with its light's number parted from the number its clue opens on,
    in a post that types the two together ("1915 equals 500 plus 4 (7)" after
    17 down is 19's), or as it is when no one parting follows `last`."""
    m = re.match(r"(\d{3,4})(?=\s)", ln)
    cuts = [k for k in (1, 2) if last < int(m[1][:k]) <= top and m[1][k] != "0"] if m and tftt.ENUM.search(ln) else []
    return f"{ln[:cuts[0]]} {ln[cuts[0]:]}" if len(cuts) == 1 else ln


def numbered_later(number, lines, direction, last, bare, top):
    """Does a lower number still to come, alone in its cell, show that a line
    opening on `number` is prose ("12 MIDNIGHT + MASS" with 4 down below it)?"""
    for ln in lines:
        if heading(ln):
            return False
        head = head_of(ln, direction, last, bare, top)
        if head and not head[1] and head[0][0][0]:
            return head[0][0][0] <= number
    return False


#: A light the blogger gives above the headings, having left it out of the
#: list: "10 Endlessly in quest ... animal Answer: SEA URCHIN", or in quotes
#: “23 Completely unknown associate (4)”. ALLY.
STRANDED = re.compile(r"(?:^|[“\"‘])(\d{1,2})[.\s]\s*([A-Z][^()]*?[a-z?!.]\s*(?:\(\d[^()]*\))?)"
                      r"[”\"’.\s]*(Answer:)?\s*([A-Z][A-Z'’\- ]*[A-Z])(?![A-Za-z])")


def stranded(lines, had, top):
    """The numbered clues with answers among `lines`, those above the first
    heading, as linked groups of one light: nothing says its direction, so
    the grid does. Not one whose answer is in `had`."""
    out = []
    for ln in lines:
        m = STRANDED.search(ln)
        if not m or int(m[1]) > top:
            continue
        clue, printed = m[2].strip(), m[4].strip()
        letters, enum = re.sub(r"[^A-Z]", "", printed), tftt.ENUM.search(clue)
        if letters in had or not (tftt.enum_fits(printed, enum[1]) if enum else m[3]):
            continue
        count = enum[1].strip() if enum else enum_of(printed)
        out.append({"lights": [[int(m[1]), None]], "answer": letters, "answer_printed": printed,
                    "clue": tidy(clue if enum else f"{clue} ({count})"), "enumeration": count})
    return out


def linked_slip(lines, enum):
    """A linked answer the blogger typed a letter out, alone on the line
    above its clue: kept as printed for tools/data/blog_answers.json to
    correct, as wrapped_answer keeps one."""
    want = sum(int(n) for n in re.findall(r"\d+", enum))
    for ln in lines:
        if tftt.ENUM.search(ln):
            return None
        if WHOLE_ANSWER.fullmatch(ln.strip()) and abs(len(re.sub(r"[^A-Z]", "", ln)) - want) == 1:
            return " ".join(ln.split())
    return None


def headed_by_pointer(entries, unsplit, pointers):
    """Give a linked answer its leader back where the blogger headed it with
    its second light: "10 BREATH YOU TAKE (6,3,4)" under DOWN, no 8 down, and
    "10 See 8 Down" under ACROSS is 8 down and 10 across."""
    lights = {(e["number"], e["direction"]) for e in entries} | {tuple(x) for g in unsplit for x in g["lights"]}
    for (n, d), clue in pointers:
        m = re.match(r"\W*See\s+(\d+)\s*(across|down)\b", clue, re.IGNORECASE)
        leader = m and (int(m[1]), m[2].lower())
        if not leader or leader in lights or leader[1] == d:
            continue
        for e in [e for e in entries if (e["number"], e["direction"]) == (n, leader[1])]:
            if len(re.findall(r"\d+", e["enumeration"] or "")) > 1 and e["answer"]:
                entries.remove(e)
                unsplit.append({"lights": [list(leader), [n, d]], "answer": e["answer"], "answer_printed": None,
                                "clue": e["clue"], "enumeration": e["enumeration"]})


def clued(entries):
    return sum(bool(e.get("clue")) for e in entries)


#: A table post that shows each clue only as its answer's hover text,
#: '<span title="Shrink's terms of employment (8)"><strong>CONTRACT', beside
#: a "vote" link: the title is the clue, and becomes a line of its own after
#: what the span wraps (the light's number).
TITLED_CLUE = re.compile(r'<span\s+title="([^"<>]*\(\s*\d[^"<>]*\))"\s*>(.*?)</span>',
                         re.IGNORECASE | re.DOTALL)


def parse_entries(rendered):
    """(entries, unsplit) in the times_grids record shape. A post that prints
    its clues without their counts is read again for that layout, and that
    reading kept when it finds more clues. One with more lights than a 15x15
    holds is a jumbo, read again for its higher numbers."""
    rendered = TITLED_CLUE.sub(lambda m: f"{m.group(2)}<br />{m.group(1)}<br />", rendered)
    got = read_counts(rendered)
    if light_count({"entries": got[0], "unsplit": got[1]}) >= JUMBO[0]:
        return read_counts(rendered, MOST_NUMBER_JUMBO)
    return got


#: One answer broken over two lines inside its own bold, "HERE AND<br />THERE".
BROKEN_ANSWER = re.compile(r"(<(strong|b)>[A-Z][A-Z'’\- ]*)<br\s*/?>\s*([A-Z][A-Z'’\- ]*</\2>)")


def read_counts(rendered, top=MOST_NUMBER):
    """parse_entries() for clue numbers up to `top`. With no count to say how
    long an answer is, its bold does (BROKEN_ANSWER)."""
    got = read_entries(rendered, top=top)
    if clued(got[0]) < 0.9 * len(got[0]) or not got[0]:
        bare = read_entries(BROKEN_ANSWER.sub(r"\1 \3", rendered), bare=True, top=top)
        if clued(bare[0]) > clued(got[0]):
            return bare
    return got


def heading_answers(ln, lines, after, last, bare=False):
    """Is this "DOWN" or "ACROSS" the open light's answer, not a section's
    heading? It is when that light (`lines`) still wants an answer of that
    length and `after`, the next line, does not start the numbering again
    at or below `last`, the open light's number."""
    word = ln.strip()
    if word not in ("ACROSS", "DOWN") or complete(lines, bare):
        return False
    clue, enum, _ = read_light(lines, bare)
    if lines and not (clue and enum == str(len(word))):
        return False
    opens = head_of(after, heading(word), 0, bare)
    return clue_text.heading_word_answers(word, None, opens[0][0][0] if opens else None, last)


def read_entries(rendered, bare=False, top=MOST_NUMBER):
    direction, last, alone = None, 0, False
    segments = []
    lines_ = rejoined([ln for ln in tftt.lines(rendered) if ln])
    above = list(itertools.takewhile(lambda ln: not heading(ln), lines_))
    glues = sum(bool(GLUED_NUMBER.match(ln)) for ln in lines_) >= PLAUSIBLE[0] // 2
    for i, ln in enumerate(lines_):
        after = lines_[i + 1] if i + 1 < len(lines_) else ""
        way = heading(ln)
        if way and not (segments and heading_answers(ln, segments[-1][1], after, last, bare)):
            direction, last = way, 0
            continue
        if direction is None:
            continue
        if glues:
            ln = unglued(ln, last, top)
        head = head_of(ln, direction, last, bare, top)
        # A clue can open with a number, "16 9 church in Leicester", so a
        # number with text after it only opens a light once the one before it
        # has its clue and its answer. A bare number cell always does, but for
        # a misprinted 0.
        if head and (head[1] or not head[0][0][0]) and segments and not complete(segments[-1][1], bare):
            head = None
        if head and head[1] and alone and numbered_later(head[0][0][0], lines_[i + 1:], direction, last, bare, top):
            head = None
        if head:
            lights, rest = head
            last, alone = max(last, lights[0][0]), not rest
            segments.append((lights, [rest] if rest else []))
        elif segments:
            segments[-1][1].append(ln)
    entries, unsplit, pointers = [], [], []
    for lights, lines in segments:
        clue, enum, printed = read_light(lines, bare)
        if printed is None and len(lights) > 1 and enum:
            printed = linked_slip(lines, enum)
        if printed is None and clue and len(lights) == 1 and tftt.is_continuation_line(clue):
            pointers.append((lights[0], clue))
        if printed is None:
            # A clue the blogger left unanswered (an empty answer cell) is
            # still a light: it stays, blank, or the grid loses its number.
            if not (len(lights) == 1 and enum and not tftt.is_continuation_line(clue)):
                continue
            printed = ""
        if len(lights) == 1:
            pieces = [(lights[0], re.sub(r"[^A-Z]", "", printed))]
        elif any(d is None for _n, d in lights) or len(tftt.answer_words(printed)) < len(lights):
            # The grid settles a direction the post leaves unsaid, and where
            # a word runs on from one light into the next ("18, 23" PUTRID).
            pieces = None
        else:
            pieces = tftt.link_pieces(lights, printed, enum)
        if pieces is None:
            unsplit.append({"lights": [list(x) for x in lights],
                            "answer": re.sub(r"[^A-Z]", "", printed), "answer_printed": printed, "clue": clue,
                            "enumeration": enum})
            continue
        leader = pieces[0][0][0]
        for i, ((n, d), letters) in enumerate(pieces):
            entries.append({
                "number": n, "direction": d, "answer": letters,
                "clue": clue if i == 0 else f"See {leader}",
                "enumeration": enum if i == 0 else None,
            })
    tftt.one_entry_per_light(entries)
    tftt.trim_continuations(entries)
    headed_by_pointer(entries, unsplit, pointers)
    by_letter = lettered(above)
    entries += by_letter[0]
    unsplit += by_letter[1]
    unsplit += stranded(above, {x["answer"] for x in [*entries, *unsplit]}, top) if entries else []
    return entries, unsplit


#: An alphabetical clue, "A Bandmaster Louis as TV quiz host (9,9)", and the lights that head the answer under it,
#: "1a,1d ALEXANDER ARMSTRONG – ...".
LETTERED_CLUE = re.compile(r"([A-Z])\s+(\S.*)")
LETTERED_LIGHTS = re.compile(r"((?:\d{1,2}[ad]\s*,\s*)*\d{1,2}[ad])\s+(?=[A-Z])")


def lettered(lines):
    """(entries, unsplit) of the clues an alphabetical puzzle prints by letter alone, one for each of A to Z in
    order, whose lights only the blogger's answers name (ftcryptic-17286); none of them unless all 26 are there.
    Each clue keeps its letter as its label, "(A) " (clue_text.LETTER_LABEL)."""
    entries, unsplit, want = [], [], ord("A")
    for ln, under in itertools.pairwise(lines):
        clue, heads, enum = LETTERED_CLUE.fullmatch(ln.strip()), LETTERED_LIGHTS.match(under), tftt.ENUM.search(ln)
        if not (clue and heads and enum and ord(clue[1]) == want):
            continue
        count = enum[1].strip()
        printed = tftt.answer_by_enum(under[heads.end():], count)
        if not printed:
            return [], []
        lights = [(int(n), tftt.DIRECTION_OF[d]) for n, d in re.findall(r"(\d+)([ad])", heads[1])]
        text = f"({clue[1]}) {tidy(clue[2])}"
        pieces = tftt.link_pieces(lights, printed, count) if len(lights) > 1 else [(lights[0], printed)]
        if pieces is None:
            unsplit.append({"lights": [list(x) for x in lights], "answer": re.sub(r"[^A-Z]", "", printed),
                            "answer_printed": printed, "clue": text, "enumeration": count})
        for i, ((n, d), letters) in enumerate(pieces or ()):
            # The leader's direction is said: 1 across runs on into 1 down.
            entries.append({"number": n, "direction": d, "answer": re.sub(r"[^A-Z]", "", letters),
                            "clue": text if i == 0 else f"See {lights[0][0]} {lights[0][1]}",
                            "enumeration": count if i == 0 else None})
        want += 1
    return (entries, unsplit) if want > ord("Z") else ([], [])


light_count = tg.light_count


def plausible(rec):
    """Has this record the lights of a weekday grid, or of a holiday jumbo?"""
    jumbo = (JUMBO[0], FT_JUMBO_MOST) if rec["series"] == CATEGORY else JUMBO
    return any(lo <= light_count(rec) <= hi for lo, hi in (PLAUSIBLE, jumbo))


def parse_post(post, category_id):
    """One cached post to its record, or None if it is not a weekday FT."""
    if category_id not in post.get("categories", []):
        return None
    title = html.unescape(post.get("title", {}).get("rendered", ""))
    if OTHER_PUZZLE.search(title):
        return None
    entries, unsplit = parse_entries(post["content"]["rendered"])
    rec = {
        # Qualified, so nothing the Times keys by its blog's post ids (its
        # settled answers, its misspellings) can land on an FT post.
        "post_id": f"fifteensquared-{post['id']}",
        "date": post["date"][:10], "slug": post.get("slug", ""),
        "link": post.get("link"), "series": CATEGORY,
        "number": post_number(title), "title": title,
        "setter": post_setter(title), "entries": entries,
    }
    if unsplit:
        rec["unsplit"] = unsplit
    if any(clue_text.LETTER_LABEL.match(e["clue"] or "") for e in [*entries, *unsplit]):
        rec["cluesUnplaced"] = True  # the paper printed those clues by letter, with no light
    if pictures := post_pictures.urls(post["content"]["rendered"]):
        rec["pictures"] = pictures
    return rec


# ------------------------------------------------------------------ parse

#: Each post's parse_post, kept so a run opens only the posts added since the
#: last (media_manifest.parse_new).
READ = CACHE / "posts_read.jsonl"


def parse(write=True):
    """Every cached FT post to parsed.jsonl. Returns (records, implausible).

    The posts are the category's rows in the SSD posts manifest
    (tools/media_manifest.py), never a listing of the media disk, and only
    those added since the last run that wrote are opened: the rest come from
    READ, until this parser changes."""
    cat = fsq.cached_categories()[CATEGORY]
    version = media_manifest.source_version("ft_puzzles.py", "parse_timesforthetimes.py", "groups.py", "file_blog_puzzles.py", "clue_text.py", "post_pictures.py", extra=str(cat).encode())
    every, save = media_manifest.parse_new(
        fsq.POSTS, f"{CATEGORY.lower()}_puzzles", version, lambda post: parse_post(post, cat), READ,
        want=lambda row: cat in row["categories"])
    recs, odd = [], []
    for rec in every:
        if rec is None:
            continue
        (recs if plausible(rec) else odd).append(rec)
    if write:
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = CACHE / "parsed.tmp"
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs),
                       encoding="utf-8")
        tmp.replace(CACHE / "parsed.jsonl")
        save()
    return recs, odd


# ------------------------------------------------------------------ grids

def grids(limit=None, max_nodes=tg.DEFAULT_MAX_NODES, budget_seconds=None):
    return tg.run(limit, CATEGORY, max_nodes=max_nodes, where=CACHE, budget_seconds=budget_seconds,
                  solver=post_pictures.solve)


# ------------------------------------------------------------------ file

#: The first year the FT gave Christmas Day a number of its own: fifteensquared blogged 17929, 17930 and 17931 on
#: 24, 25 and 26 December 2024, and 18248 to 18250 and 18567 to 18568 likewise in 2025 and 2026.
CHRISTMAS_FROM = 2024


def printing_day(day):
    """Does the FT date a crossword on `day`? Monday to Saturday, and on
    Christmas Day from CHRISTMAS_FROM on."""
    return day.weekday() != ftp.SUNDAY and ((day.month, day.day) != (12, 25) or day.year >= CHRISTMAS_FROM)


def last_printing_day(day):
    while not printing_day(day):
        day -= ftp.DAY
    return day


def print_dates(recs):
    """{number: date or None}.

    A puzzle is blogged on the day it is printed or later, never earlier, so
    one blogged no earlier than the number after it was blogged late -- the
    Saturday prize, after entries close -- and was printed the printing day
    before that number's post. Every other puzzle's date is its post's.

    The numbering is not one number per printing day for good (a week can
    carry an extra one), so nothing is counted across more than one step.
    A date that does not rise strictly between its neighbours' is dropped
    and refitted: each run of dropped numbers takes the printing days between
    its dated neighbours nearest its own posts, rising with the numbers, none
    after its own post (file_blog_puzzles.fit_undated). Some are a few days
    out, and one no day fits has none."""
    posted = {}
    for r in recs:
        if r.get("number"):
            day = last_printing_day(datetime.date.fromisoformat(r["date"]))
            posted[r["number"]] = min(day, posted.get(r["number"], day))
    guess = {}
    for n, day in posted.items():
        after = posted.get(n + 1)
        guess[n] = (last_printing_day(after - ftp.DAY)
                    if after is not None and day >= after else day)
    order = sorted(guess)
    dates, last = {}, None
    for i, n in enumerate(order):
        nxt = guess[order[i + 1]] if i + 1 < len(order) else None
        day = guess[n]
        ok = (last is None or day > last) and (nxt is None or day < nxt)
        dates[n] = day if ok else None
        last = day if ok else last
    return file_blog_puzzles.fit_undated(dates, guess, posted, printing_day)


def is_jumbo(rec):
    return light_count(rec) >= JUMBO[0]


def jumbo_dates(jumbos, dates):
    """{number: date or None} of holiday jumbos, `dates` being the ordinary
    puzzles'. A jumbo is an extra in the weekend paper, numbered just before
    that Saturday's prize (17,505, printed Saturday 26 August 2023 with
    17,506), so it has the prize's date and none of its own in the sequence:
    fitted there it would push its neighbours off their days."""
    out = {}
    for r in jumbos:
        prize = dates.get(r["number"] + 1)
        out[r["number"]] = prize if prize and prize.weekday() == SATURDAY else None
    return out


#: The dates of ft_pdf_puzzles' index, tracked for the runs that hold no index: CI's (ft-chain.yml), without which a
#: puzzle the FT's page dated would be moved back to the blog's fit. The home server's ft-pdf unit writes it.
LISTED = Path(__file__).resolve().parent / "data" / "ft_listing_dates.json"


def listed_dates():
    """{number: date} of the index where it is held, else LISTED's."""
    path = media_manifest.ssd_file(downloads.FT_PDF / "index.json", "ft-pdf-index.json", move=False)
    if path.exists():
        return {int(n): v["date"] for n, v in json.loads(path.read_text())["puzzles"].items() if v.get("date")}
    return {int(n): day for n, day in json.loads(LISTED.read_text()).items()} if LISTED.exists() else {}


def export_dates():
    """LISTED written from the index held here."""
    listed = listed_dates()
    text = "{\n" + ",\n".join(f' "{n}": "{listed[n]}"' for n in sorted(listed)) + "\n}\n"
    if not LISTED.exists() or LISTED.read_text() != text:
        json_merge.write_atomic(LISTED, text)
    print(f"{len(listed)} dates of the FT's own page in {LISTED.name}")


def seed_filed(recs):
    """With no grids yet (a run that begins with the posts alone), a row for each post whose puzzle is filed, so only
    the others are searched. The row names no grid: file() reads one only for a puzzle not yet filed."""
    out = CACHE / "grids.jsonl"
    if out.exists():
        return
    rows = [{"post_id": r["post_id"], "series": r["series"], "number": r["number"], "date": r["date"], "grid": [], "how": "filed"}
            for r in recs if r.get("number") and puzzle_path(SERIES, r["number"]).exists()]
    json_merge.write_atomic(out, "".join(json.dumps(r) + "\n" for r in rows))
    print(f"no grids held: {len(rows)} post(s) taken as solved, their puzzles being filed")


def listing_dates(fitted):
    """{number: date} the FT's own crossword page gave (ft_pdf_puzzles' index),
    where it differs from the blog fit in `fitted` and is a printing day.
    The page is the paper's own record; the blog fit puts a Saturday prize on
    the Monday it was written up, which pushes the next numbers a day late.
    A listing that repeats a day (two numbers, one date) is not trusted."""
    listed = listed_dates()
    days = collections.Counter(listed.values())
    out = {}
    for n, day in fitted.items():
        got = listed.get(n)
        if got and days[got] == 1 and got != (day and day.isoformat()):
            when = datetime.date.fromisoformat(got)
            if printing_day(when):
                out[n] = when
    return out


def held_by_content(series=SERIES):
    """content_hash -> id of every puzzle of `series` on disk. The FT reprints
    an old puzzle under a new number, and the blog writes the reprint up as if
    it were new; puzzle_integrity calls the second copy a DUPLICATE."""
    prefix = puzzle_path(series, 0).name.rsplit("-", 1)[0] + "-"
    held = {}
    for path in puzzle_files():
        if path.name.startswith(prefix):
            p = read_puzzle_file(path)
            held.setdefault(puzzle_integrity.content_hash(p), p["id"])
    return held


def filed_without_post(posted, series=SERIES):
    """A record per puzzle on disk whose number no post in `posted` carries,
    dated by its file. A post the parser no longer keeps (its entries now
    outside PLAUSIBLE) leaves its filed puzzle a hole in print_dates; without
    the file's own date as an anchor its neighbours were refitted onto the
    same day."""
    seen = {r["number"] for r in posted}
    prefix = puzzle_path(series, 0).name.rsplit("-", 1)[0] + "-"
    out = []
    for path in puzzle_files():
        if path.name.startswith(prefix):
            p = read_puzzle_file(path)
            if p.get("number") and p["number"] not in seen:
                out.append({"number": p["number"],
                            "date": series_meta.puzzle_day(p).isoformat()})
    return out


def file(write=True, limit=None):
    """File every grid row not yet in puzzles/, newest first; (filed, skipped)."""
    recs = {r["post_id"]: r for r in map(json.loads, (CACHE / "parsed.jsonl").open(encoding="utf-8"))}
    rows = [json.loads(line) for line in (CACHE / "grids.jsonl").open(encoding="utf-8")]
    rows.sort(key=lambda r: (r["date"], r["post_id"]), reverse=True)
    fits = ftp.sequence_window([r for r in recs.values() if r.get("number")])
    # A title typed with a slip ("15,526" over 18,526, the 2017 puzzle's number)
    # sits out of the sequence at its date: it takes the one number a slip away
    # that fits, as the other blogs' filers do (file_blog_puzzles.retyped).
    taken = {r["number"] for r in recs.values() if r.get("number") and fits(r["date"], r["number"])}
    renumbered = {}
    for r in sorted(recs.values(), key=lambda r: (r["date"], r["post_id"])):
        if r.get("number") and not fits(r["date"], r["number"]):
            n = file_blog_puzzles.retyped(r, fits, taken)
            if n:
                renumbered[r["post_id"]] = n
                taken.add(n)
    recs = {k: dict(r, number=renumbered.get(k, r.get("number"))) for k, r in recs.items()}
    rows = [dict(r, number=renumbered.get(r["post_id"], r.get("number"))) for r in rows]
    posted = [r for r in recs.values()
              if r.get("number") and fits(r["date"], r["number"])]
    jumbos = [r for r in posted if is_jumbo(r)]
    dates = print_dates([r for r in posted if not is_jumbo(r)] + filed_without_post(posted))
    dates.update(listing_dates(dates))
    dates.update(jumbo_dates(jumbos, dates))
    claims =collections.Counter(r["number"] for r in recs.values() if r.get("number"))
    skipped, filed = collections.Counter(), []
    on_disk = functools.cache(held_by_content)  # read only once a puzzle is built, which most nights none is
    # Filed puzzles go first, so a redate that moves a run of them is settled
    # before a new puzzle is checked against its neighbours' dates.
    rows.sort(key=lambda r: not (r.get("number") and puzzle_path(SERIES, r["number"]).exists()))
    pending = []

    def flush_redates():
        """Write the queued redates. Each is checked against its neighbours as
        they stand, so a run moving earlier only passes lowest number first
        and one moving later highest first: try again until none moves, and
        skip (and say why) the ones that never do."""
        todo = list(pending)
        pending.clear()
        while todo:
            stuck = []
            for number, held, fix in todo:
                try:
                    write_puzzle_file(puzzle_path(SERIES, number), {**held, **fix})
                except ValueError as e:     # puzzle_integrity.RefusedWrite
                    stuck.append((number, held, fix, e))
            if len(stuck) == len(todo):
                for number, _, _, e in stuck:
                    skipped[f"redate refused: {str(e).split(': ', 1)[-1][:120]}"] += 1
                    print(f"ft_puzzles: ftcryptic-{number} left as filed: {e}", file=sys.stderr)
                return
            todo = [(n, h, f) for n, h, f, _ in stuck]

    for row in rows:
        if pending and not (row.get("number") and puzzle_path(SERIES, row["number"]).exists()):
            flush_redates()
        number = row.get("number")
        if not number:
            skipped["no puzzle number"] += 1
        elif not fits(row["date"], number):
            skipped["number out of sequence"] += 1
        elif claims[number] > 1:
            skipped["number claimed twice"] += 1
        elif puzzle_path(SERIES, number).exists():
            skipped["already filed"] += 1
            # Only a file this tool wrote is rewritten, and only its date and
            # its tidied clues: the date is fitted to every post, and a post
            # arriving later can move it. A file from the FT's PDF is dated
            # by the FT's own crossword page, which no post fit overrides.
            held = read_puzzle_file(puzzle_path(SERIES, number))
            if (held.get("source") or {}).get("acquiredBy") != GENERATOR:
                continue
            fix = {}
            day = dates.get(number)
            if day and series_meta.puzzle_day(held) != day:
                skipped["already filed, redated"] += 1
                fix["date"] = day.isoformat()
            # What a parser fix tidies out of the clues reaches the files
            # written before it (file_blog_puzzles.retext).
            tidied, n = file_blog_puzzles.retext(held, tidy)
            if n:
                skipped["already filed, clues tidied"] += 1
                fix["entries"] = tidied["entries"]
            if fix and write:
                pending.append((number, held, fix))
        elif limit is not None and len(filed) >= limit:
            skipped["past --limit"] += 1
        else:
            puzzle, why = ftp.build(recs[row["post_id"]], row, SERIES, dates.get(number))
            if why:
                skipped[why] += 1
                continue
            if refused := filing.place(puzzle, puzzle_path(SERIES, number), GENERATOR, held=on_disk, write=write):
                skipped[filing.reason(refused, 120)] += 1
                continue
            filed.append(puzzle["id"])
    flush_redates()
    return filed, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, help="rebuild and file at most N puzzles")
    ap.add_argument("--dry-run", action="store_true", help="file nothing")
    ap.add_argument("--max-nodes", type=int, default=tg.DEFAULT_MAX_NODES)
    ap.add_argument("--budget-seconds", type=float, help="start no rebuild once this many seconds have passed")
    ap.add_argument("--export-dates", action="store_true", help="only write the FT's own dates to tools/data")
    a = ap.parse_args(argv)
    if a.export_dates:
        export_dates()
        return 0
    # The budget runs from here, so the parse is spent out of it too.
    start = time.monotonic()
    recs, odd = parse()
    jumbos = sum(map(is_jumbo, recs))
    print(f"parsed {len(recs)} FT post(s), {jumbos} of them jumbos; {len(odd)} more with an implausible light count "
          f"in {time.monotonic() - start:.0f}s")
    if not a.dry_run:
        seed_filed(recs)
    budget = (None if a.budget_seconds is None
              else max(0.0, a.budget_seconds - (time.monotonic() - start)))
    r = grids(a.limit, a.max_nodes, budget)
    if r:
        tg.report(r)
        if r["left"] and not a.dry_run:
            backlog_left()
    filed, skipped = file(write=not a.dry_run, limit=a.limit)
    print(f"{'would file' if a.dry_run else 'filed'} {len(filed)}: {' '.join(filed[:20])}"
          + (" ..." if len(filed) > 20 else ""))
    for why, n in skipped.most_common():
        print(f"  skipped {n}: {why}")
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(downloads.deferrable(main))
