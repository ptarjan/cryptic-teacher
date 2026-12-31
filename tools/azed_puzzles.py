#!/usr/bin/env python3
"""File the Observer's Azed from fifteensquared's write-ups.

    python3 tools/azed_puzzles.py                # parse, rebuild, file what is new
    python3 tools/azed_puzzles.py --limit 50     # the newest 50 not yet tried
    python3 tools/azed_puzzles.py --dry-run      # count, write no puzzle

The Azed is a 12x12 barred grid. The Observer's own pages serve it only as a
picture, but fifteensquared prints every clue beside its numbered answer
(tools/fetch_fifteensquared.py caches the posts), and in a barred grid where
every cell holds a letter the numbered answers pin the bars down
(tools/barred_grid.py), as they do for the Mephisto. A special whose answers
go into the grid altered fits no layout and is not filed.

The steps are tools/ft_puzzles.py's, each reading the one before off disk:
parse the cached posts into parsed.jsonl, rebuild bars into grids.jsonl, file
each grid into puzzles/.
"""
import argparse
import collections
import dashes
import datetime
import html
import json
import re
import sys
import downloads
import fetch_fifteensquared as fsq
import media_manifest
import file_blog_puzzles
import ft_puzzles
import parse_timesforthetimes as tftt
import times_grids as tg
from fetch_puzzle import puzzle_path
from puzzle_write import write_puzzle_file
from source_rows import correct_source_answers


SERIES = "azed"
#: The blog's category, and the label its records carry into times_grids.
CATEGORY = "Azed"
CACHE = fsq.CACHE / "azed"
GENERATOR = "tools/azed_puzzles.py"
#: Every Azed is set by Jonathan Crowther under this name.
SETTER = "Azed"

#: A 12x12 Azed has 30 to 44 lights; a post parsed outside this range lost or
#: invented a light.
PLAUSIBLE = (26, 48)

#: "Azed No. 2,751 Plain", "Azed 2,500 (Special)".
NUMBER = re.compile(r"\bazed\b\D{0,12}?(\d{1,2},\d{3}|\d{3,4})\b", re.IGNORECASE)
WEEK = datetime.timedelta(days=7)
#: Azed counts a multi-word answer in figures, "(10, 2 words)", which the FT's
#: reader does not take for an enumeration. The post is read with the bare
#: total and the clue given back its words in the form enumeration.WORDED
#: stores, "(10, two words)".
FIGURE_WORDS = re.compile(r"\(\s*(\d{1,2})\s*,\s*(\d)\s+words\s*\)")
#: The blog also repeats the paper's own spelling notes after the count, "(11, 3 words, apostrophe)",
#: "(8, apostrophe)", "(6, hyphen)": the note says how the answer is written, not how long it is, and
#: is dropped (group 1 the total, group 2 the word count when given), leaving what FIGURE_WORDS reads.
SPELLING_NOTE = re.compile(r"\(\s*(\d{1,2})(\s*,\s*\d\s+words)?\s*,\s*(?:apostrophes?|hyphens?)"
                           r"(?:\s*(?:,|and)\s*(?:apostrophes?|hyphens?))*\s*\)")
SPELT = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight"}


def clue_key(text):
    return re.sub(r"[^a-z]", "", (text or "").lower())


def post_number(title):
    m = NUMBER.search(title)
    return int(m.group(1).replace(",", "")) if m else None


def print_date(posted):
    """The Sunday an Azed was printed: the blog writes it up once its
    competition closes, on or after the next Sunday, so the print day is the
    last Sunday at least a week before the post."""
    day = datetime.date.fromisoformat(posted[:10]) - WEEK
    return day - datetime.timedelta(days=(day.weekday() + 1) % 7)


def print_dates(recs):
    """{number: print date}. Each post dates its own number (print_date), but
    a post written late or early misdates it, so each number takes the date
    most of its neighbours' posts put it at, counting a week a number."""
    own = {}
    for r in recs:
        own.setdefault(r["number"], print_date(r["date"]))
    out = {}
    for n in own:
        votes = collections.Counter(own[n + k] - k * WEEK for k in range(-3, 4) if n + k in own)
        best = max(votes.values())
        out[n] = own[n] if votes[own[n]] == best else votes.most_common(1)[0][0]
    return out


#: The answer a line opens with, in capitals up to its gloss or mark: "HERON (wading bird)",
#: "NO DIM<", "MID-ON (fielding position...)".
LEADING_CAPS = re.compile(r"([A-Z][A-Z' \-]*[A-Z])(?=\s*(?:[(<=,;:]|\s-\s|$)|\s*[\u2013\u2014])")
#: A wordplay line that reads its answer backwards.
READS_BACKWARDS = re.compile(r"\b(?:reversed|reversal|backwards)\b", re.IGNORECASE)
#: A clue line that lost its count and kept the next light's number ("covering US acre 26").
COUNTED = re.compile(r"\(\s*\d[^()]*\)[\s.,;:]*$")
TRAILING_NUMBER = re.compile(r"\s+\d{1,2}$")


