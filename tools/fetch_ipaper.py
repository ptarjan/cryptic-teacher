#!/usr/bin/env python3
"""Fetch the i Paper's cryptic crossword and convert it to this app's format.

Usage:
  python3 tools/fetch_ipaper.py --latest        # every printing day of the last
                                                # week not yet held; exit 3 when
                                                # nothing is new
  python3 tools/fetch_ipaper.py 2026-11-28      # one day
  python3 tools/fetch_ipaper.py --check         # is the feed still there?

The Independent's setters moved here when the Independent's own cryptic ended
(No 12,501): Monday to Saturday from Saturday 28 November 2026, in the i's
own numbering (No 4,934 that day). The puzzles are free to fetch: the player
on inews.co.uk/puzzles reads one JSON bundle per day from the publisher's
puzzle API, with no login, cookie or referer. The page asks a reader to
register before playing; the data does not.

    https://api.mailplus.co.uk/puzzles/theipaper/data/<YYYY-MM-DD>/bundle.json

The bundle holds every game of the day; the cryptic is gameId 1063. Each clue
carries its number, 1-based row and column, text, enumeration and answer. It
carries no puzzle number, and names the setter ("creator") only from late
December 2026, so:

- the number is counted from series.py's knownIssue at six a week
  (series.counted_issue), and
- fifteensquared's post for the puzzle, when there is one, is the authority on
  both: its title prints "The i Paper Cryptic Crossword 4934 by eimi", or
  "The i Paper 4,955 / Eccles". A post
  is matched to a puzzle by its answers, not its date: the post prints every
  answer, so one that carries most of this grid's is this puzzle's write-up.
  Where the post's number differs from the count, the post wins and the run
  says so. With neither a post nor a creator the setter is left empty, and each
  --latest run re-asks for the recent puzzles that still have none.

The feed can leave one light's answer blank. The puzzle files with that light
unanswered, and --latest re-asks until the feed prints it.

The feed can also give an answer that runs over two lights as the first light
alone, with the whole count. The second light is then recovered from the grid
(split_linked) and the two are filed as a linked group.

A day that cannot be filed does not hold the others: --latest files the rest,
reports it and exits 1.

Days before 2026-11-28 are reprints of old Independent puzzles (Friday 27
November is Independent No 11,355), held under "independent", and are never
filed here. The feed also carries a puzzle on Sundays, when the paper prints
none; a Sunday has no number in this series and is skipped.
"""

import html
import json
import re
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from validate_base import letters  # an answer's A-Z, accents folded
import enumeration  # a clue's printed counts; tools/enumeration.py
import fetch_common  # the command line the daily fetchers share
from reconstruct_grid import grid_of, light_cells, lights_from_grid, lights_of
from fetch_puzzle import http_bytes, puzzle_files, puzzle_path
from puzzle_write import merge_annotations, write_puzzle_file
from puzzle_io import flatten_clue, puzzle_is_solved, read_puzzle_file, separators
import series as series_meta

SERIES = "ipaper"
FEED = "https://api.mailplus.co.uk/puzzles/theipaper/data/{day}/bundle.json"
GAME_ID = 1063
PLAY_URL = "https://inews.co.uk/puzzles/cryptic/{day}"
#: The first original puzzle; the feed's earlier days are Independent reprints.
FIRST_DAY = date(2026, 11, 28)
#: fifteensquared's "The i Paper" category.
POSTS = ("https://fifteensquared.net/wp-json/wp/v2/posts?categories=358&per_page=100"
         "&_fields=id,date,link,title,content&after={after}T00:00:00")
TITLE = re.compile(r"(\d[\d,]*)\s*(?:\bby\b|/)\s*(.+?)\s*$")
#: Share of the grid's answers a post must print to be this puzzle's write-up.
MATCH_SHARE = 0.6
#: How far back --latest looks, for a missed day and for a setter still unnamed.
LOOKBACK_DAYS = 14
#: How many of the newest days --latest asks again even when complete: the blog's
#: post, which can correct the counted number, goes up hours after the puzzle.
RECHECK_DAYS = 3
GENERATOR = "tools/fetch_ipaper.py"


def uk_today():
    """Today where the paper is printed; the feed's dates are UK days."""
    return datetime.now(ZoneInfo("Europe/London")).date()


def game(bundle):
    """The cryptic's data out of one day's bundle, or None if it has none."""
    return next((g["data"] for g in bundle.get("games", ()) if g.get("gameId") == GAME_ID), None)


