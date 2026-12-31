#!/usr/bin/env python3
"""File the Genius puzzles whose clues only a fifteensquared post prints.

    python3 tools/genius_posts.py [--dry-run] [--numbers A-B]

The Guardian never moved some Genius puzzles (No 118 on, 2013-15) to its present site, so
tools/genius_puzzles.py has no page of theirs. A post usually gives answers alone, but these
posts quote every clue with its count. Each blogger lays a post out differently, so each was read once,
into tools/data/genius_posts.json:

  {number: {"setter", "date", "post": the post's id, "preamble"?, "grid": rows,
            "held"?: why it does not file, "countsFrom"?: "article", "ops"?: [...],
            "clues": [{"lights", "clue", "count", "entries", "from"?, "overwritten"?}]}}

`entries` is what the grid takes, a word per light; `from` the answer of a light whose entry is
another word, made of it by one of `ops` (a substitution unless the read says otherwise; a whole
other word where the instructions say so). `count` is as printed, so it counts `from` where there is
one. `overwritten` names the lights whose numbers the clue refers to and the blogger wrote as
"[ANSWER]": `clue` holds the number, and the post must print the clue with that light's answer
there. `clue` is null where the setter left the light unclued, `count` null where the post
left the count out. `grid` is the one the numbers, lengths and entries make (reconstruct_grid).

Nothing here is taken on the reader's word: a puzzle files only when the cached post prints every
clue and the preamble letter for letter (post_prints) and the numbers and entries make that one grid
and no other. No 144 (`countsFrom`) still has its Guardian page, which prints the grid and a bare
count per light: there the post need print the clues' words alone, and the counts and grid must be the page's.
A blogger's own marks (MARKS) are taken out of both sides first.

A post that quotes the special instructions gives the puzzle its `preamble`; one that only
paraphrases them takes its row of tools/data/preambles.json (a `preambleReport` and its grants,
tools/file_preambles.py), or else is left `awaitsPreamble`.
"""
import argparse
import datetime
import html
import json
import re
import sys
from pathlib import Path

import file_blog_puzzles
import preamble_rows
import clue_text
import filing
import genius_puzzles as gp
import puzzle_integrity
import reconstruct_grid as rg
from fetch_puzzle import puzzle_path
from source_rows import source_clue

GENERATOR = "tools/genius_posts.py"
READS = Path(__file__).resolve().parent / "data" / "genius_posts.json"
#: What a blogger drew into the clues of one number: No 118's slashes part each clue's definitions.
MARKS = {118: "/"}
#: The blog software's quotes set the wrong way round inside a word ("Iron”s", "Muse‘s").
BAD_APOSTROPHE = re.compile(r"(?<=[A-Za-z])[”“‘](?=[a-z]{1,2}\b)")


def reads():
    return {int(n): r for n, r in json.loads(READS.read_text(encoding="utf-8")).items()}


def plain(text, number):
    """`text` with its tags, the blogger's MARKS and its line breaks gone."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    for mark in MARKS.get(number, ""):
        text = text.replace(mark, "")
    text = BAD_APOSTROPHE.sub("’", text.replace("\u00a0", " "))
    return re.sub(r"\s+(?=[,.:;?!])", "", re.sub(r"\s+", " ", text)).strip()


def post_prints(number, read, rendered):
    """The clues, and the preamble, `read` says the post prints and it does not."""
    # A tag inside a word parts nothing ("desc<b>ribe</b>"), so words are compared unspaced, whatever the quotes.
    solid = lambda t: re.sub(r"\s+", "", re.sub("[‘’“”\"]", "'", plain(t, number)))
    page = solid(rendered)
    said = [(as_posted(read, c), None if read.get("countsFrom") else c["count"]) for c in read["clues"] if c["clue"]]
    said += [(read["preamble"], None)] if read.get("preamble") else []
    # The count's closing bracket is left off: No 123 prints "The foreign beast of burden (3,1".
    return [t for t, count in said if solid(t) + (f"({count}" if count else "") not in page]


def light(name):
    number, direction = name.split("-")
    return int(number), direction


def answers(read):
    """{light: the word its clue gives}: `from` where the grid takes another."""
    return {l: (c.get("from") or {}).get(l, w) for c in read["clues"] for l, w in zip(c["lights"], c["entries"])}


def as_posted(read, clue):
    """A read clue's words as the post prints them: each `overwritten` light's number
    as that light's answer in brackets."""
    text, words = clue["clue"], answers(read)
    for name in clue.get("overwritten") or []:
        text, n = re.subn(rf"\b{light(name)[0]}\b", f"[{words[name]}]", text)
        if n != 1:
            raise ValueError(f"{name}: the clue names it {n} times")
    return text


def only_grid(read):
    """The one grid the read's numbers, lengths and entries make, or None."""
    lights = sorted((light(l)[1], light(l)[0], w) for c in read["clues"] for l, w in zip(c["lights"], c["entries"]))
    grid, _why = rg.unique_grid([(n, d, len(w)) for d, n, w in lights], cols=15, rows=15,
                                words=[w for _, _, w in lights], min_light=3)
    return grid


def unlike_page(number, read):
    """Why `read`'s grid or counts are not those of the Guardian's page, or None."""
    page = gp.read_article(number)
    if page["grid"] != read["grid"]:
        return "the grid is not the article's"
    printed = {c["lights"][0]: c["enumeration"] for c in page["clues"]}
    if printed != {light(c["lights"][0]): c["count"] for c in read["clues"]}:
        return "the counts are not the article's"