def leading_answer(line):
    """(printed answer, rest of the line) of a line that opens with an answer in capitals, else None."""
    m = LEADING_CAPS.match(line or "")
    return (m.group(1), line[m.end():]) if m else None


def letters_of(printed):
    return re.sub(r"[^A-Z]", "", printed)


def restore_counts(lines, entries):
    """Give back the count of a clue the post printed without one. The answer is known (the post
    prints it under the clue), so its word breaks are the count: HERON under "Wader in deep
    river, covering US acre 26" is (5). The clue is the line above the answer's own line (a bare
    light number is not one), cut of the number that took the count's place."""
    for e in entries:
        if e.get("clue"):
            continue
        for i, ln in enumerate(lines):
            got = leading_answer(ln)
            if not got or letters_of(got[0]) != e["answer"]:
                continue
            above = next((x for x in reversed(lines[:i]) if x), "")
            clue = TRAILING_NUMBER.sub("", above).strip()
            if re.fullmatch(r"\d+", above) or COUNTED.search(clue) or not re.search(r"[a-z]{2}", clue):
                continue
            total = len(e["answer"])
            words = got[0].split()
            if "-" in got[0] or len(words) == 1:
                count = "-".join(str(len(letters_of(w))) for w in got[0].split("-")) if "-" in got[0] else str(total)
                e["clue"] = f"{clue} ({count})"
                e["enumeration"] = count
            elif len(words) in SPELT:
                e["clue"] = f"{clue} ({total}, {SPELT[len(words)]} words)"
                e["enumeration"] = str(total)
            break


def settle_reversals(lines, entries):
    """An answer the wordplay line spells before its reversal: "NO DIM (not stupid) reversed" and
    "STUNK (...) reversed (going round)" print the word as it is built, the answer comes on a
    later line of the same light ("MID-ON (fielding position...)", "KNUTS<"). The parser takes
    the first line that fits the count, so such an entry is moved to the later line that reads
    the first one backwards."""
    heads = {clue_key(COUNTED.sub("", ln)): i for i, ln in enumerate(lines) if COUNTED.search(ln or "")}
    for e in entries:
        at = heads.get(clue_key(COUNTED.sub("", e.get("clue") or "")))
        if at is None:
            continue
        block = []
        for ln in lines[at + 1:]:
            if COUNTED.search(ln or ""):
                break
            got = leading_answer(ln)
            if got and len(letters_of(got[0])) == len(e["answer"]):
                block.append((letters_of(got[0]), got[1]))
        if block and block[0][0] == e["answer"] and READS_BACKWARDS.search(block[0][1]):
            e["answer"] = next((w for w, _ in block[1:] if w == e["answer"][::-1]), e["answer"])


