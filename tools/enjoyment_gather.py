#!/usr/bin/env python3
"""Gather what solvers said about enjoying a puzzle into tools/data/enjoyment.json.

Two sources, both off the blog caches tools/fetch_wp_blog.py keeps and never
off the network: the enjoyment stars in bigdave44.com's Toughie reviews, and the
comments on Times for the Times. tools/enjoyment.py says what the file holds
and turns it into ratings. ratings.yml runs this daily, after blog-fetch.yml
has topped the caches up. A source whose cache is not here keeps what the file
already says.

    python3 tools/enjoyment_gather.py
"""
import datetime
import html
import json
import re
import sys

import blog_comment_difficulty as tftt
import blog_store
import enjoyment
import media_manifest
import parse_bigdave44 as bigdave
import puzzle_paths

# ---------------------------------------------------------------- stars

TAG = re.compile(r"<[^>]+>")
#: "BD Rating – Difficulty **/*** – Enjoyment ***": the stars after Enjoyment.
RATING = re.compile(r"Difficulty\b[^A-Za-z]{0,60}(?:and\s+)?Enjoyment\s*[:=–—-]*\s*([^A-Za-z(“\"]{0,40})", re.I)
STARS = re.compile(r"[*★]+")
#: "Hints and tips by Mr K", the last "by" in the lines above the rating.
REVIEWER = re.compile(r"\bby,? (?:the )?((?:(?!\bby\b)[a-z0-9’'&. ]){2,30})")
#: The Toughie's heading names its setter the same way.
SETTER = re.compile(r"toughie no\.? ?\d+ by [a-z’']+")
#: How much of a post to look at: its heading and its first paragraphs.
HEAD = 2200
#: A prize puzzle's review waits for entries to close. A post further than this
#: from the day its puzzle was printed has the wrong number in its title.
LATE = datetime.timedelta(days=28)


def stars_in(text):
    """The stars a rating says: "***" is 3, "***/****" is 3.5, "***+" is 3.5."""
    runs = [len(m) for m in STARS.findall(text)]
    if not runs or max(runs) > 5:
        return None
    if "/" in text and len(runs) > 1:
        return sum(runs[:2]) / 2
    return min(5, runs[0] + (0.5 if "½" in text or "*+" in text.replace(" ", "") else 0))


def head_of(rendered):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", rendered)))[:HEAD]


def review(title, head, day):
    """(series, number, reviewer, stars) of a post, or None where it rates no
    puzzle of STAR_SERIES. An unsigned post's reviewer is whoever had that
    series on that day of the week that year, which is how the blog shares the
    puzzles out."""
    series, number = bigdave.series_and_number({"title": {"rendered": html.escape(title)}}, "")
    m = RATING.search(head)
    stars = stars_in(m.group(1)) if m else None
    if series not in enjoyment.STAR_SERIES or stars is None:
        return None
    above = SETTER.sub("", head[:m.start()].lower().split("bd rating")[0]).split("+")[0]
    by = REVIEWER.findall(above)
    who = re.sub(r"[^a-z0-9 &]", "", by[-1]).strip() if by else ""
    return series, number, who or f"{series} {day:%a %Y}", stars


def gather_stars():
    """{series: {number: [[reviewer, stars], ...]}} of every cached review."""
    reviews = []
    for pid, row in sorted(media_manifest.posts(bigdave.POSTS).items()):
        if bigdave.series_and_number({"title": {"rendered": row["title"]}}, "")[0] not in enjoyment.STAR_SERIES:
            continue
        post = json.loads((bigdave.POSTS / f"{pid}.json").read_text(encoding="utf-8"))
        day = datetime.date.fromisoformat(row["date"][:10])
        found = review(html.unescape(row["title"]), head_of(post["content"]["rendered"]), day)
        if found:
            reviews.append((*found, day))
    return file_reviews(reviews, printed({f"{s}-{n}" for s, n, *_ in reviews}))


def printed(pids):
    """{puzzle id: the day it was printed} of those we hold."""
    out = {}
    for pid, path in puzzle_paths.find_many(pids).items():
        day = json.loads(path.read_bytes()).get("date")
        if day:
            out[pid] = datetime.date.fromisoformat(day)
    return out


def file_reviews(reviews, days):
    """gather_stars()'s table: one rating a reviewer, and a signed one over the
    unsigned hints post it usually repeats."""
    out = {}
    for series, number, who, stars, day in reviews:
        day_printed = days.get(f"{series}-{number}")
        if day_printed and abs(day - day_printed) <= LATE:
            out.setdefault(series, {}).setdefault(str(number), {})[who] = stars
    for puzzles in out.values():
        for number, by in puzzles.items():
            signed = {w: n for w, n in by.items() if not re.search(r" \d{4}$", w)}
            puzzles[number] = [[w, n] for w, n in sorted((signed or by).items())]
    return out