def build(number, read, post):
    """(puzzle, None) or (None, why not)."""
    unsaid = post_prints(number, read, post["content"]["rendered"])
    if unsaid:
        return None, f"the post does not print {unsaid[:2]}"
    if read.get("countsFrom"):
        why = unlike_page(number, read)
        if why:
            return None, why
    elif only_grid(read) != read["grid"]:
        return None, "the numbers and entries do not make this grid alone"
    entries, recounted = [], []
    for c in read["clues"]:
        lead, way = light(c["lights"][0])
        count = c["count"] or str(sum(map(len, c["entries"])))
        # A count of the answers, not of the words entered in their place: the
        # puzzle is built on the entries' lengths and takes the printed count back.
        lengths = [len(w) for w in c["entries"]]
        if c.get("from") and [len((c["from"]).get(l, w)) for l, w in zip(c["lights"], c["entries"])] != lengths:
            if clue_text.count_total(count) != sum(len(c["from"].get(l, w)) for l, w in zip(c["lights"], c["entries"])):
                return None, f"{c['lights'][0]}: the count is not its answer's length"
            recounted.append((c["lights"], count))
            count = ",".join(map(str, lengths))
        for i, (name, word) in enumerate(zip(c["lights"], c["entries"])):
            n, d = light(name)
            see = f"See {lead}" if d == way else f"See {lead} {way}"
            clue = source_clue(f"{gp.SERIES}-{number}", name, plain(c["clue"], number)) if c["clue"] else "Unclued"
            text = f"{clue} ({count})"
            entries.append({"number": n, "direction": d, "answer": word, "clue": see if i else text,
                            "enumeration": None if i else count})
    date = datetime.date.fromisoformat(read["date"])
    rec = {"post_id": f"fifteensquared-{post['id']}", "link": post["link"], "date": post["date"][:10],
           "series": gp.CATEGORY, "number": number, "setter": read["setter"], "entries": entries}
    row = {"grid": read["grid"], "number": number, "how": "article" if read.get("countsFrom") else "unique"}
    puzzle, why = file_blog_puzzles.build(rec, row, gp.SERIES, date, read["setter"])
    if why:
        return None, why
    by = {f"{e['number']}-{e['direction']}": e for e in puzzle["entries"]}
    for c in read["clues"]:
        if not c["clue"]:
            by[c["lights"][0]]["clue"] = {"missing": True}
        elif not c["count"]:
            by[c["lights"][0]]["clue"]["countFrom"] = "grid"
    if read.get("preamble"):
        puzzle["preamble"] = read["preamble"]
    else:
        puzzle["awaitsPreamble"] = True
    row = json.loads(preamble_rows.DATA.read_text(encoding="utf-8")).get(puzzle["id"])
    if row:
        puzzle, _changed = preamble_rows.apply(puzzle, row)
        by = {f"{e['number']}-{e['direction']}": e for e in puzzle["entries"]}
    ops, whole = set(read.get("ops") or ["substitution"]), puzzle_integrity.replaces_word(puzzle)
    for c in read["clues"]:
        for name, answer in (c.get("from") or {}).items():
            steps = gp.steps_for(answer, by[name]["solution"], ops, whole=whole)
            if not steps:
                return None, f"{name}: no allowed change turns {answer} into {by[name]['solution']}"
            by[name]["alteration"] = {"from": answer, "steps": steps}
    for names, count in recounted:
        by[names[0]]["clue"]["enumeration"] = count
        for name in names:
            by[name]["clue"].pop("separators", None)
    puzzle["source"] = {"publisher": "Guardian", "url": post["link"], "retrievedFrom": "blog", "acquiredBy": GENERATOR,
                        "acquiredOn": datetime.date.today().isoformat(),
                        "gridOrigin": "published" if read.get("countsFrom") else "reconstructed"}
    puzzle["solutions"]["check"] = (
        "clues and answers read from the fifteensquared post, which prints each clue letter for letter; "
        + ("the blogger's bracketed answers put back as the clue numbers they stand over; "
           if any(c.get("overwritten") for c in read["clues"]) else "")
        + ("the grid and counts are the Guardian page's, every crossing agreeing" if read.get("countsFrom") else
           "the counts are the post's and the grid is the only one their numbers and entries make, "
           "every crossing agreeing"))
    return puzzle, None


def file(write=True, numbers=None, log=print):
    """File every read not yet in puzzles/. Returns ([ids], {number: why not})."""
    filed, blocked, posts = [], {}, gp.blog_posts()
    for number, read in sorted(reads().items()):
        path = puzzle_path(gp.SERIES, number)
        if path.exists() or numbers and not numbers[0] <= number <= numbers[1]:
            continue
        if read.get("held"):
            blocked[number] = read["held"]
            continue
        post = gp.blog_post(posts.get(number))
        if post is None or post["id"] != read["post"]:
            blocked[number] = "its post is not the one read"
            continue
        puzzle, why = build(number, read, post)
        if puzzle:
            refused = filing.place(puzzle, path, GENERATOR, write=write, correct=False, check_dry=True)
            why = refused and str(refused)
        if why:
            blocked[number] = why
            log(f"  {number}: {why}")
        else:
            filed.append(puzzle["id"])
            log(f"  {'filed' if write else 'would file'} {puzzle['id']}")
    return filed, blocked


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--numbers", help="A-B: only puzzle numbers in this range")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    file(write=not a.dry_run, numbers=tuple(map(int, a.numbers.split("-"))) if a.numbers else None)
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