def settle_claims(recs):
    """recs, with a number two posts title is given to the one its date fits. Azed numbers run a
    week apart, so a post's print date says which number it is (nearest numbers' dates, counting
    a week a number); a post titled with another number, "Azed 2120" on a post of October 2014
    that sits between 2208 and 2211, is mistitled. Of the posts claiming one number, the one
    whose date fits wins; the others take the number their date gives when that is claimed by
    no post, and are left claiming the old one when the dates do not settle it."""
    claims = collections.Counter(r["number"] for r in recs)
    sure = [(r["number"], print_date(r["date"])) for r in recs if claims[r["number"]] == 1]
    if not sure:
        return recs

    def implied(rec):
        """The number rec's date gives, when its four nearest unclaimed-twice numbers agree."""
        day = print_date(rec["date"])
        near = sorted(sure, key=lambda s: abs((s[1] - day).days))[:4]
        got = {n + (day - d).days // 7 for n, d in near}
        return got.pop() if len(got) == 1 else None

    out, taken = [], set(claims)
    for n in sorted(n for n, c in claims.items() if c > 1):
        rivals = [r for r in recs if r["number"] == n]
        fits = [r for r in rivals if implied(r) == n]
        if len(fits) != 1:
            continue
        for r in rivals:
            other = implied(r)
            if r is not fits[0] and other is not None and other not in taken:
                taken.add(other)
                out.append((r, other))
    fixed = {id(r): other for r, other in out}
    return [dict(r, number=fixed[id(r)], mistitled=r["number"]) if id(r) in fixed else r for r in recs]


def parse_post(post, category_id):
    """One cached post to its record, or None if it is not an Azed."""
    if category_id not in post.get("categories", []):
        return None
    title = html.unescape(post.get("title", {}).get("rendered", ""))
    number = post_number(title)
    if number is None:
        return None
    # A non-breaking hyphen (END‑READER) is a hyphen: the entry reader takes only the plain one.
    rendered = SPELLING_NOTE.sub(r"(\1\2)", dashes.hyphens(post["content"]["rendered"]))
    worded = {}
    for ln in tftt.lines(rendered):
        m = FIGURE_WORDS.search(ln or "")
        if m and int(m.group(2)) in SPELT:
            worded[clue_key(ln[:m.start()])] = (m.group(1), SPELT[int(m.group(2))])
    entries, unsplit = ft_puzzles.parse_entries(FIGURE_WORDS.sub(r"(\1)", rendered))
    flat = tftt.lines(rendered)
    settle_reversals(flat, entries)
    restore_counts(flat, entries)
    for e in entries:
        m = tftt.ENUM.search(e.get("clue") or "")
        spelt = m and worded.get(clue_key(e["clue"][:m.start()]))
        if spelt and spelt[0] == m.group(1).strip():
            e["clue"] = f"{e['clue'][:m.start()].rstrip()} ({spelt[0]}, {spelt[1]} words)"
            e["enumeration"] = spelt[0]
    rec = {
        "post_id": f"fifteensquared-{post['id']}",
        "date": post["date"][:10], "slug": post.get("slug", ""),
        "link": post.get("link"), "series": CATEGORY,
        "number": number, "title": title, "setter": SETTER, "entries": entries,
    }
    if unsplit:
        rec["unsplit"] = unsplit
    return rec


#: Each post's parse_post, kept so a run opens only the posts added since the
#: last (media_manifest.parse_new).
READ = CACHE / "posts_read.jsonl"


def parse(write=True):
    """Every cached Azed post to parsed.jsonl. Returns (records, implausible).

    The posts are the category's rows in the SSD posts manifest
    (tools/media_manifest.py), never a listing of the media disk, and only
    those added since the last run that wrote are opened: the rest come from
    READ, until this parser changes."""
    cat = fsq.cached_categories()[CATEGORY]
    version = media_manifest.source_version("azed_puzzles.py", "ft_puzzles.py", "parse_timesforthetimes.py", "groups.py", "file_blog_puzzles.py", extra=str(cat).encode())
    every, save = media_manifest.parse_new(
        fsq.POSTS, f"{CATEGORY.lower()}_puzzles", version, lambda post: parse_post(post, cat), READ,
        want=lambda row: cat in row["categories"])
    recs, odd = [], []
    for rec in every:
        if rec is None:
            continue
        lo, hi = PLAUSIBLE
        (recs if lo <= len(rec["entries"]) <= hi else odd).append(rec)
    recs = settle_claims(recs)
    if write:
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = CACHE / "parsed.tmp"
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs),
                       encoding="utf-8")
        tmp.replace(CACHE / "parsed.jsonl")
        save()
    return recs, odd


def file(write=True, limit=None):
    """File every grid row not yet in puzzles/, newest first; (filed, skipped)."""
    recs = {r["post_id"]: r for r in map(json.loads, (CACHE / "parsed.jsonl").open(encoding="utf-8"))}
    rows = [json.loads(line) for line in (CACHE / "grids.jsonl").open(encoding="utf-8")]
    rows.sort(key=lambda r: (r["date"], r["post_id"]), reverse=True)
    claims = collections.Counter(r["number"] for r in recs.values())
    dates = print_dates(list(recs.values()))
    skipped, filed = collections.Counter(), []
    for row in rows:
        number = row.get("number")
        rec = recs.get(row["post_id"])
        if rec is None:
            skipped["no longer parsed"] += 1
        elif claims[number] > 1:
            skipped["number claimed twice"] += 1
        elif puzzle_path(SERIES, number).exists():
            skipped["already filed"] += 1
        elif limit is not None and len(filed) >= limit:
            skipped["past --limit"] += 1
        else:
            puzzle, why = file_blog_puzzles.build(rec, row, SERIES, dates[number], SETTER)
            if why:
                skipped[why] += 1
                continue
            if write:
                try:
                    correct_source_answers(puzzle["id"], puzzle["entries"])
                    write_puzzle_file(puzzle_path(SERIES, number), puzzle, generator=GENERATOR)
                except ValueError as e:     # puzzle_integrity's write check
                    skipped[f"refused on write: {str(e).split(': ', 1)[-1][:120]}"] += 1
                    continue
            filed.append(puzzle["id"])
    return filed, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, help="rebuild and file at most N puzzles")
    ap.add_argument("--dry-run", action="store_true", help="file nothing")
    a = ap.parse_args(argv)
    recs, odd = parse()
    print(f"parsed {len(recs)} Azed post(s); {len(odd)} more with an implausible light count")
    r = tg.run(a.limit, CATEGORY, where=CACHE)
    if r:
        tg.report(r)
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