# ------------------------------------------------------------- comments

WHOLE = r"(?:puzzle|crossword|stuff|setting|solve|challenge|workout|offering|grid|clue?ing|clues)"
GOOD = (r"(?:excellent|lovely|great|super|superb|brilliant|terrific|fine|nice|good|cracking|wonderful|clever|splendid|"
        r"delightful|beautiful|fantastic|first[- ]rate|witty|amusing|elegant|satisfying|entertaining|pleasant|neat|"
        r"classy|inventive|ingenious|top)")
#: A comment that praises the puzzle. Of ten wordings tried on the odd-numbered
#: Times dailies this repeats best between two halves of a puzzle's comments;
#: counting complaints as well repeats worse, since few are made.
PRAISE = re.compile(
    rf"\benjoyed\b|\benjoyable\b|\bfun\b|\b{GOOD}(?:,? (?:and|but|if) \w+)? {WHOLE}\b|\bloved (?:this|it|the puzzle)\b|"
    r"\bsatisfying\b|\bentertaining\b|\bdelightful\b|\bwitty\b|\bcracker\b|\bliked this\b|\ba (?:delight|joy|treat)\b", re.I)
#: And one that takes it back: "didn't really enjoy", "not much fun".
DENIAL = re.compile(
    r"(?:n[’']t|\bnot|\bnever|\bhardly|\bless|\blittle|\bfew|\bnothing|\bno)\W+(?:\w+\W+){0,3}"
    r"(?:enjoy\w*|fun|satisfying|entertaining|liked?|love)\b|\bunenjoyable\b", re.I)
#: "Thanks", "+1": too short to say either way.
MIN_LETTERS = 25


def praises(comment):
    return bool(PRAISE.search(comment)) and not DENIAL.search(comment)


def comments_by_post():
    """{post id: [comments, praising]}, replies left out: they answer each other."""
    by = {}
    for month in tftt.months():
        for row in json.loads((tftt.BLOG / "comments" / f"{month}.json").read_text(encoding="utf-8")):
            said = tftt.text(row["content"]["rendered"]).strip()
            if row.get("parent") or len(said) < MIN_LETTERS:
                continue
            n = by.setdefault(row["post"], [0, 0])
            n[0] += 1
            n[1] += praises(said)
    return by


def gather_comments():
    """{series: {number: [comments, praising]}} of every commented Times puzzle."""
    by, ids, out = comments_by_post(), tftt.post_ids(), {}
    for series in tftt.SERIES:
        for pid, facts in blog_store.rows(series):
            n = by.get(ids.get((facts.get("url") or "").rstrip("/"))) if facts.get("blog") == "timesforthetimes" else None
            if n:
                out.setdefault(series, {})[pid.rpartition("-")[2]] = n
    return out


# ------------------------------------------------------------------ file

def dump(data):
    """The file's text: one line a puzzle, so a day's news is a day's lines."""
    parts = []
    for source, table in sorted(data.items()):
        series = [f' "{s}": {{\n' + ",\n".join(
            f'"{n}":{json.dumps(v, ensure_ascii=False, separators=(",", ":"))}'
            for n, v in sorted(puzzles.items(), key=lambda kv: int(kv[0]))) + "}" for s, puzzles in sorted(table.items())]
        parts.append(f'"{source}": {{\n' + ",\n".join(series) + "}")
    return "{" + ",\n".join(parts) + "}\n"


def main():
    data, rc = enjoyment.load(), 0
    for source, gather in (("stars", gather_stars), ("comments", gather_comments)):
        try:
            found = gather()
        except (OSError, SystemExit) as err:   # no cache or no manifest here
            found = None
            print(f"{source}: {err}", file=sys.stderr)
        had, has = (sum(map(len, (t or {}).values())) for t in (data.get(source), found))
        # A cache half restored would silently drop ratings; none is ever withdrawn in bulk.
        if not found or has < 0.98 * had:
            print(f"{source}: {has:,} puzzles found, {had:,} on file; left as they were", file=sys.stderr)
            rc = 1
            continue
        data[source] = found
        print(f"{source}: {has:,} puzzles")
    text = dump(data)
    assert json.loads(text) == data
    enjoyment.DATA.write_text(text, encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