def blog_naming(data, posts):
    """(number, setter, url) from the fifteensquared post that writes up this
    grid, or None. A post counts when its body prints most of the grid's
    answers: the date a post goes up says nothing certain about which puzzle
    it covers, its answers do."""
    answers = [letters(e["answer"]) for e in data["hor"] + data["ver"]]
    for post in posts:
        body = letters(html.unescape(re.sub(r"<[^>]+>", " ", post["content"]["rendered"])))
        found = sum(a in body for a in answers if a)
        m = TITLE.search(html.unescape(post["title"]["rendered"]))
        if m and answers and found / len(answers) >= MATCH_SHARE:
            return int(m[1].replace(",", "")), m[2], post.get("link")
    return None


def entry(clue, direction):
    """One feed clue as an entry. A clue's enumeration must account for exactly
    its answer (split_linked moves what belongs to a second light). An answer the feed left
    blank is None, and the enumeration gives the light's length."""
    answer = letters(clue["answer"])
    fmt = re.sub(r"\s+", "", clue["len"])
    counts = [int(n) for n in re.findall(r"\d+", fmt)]
    length = len(answer) or sum(counts)
    if not length or sum(counts) != length:
        raise ValueError(f"{clue['nb']} {direction}: enumeration ({fmt}) does not fit "
                         f"{answer!r}; a linked clue this fetcher does not read yet")
    text, italics = flatten_clue(clue["question"].strip())
    return {
        "number": int(clue["nb"]),
        "direction": direction,
        "position": {"x": int(clue["c"]) - 1, "y": int(clue["r"]) - 1},
        "length": length,
        "clue": enumeration.clue(f"{text} ({fmt})", separators=separators(fmt, [length])[0],
                                 italics=italics),
        "solution": answer or None,
    }


def split_linked(entries, dimensions):
    """`entries` with a linked answer the feed gave as one light split over its
    two. Taken only when the lights as given do not number as their own grid
    does, and exactly one split does: the grid is the other lights plus their
    half-turn, the first light ends where that grid ends it, and the rest of
    the count is a light there that has no clue. Anything else is returned as
    it came, for the writer's numbering check to refuse."""
    def puzzle(lights):
        return {"dimensions": dimensions, "entries": lights}

    def numbered(lights):
        return sorted(lights_from_grid(grid_of(puzzle(lights)))) == sorted(lights_of(puzzle(lights)))

    def start(e):
        return (e["position"]["y"], e["position"]["x"]), e["direction"]

    if numbered(entries):
        return entries
    found = []
    for lead in entries:
        others = [e for e in entries if e is not lead]
        white = grid_of(puzzle(others))
        turned = tuple("".join("." if "." in pair else "#" for pair in zip(row, mirror[::-1]))
                       for row, mirror in zip(white, white[::-1]))
        lights = light_cells(turned)
        at = {(cells[0], direction): (number, cells) for (number, direction), cells in lights.items()}
        head = at.get(start(lead))
        if head is None:
            continue
        first = len(head[1])
        rest = lead["length"] - first
        if rest < 2:
            continue
        taken = {start(e) for e in entries}
        fmt = lead["clue"]["enumeration"]
        answer = lead["solution"] or ""
        for (cell, direction), (number, cells) in at.items():
            if len(cells) != rest or (cell, direction) in taken:
                continue
            breaks = separators(fmt, [first, rest])
            group = [f"{lead['number']}-{lead['direction']}", f"{number}-{direction}"]
            clue = {k: v for k, v in lead["clue"].items() if k != "separators"}
            if breaks[0]:
                clue["separators"] = breaks[0]
            head_entry = {**lead, "length": first, "clue": clue, "group": group,
                          "solution": answer[:first] or None}
            tail = {"number": number, "direction": direction,
                    "position": {"x": cell[1], "y": cell[0]}, "length": rest,
                    "clue": enumeration.clue(f"See {lead['number']}", separators=breaks[1]),
                    "solution": answer[first:] or None}
            if numbered(others + [head_entry, tail]):
                found.append(others + [head_entry, tail])
    return found[0] if len(found) == 1 else entries


def convert(bundle, day, posts=()):
    """One day's bundle as a puzzle, or None on a day the series does not print.
    `posts` are fifteensquared's i Paper posts, newest first."""
    data = game(bundle)
    counted = series_meta.counted_issue(SERIES, day)
    if data is None or counted is None or day < FIRST_DAY:
        return None
    number, setter, blog = counted, (data.get("creator") or "").strip() or None, None
    named = blog_naming(data, posts)
    if named:
        number, setter, blog = named
        if number != counted:
            print(f"note: fifteensquared numbers {day} as No {number:,}, not the counted "
                  f"No {counted:,}; filing the blog's number ({blog})")
    entries = ([entry(c, "across") for c in data["hor"]]
               + [entry(c, "down") for c in data["ver"]])
    entries = split_linked(entries, {"cols": int(data["cols"]), "rows": int(data["rows"])})
    entries.sort(key=lambda e: (e["position"]["y"], e["position"]["x"], e["direction"]))
    return {
        "id": series_meta.puzzle_id(SERIES, number),
        "number": number,
        "series": SERIES,
        "name": f"The i Paper cryptic crossword No {number:,}",
        "setter": setter,
        "date": day.isoformat(),
        "dimensions": {"cols": int(data["cols"]), "rows": int(data["rows"])},
        "source": {"url": PLAY_URL.format(day=day.isoformat())},
        "entries": entries,
    }


def fetch_bundle(day):
    return json.loads(http_bytes(FEED.format(day=day.isoformat())))


def fetch_posts(since):
    """fifteensquared's i Paper posts since `since`. A blog that cannot be
    reached costs the setter, not the puzzle: the run says so and files on
    the count, and the next run asks again."""
    try:
        return json.loads(http_bytes(POSTS.format(after=since.isoformat())))
    except Exception as err:  # the blog is a second source; the feed still files
        print(f"fifteensquared unreachable ({type(err).__name__}: {err}); "
              "filing on the count, setter left empty")
        return []


def held_by_day():
    """{date: path} of the ipaper puzzles on disk."""
    out = {}
    for path in puzzle_files(SERIES):
        out[date.fromisoformat(read_puzzle_file(path)["date"])] = path
    return out


def incomplete(puzzle):
    """Does a held puzzle still lack its setter or the paper's own answers?"""
    return not puzzle.get("setter") or fetch_common.needs_answers(puzzle)


def file_day(day, posts, held):
    """File one day if it is new, or if a source now has the setter or the
    answers the file lacks. Returns the id written, or None."""
    bundle = fetch_bundle(day)
    puzzle = convert(bundle, day, posts)
    if puzzle is None:
        return None
    old = held.get(day)
    if old is not None:
        before = read_puzzle_file(old)
        named = puzzle["setter"] and not before.get("setter")
        answered = puzzle_is_solved(puzzle) and fetch_common.needs_answers(before)
        renumbered = puzzle["id"] != before["id"] and blog_naming(game(bundle), posts)
        if not (named or answered or renumbered):
            return None
        puzzle["setter"] = puzzle["setter"] or before.get("setter")
        merge_annotations(puzzle, before)
        if before["id"] != puzzle["id"]:
            print(f"renumbered {before['id']} -> {puzzle['id']} ({day}): the blog's number")
    write_puzzle_file(puzzle_path(SERIES, puzzle["number"]), puzzle, generator=GENERATOR)
    if old is not None and before["id"] != puzzle["id"]:
        old.unlink()  # only once the new number is on disk
    print(("refreshed " if old else "fetched ") + f"{puzzle['id']} ({day}, "
          f"setter {puzzle['setter'] or 'not yet named'})")
    return puzzle["id"]


def latest():
    """Every printing day from LOOKBACK_DAYS ago to today not yet held, plus
    held days still short of a setter or an answer and the last RECHECK_DAYS,
    whose number the blog may yet correct. (ids written, days that failed)."""
    today = uk_today()
    start = max(FIRST_DAY, today - timedelta(days=LOOKBACK_DAYS))
    held = held_by_day()
    days = [start + timedelta(days=i) for i in range((today - start).days + 1)]
    days = [d for d in days if series_meta.counted_issue(SERIES, d) is not None
            and (d not in held or (today - d).days < RECHECK_DAYS
                 or incomplete(read_puzzle_file(held[d])))]
    written, failed = [], []
    if not days:
        return written, failed
    posts = fetch_posts(days[0] - timedelta(days=1))
    for d in days:
        try:
            if pid := file_day(d, posts, held):
                written.append(pid)
        except Exception as err:  # one bad day is reported, not the run's end
            print(f"FAILED {d}: {type(err).__name__}: {err}")
            failed.append(d)
    return written, failed


def latest_command():
    written, failed = latest()
    for pid in written:
        print(pid)
    if failed:
        print("could not file: " + ", ".join(d.isoformat() for d in failed))
        return 1
    if not written:
        print("up-to-date ipaper")
        return 3
    return 0


def check():
    day = uk_today()
    while series_meta.counted_issue(SERIES, day) is None:
        day -= timedelta(days=1)
    data = game(fetch_bundle(day))
    if data is None:
        raise SystemExit(f"feed has no cryptic (game {GAME_ID}) on {day}")
    print(f"feed ok: {day}, {len(data['hor']) + len(data['ver'])} clues")


def one_date(argv):
    day = date.fromisoformat(argv[0])
    pid = file_day(day, fetch_posts(day - timedelta(days=1)), held_by_day())
    print(pid or f"nothing to file for {day}")


def main(argv):
    return fetch_common.command_line(argv, __doc__, latest=latest_command,
                                     commands={"--check": lambda rest: check()}, otherwise=one_date)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
