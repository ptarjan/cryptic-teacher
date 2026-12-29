#!/usr/bin/env python3
# Does corroboration fill, keep, settle and ledger the way tools/corroborate.py
# says, and does every write go through it?
#
#     python3 tests/test_corroborate.py
#
# Offline: every source here is a stub, so nothing reads a cache or the
# network. One case per rule, each built so that rule and no earlier one
# decides it.
import _path  # puts tools/ on sys.path
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from _check import got_want_below as same, fails

REPO = Path(__file__).resolve().parent.parent


PROG = r'''import datetime
import json
import os
from pathlib import Path

import corroborate as c
import enumeration
import fetch_puzzle
import puzzle_io
import puzzle_paths
import puzzle_write
from groups import entry_id

tmp = Path(os.environ["TMP"])
c.LEDGER = tmp / "ledger.json"
fetch_puzzle.ROOT = puzzle_write.ROOT = tmp
puzzle_paths.PUZZLE_DIR = tmp / "puzzles"
puzzle_paths.PUZZLE_DIR.mkdir()


def light(number, direction, x, y, solution, clue="A clue (3)", group=None):
    e = {"number": number, "direction": direction,
         "position": {"x": x, "y": y}, "length": len(solution),
         "clue": enumeration.clue(clue) if clue else {"missing": True}, "solution": solution}
    if group:
        e["group"] = group
    return e


def puzzle(pid, entries, **extra):
    series, _, number = pid.rpartition("-")
    return {"id": pid, "series": series, "number": int(number), "setter": "Paul",
            "date": "2020-01-02", "entries": entries, **extra}


def source(name, origin, **fields):
    answers = fields.pop("answers", {})
    clues = fields.pop("clues", {})
    rec = c.Record(name, origin, answers={(int(k.split("-")[0]), k.split("-")[1]): v
                                          for k, v in answers.items()},
                   clues={(int(k.split("-")[0]), k.split("-")[1]): v
                          for k, v in clues.items()}, **fields)
    return lambda _puzzle: [rec]


def settled(p, *sources):
    return {(d.field, d.entry): (d.rule, d.winner) for d in c.resolve(p, sources)}


# Four lights that agree with every source, so a record is recognisably about
# this grid; the cases add their own lights beside them.
AGREED = [light(20, "across", 0, 20, "SUN"), light(21, "across", 0, 22, "HAT"),
          light(22, "across", 0, 24, "PEN"), light(23, "across", 0, 26, "OAK")]
AGREED_ANSWERS = {"20-across": "SUN", "21-across": "HAT", "22-across": "PEN",
                  "23-across": "OAK"}

# grid: 1-across BAT clashes with 2-down's R; the source's CAR does not. 1-down
# shares only its first cell, with 1-across, so BOX v COX is settled by
# solving the two together, not by any fixed crosser.
grid = puzzle("cryptic-500", AGREED + [
    light(1, "across", 0, 0, "BAT"), light(1, "down", 0, 0, "BOX"),
    light(2, "down", 2, 0, "RUN")])
blog = source("fifteensquared", "fifteensquared",
              answers={**AGREED_ANSWERS, "1-across": "CAR", "1-down": "COX", "2-down": "RUN"})
r = settled(grid, blog)
print("GRID", *r[("answer", "1-across")])
print("JOINT", *r[("answer", "1-down")])
fixed = c.corroborate(grid, [blog])
print("WRITTEN", {entry_id(e): e["solution"] for e in fixed["entries"]}["1-across"])

# votes, and copies of one origin counting once: the differing cell of PEIR is
# unchecked, so the grid cannot help.
unchecked = puzzle("everyman-600", AGREED + [light(7, "across", 0, 10, "PEIR", "Pier (4)")])
two = settled(unchecked,
              source("fifteensquared", "fifteensquared", answers={**AGREED_ANSWERS, "7-across": "PEER"}),
              source("other", "times-listing", answers={**AGREED_ANSWERS, "7-across": "PEER"}))
print("VOTES", *two[("answer", "7-across")])
copies = settled(unchecked,
                 source("fifteensquared", "fifteensquared", answers={**AGREED_ANSWERS, "7-across": "PEER"}),
                 source("georgeho:fifteensquared", "fifteensquared",
                        answers={**AGREED_ANSWERS, "7-across": "PEER"}))
print("COPIES", *copies[("answer", "7-across")])

# rank, which is also no-overwrite: one blog against the paper keeps the
# paper's setter.
kept = settled(unchecked, source("fifteensquared", "fifteensquared",
                                 answers=AGREED_ANSWERS, setter="Puck"))
print("RANK", *kept[("setter", "")])

# fill: an empty setter and a blank clue take the source's.
blank = puzzle("cryptic-501", AGREED + [light(1, "across", 0, 0, "CAR", clue="")], setter="")
filled = c.corroborate(blank, [source("fifteensquared", "fifteensquared",
                                      answers=AGREED_ANSWERS, setter="Tramp",
                                      clues={"1-across": "Motor (3)"})])
print("FILL_SETTER", filled["setter"])
print("FILL_CLUE", enumeration.printed(filled["entries"][-1]["clue"]))

# enumeration: of two clues offered for a blank, only one counts the light.
enum = settled(blank, source("a", "fifteensquared", answers=AGREED_ANSWERS,
                             clues={"1-across": "Motor car (5)"}),
               source("b", "times-listing", clues={"1-across": "Motor (3)"}))
print("ENUMERATION", *enum[("clue", "1-across")])

# sequence: the neighbours on disk put 501 between 2020-01-01 and -03, so the
# file's 2021 date loses to the source's.
for n, d in ((500, "2020-01-01"), (502, "2020-01-03")):
    held = {"id": f"cryptic-{n}", "date": d}
    puzzle_paths.file_for(held).parent.mkdir(parents=True, exist_ok=True)
    puzzle_paths.file_for(held).write_text(json.dumps(held))
dated = puzzle("cryptic-501", AGREED, date="2021-06-01")
seq = settled(dated, source("a", "times-listing", date=datetime.date(2020, 1, 2)))
print("SEQUENCE", seq[("date", "")][0], seq[("date", "")][1])

# unresolved: one origin on both sides, an unchecked cell, and the file keeps
# the primary's answer without raising.
times = puzzle("timesquick-700", AGREED + [light(18, "across", 0, 12, "SAWS")],
               solutions={"blog": "timesforthetimes"},
               source={"retrievedFrom": "blog"})
same_origin = source("georgeho:times_xwd_times", "timesforthetimes",
                     answers={**AGREED_ANSWERS, "18-across": "SOWN"})
kept = c.corroborate(times, [same_origin])
print("UNRESOLVED", {entry_id(e): e["solution"] for e in kept["entries"]}["18-across"])

# but not from the primary's own origin, which it has already read: the Times
# filer writes the daily with no setter because the blog names none.
anonymous = c.corroborate({k: v for k, v in times.items() if k != "setter"},
                          [source("georgeho:times_xwd_times", "timesforthetimes",
                                  answers=AGREED_ANSWERS, setter="Someone")])
print("SAME_ORIGIN", anonymous.get("setter"))

# no second source: the puzzle comes back as it went in, and nothing is written.
alone = puzzle("independent-800", AGREED)
print("ALONE", c.corroborate(alone, [lambda _p: []]) is alone,
      json.loads(c.LEDGER.read_text()).get("independent-800 setter") is None)

# a record that disagrees on most lights is another puzzle's, and says nothing.
other = settled(grid, source("fifteensquared", "fifteensquared",
                             answers={"20-across": "TEN", "21-across": "BOW", "22-across": "ZIP",
                                      "1-across": "CAR"}, setter="Puck"))
print("MISFILED", len(other))

# SOURCE_ANSWER_WRONG: the file's corrected letters stand against a source
# repeating the paper's, and a file carrying the paper's is corrected on write.
wrong = puzzle("cryptic-23053", AGREED + [light(18, "across", 0, 14, "GETSREADY")])
print("KNOWN_WRONG", len(settled(wrong, source("f", "fifteensquared",
                                                answers={**AGREED_ANSWERS, "18-across": "GETSTEADY"}))))
served = puzzle("cryptic-23053", AGREED + [light(18, "across", 0, 14, "GETSTEADY")])
print("CORRECTED", c.corroborate(served, [lambda _p: []])["entries"][-1]["solution"])

# normalising: case, spaces, hyphens, accents, alternatives, a linked answer.
print("LETTERS", c.letters("gets-ready"), c.letters("Détente"), c.answer_letters("ANYONE/CERISE"))
linked = puzzle("quiptic-900", AGREED + [
    light(8, "across", 0, 16, "TEAM", group=["8-across", "9-across"]),
    light(9, "across", 5, 16, "MATE")])
print("LINKED", len(settled(linked, source("f", "fifteensquared",
                                            answers={**AGREED_ANSWERS, "8-across": c.letters("TEAM MATE")}))))

# naming a blog post
print("TITLES", c.blog_puzzle_id("Guardian Quiptic 1,357 by Hectence"),
      c.blog_puzzle_id("Independent On Sunday 1127 18 September 2011Nitsy"),
      c.blog_puzzle_id("Azed 2067Wip"),
      c.blog_puzzle_id("QC1575", c.TIMES_SERIES),
      c.blog_puzzle_id("Sunday Times 4589", c.TIMES_SERIES),
      c.blog_puzzle_id("Mephisto 2958", c.TIMES_SERIES))
print("DATED", *[c.blog_puzzle_id(t) for t in (
    "Independent 26 November", "Independent 18.02.08 by Dac", "Independent Sat 14-Mar-2015 8865 Tyrus",
    "Independent on Sunday 1038 by Quixote, 3 Jan 2010", "Everyman 3,906/22 August")])
print("BIGDAVE", *[c.blog_puzzle_id(t, c.BIGDAVE_SERIES) for t in (
    "Daily Telegraph 29673", "Toughie\xa0443", "Sunday Telegraph-3151", "Sunday Toughie 1",
    "Double Toughie 100004", "NTSPP – 489", "Rookie Corner 052", "MPP 105")])
print("CLUB", c.blog_puzzle_id("Monthly Club Special 20,212", c.TIMES_SERIES),
      c.blog_puzzle_id("TLS Crossword 1163", c.TIMES_SERIES))
print("SETTERS", c.blog_setter("Guardian 25749 Brendan"), c.blog_setter("Independent 12,225 by Tack"),
      c.blog_setter("Everyman 3,906/22 August"), c.blog_setter("Independent on Sunday 1150/Glow-worm"))

# the ledger names every settled dispute and the rule that settled it
ledger = json.loads(c.LEDGER.read_text())
print("LEDGER", ledger["cryptic-500 answer 1-across"]["rule"],
      ledger["timesquick-700 answer 18-across"]["rule"],
      ledger["cryptic-501 setter"]["rule"])

# The 500/502 neighbours above were the sequence test's; a real 2007 puzzle
# filed between them is out of order, which the write now refuses.
for n in (500, 502):
    puzzle_paths.file_for({"id": f"cryptic-{n}", "date": "2020-01-01"}).unlink()

# and every write goes through it. The write refuses what the corpus sweep
# would report, so this one is a real puzzle with its setter left empty.
real = puzzle_io.read_puzzle_file(
    next((Path(os.environ["REPO"]) / "puzzles").glob("cryptic/*/cryptic-24104.json")))
c.SOURCES = (source("fifteensquared", "fifteensquared", setter="Tramp",
                    answers={entry_id(e): e["solution"] for e in real["entries"]}),)
path = fetch_puzzle.puzzle_path("cryptic", 24104)
path = puzzle_write.write_puzzle_file(path, {**real, "setter": None}, generator="tools/fetch_puzzle.py")
print("WRITE_PATH", puzzle_io.read_puzzle_file(path)["setter"])

# but only into the corpus: a fixture written elsewhere is left as it came
elsewhere = tmp / "fixtures"
elsewhere.mkdir()
puzzle_write.write_puzzle_file(elsewhere / "cryptic-24104.json", {**real, "setter": None},
                               generator="tools/fetch_puzzle.py")
print("FIXTURE", repr(puzzle_io.read_puzzle_file(elsewhere / "cryptic-24104.json").get("setter")))

# a cold fill against the blog, before it is written: PEIR v PEER is in an
# unchecked cell, so only the blog can refuse it; BAT is ruled out by the
# fill's own 2-down, so the blog misparsed and the fill stands.
import apply_solution
blank = lambda p: {**p, "entries": [{**e, "solution": None} for e in p["entries"]]}
peer = source("fifteensquared", "fifteensquared", answers={**AGREED_ANSWERS, "7-across": "PEER"})
print("COLD_DISAGREES", *apply_solution.check_sources(
    blank(unchecked), {**AGREED_ANSWERS, "7-across": "PEIR"}, [peer]))
print("COLD_AGREES", len(apply_solution.check_sources(
    blank(unchecked), {**AGREED_ANSWERS, "7-across": "PEER"}, [peer])))
print("COLD_MISPARSE", len(apply_solution.check_sources(
    blank(grid), {**AGREED_ANSWERS, "1-across": "CAR", "1-down": "COX", "2-down": "RUN"},
    [source("fifteensquared", "fifteensquared",
            answers={**AGREED_ANSWERS, "1-across": "BAT", "1-down": "COX", "2-down": "RUN"})])))

# and a puzzle with no grid is not read against anything
gridless = {"id": "cryptic-502", "series": "cryptic", "number": 502, "setter": "",
            "entries": [{"number": 1, "direction": "across", "solution": "CAR"}]}
# fifteensquared's own posts, read off a stub cache: a word from a row's
# wordplay is no answer, two rows under one number say nothing, and a post
# about another grid is no record at all.
posts = tmp / "posts"
posts.mkdir()
c.FIFTEENSQUARED_POSTS = posts
row = "<tr><td>{}</td><td>{}</td><td>{}</td></tr>".format
agreed_rows = "".join(row(n, f"<b>{a}</b>", "a clue") for n, a in
                      ((20, "SUN"), (21, "HAT"), (22, "PEN"), (23, "OAK")))
blog_grid = puzzle("cryptic-501", AGREED + [light(1, "across", 0, 0, "BAT"),
                                            light(1, "down", 0, 0, "BOX")])
for pid, body in ((1, agreed_rows + row(1, "<b>BATS</b>", "<b>CAR</b> reversed")
                   + "<p>Down</p>" + row(1, "COX", "a clue") + row(1, "see above", "")),
                  (2, row(20, "<b>MOP</b>", "") + row(21, "<b>RIG</b>", ""))):
    (posts / f"{pid}.json").write_text(json.dumps({
        "title": {"rendered": "Guardian 501"}, "link": f"post-{pid}",
        "content": {"rendered": "<p>Across</p><table>" + body + "</table>"}}))
c._posts["ids"] = {"cryptic-501": [1, 2]}
print("BLOG_POSTS", [r.url for r in c.fifteensquared(blog_grid)],
      [r.url for r in c.fifteensquared.every(blog_grid)])
print("BLOG_ROWS", sorted(f"{n}-{d}" for r in c.fifteensquared(blog_grid) for (n, d) in r.answers
                          if n < 20) or None)
print("GRIDLESS", c.corroborate(gridless, [source("f", "fifteensquared", setter="Tramp")]) is gridless)'''

TMP = Path(tempfile.mkdtemp())
try:
    proc = subprocess.run(
        [sys.executable, "-"], input=PROG, text=True, capture_output=True, cwd=REPO,
        env={**os.environ, "TMP": str(TMP), "REPO": str(REPO), "PYTHONPATH": str(REPO / "tools")})
    out = proc.stdout.rstrip("\n")
    stderr = proc.stderr
    if "GRIDLESS" not in out:
        print("the script died:")
        print(stderr)
        sys.exit(1)

    def field(key):
        # the rest of every line whose first word is key, like the awk it replaces
        vals = []
        for ln in out.split("\n"):
            parts = ln.split()
            if parts and parts[0] == key:
                vals.append(" ".join(parts[1:]))
        return "\n".join(vals)

    print('the rules, each deciding a case')
    same("grid: the source's answer that agrees with its crossers wins",
         field('GRID'), 'grid CAR')
    same('grid: disputed crossers are solved together',
         field('JOINT'), 'grid COX')
    same('and the file is written with the winner',
         field('WRITTEN'), 'CAR')
    same('votes: two origins beat one',
         field('VOTES'), 'votes PEER')
    same('copies of one origin are one vote, so rank decides',
         field('COPIES'), 'rank PEIR')
    same("rank: the paper's setter stands against one blog",
         field('RANK'), 'rank Paul')
    same('sequence: the date the neighbours allow wins',
         field('SEQUENCE'), 'sequence 2020-01-02')
    same('enumeration: the clue that counts the light wins',
         field('ENUMERATION'), 'enumeration Motor (3)')
    same("unresolved: the primary's answer is kept, nothing raised",
         field('UNRESOLVED'), 'SAWS')
    same('and it is said loudly, naming both candidates',
         str(stderr.count('no rule settles timesquick-700 18-across answer: SAWS from primary; SOWN from georgeho:times_xwd_times')), '1')
    print('fill, and nothing else')
    same('an empty setter is filled',
         field('FILL_SETTER'), 'Tramp')
    same('a blank clue is filled',
         field('FILL_CLUE'), 'Motor (3)')
    same('but never from the origin the primary already read',
         field('SAME_ORIGIN'), 'None')
    same('no second source: unchanged, no ledger entry',
         field('ALONE'), 'True True')
    same('a record about another grid is ignored',
         field('MISFILED'), '0')
    print('known-wrong keys and normalising')
    same("a source repeating the paper's known error is no dispute",
         field('KNOWN_WRONG'), '0')
    same("a file carrying the paper's error is corrected on write",
         field('CORRECTED'), 'GETSREADY')
    same('case, hyphens, accents, alternatives',
         field('LETTERS'), 'GETSREADY DETENTE None')
    same('a linked answer on its first light agrees with the lights it spans',
         field('LINKED'), '0')
    same('blog titles name our puzzles, and only ours',
         field('TITLES'), 'quiptic-1357 indysunday-1127 None timesquick-1575 sundaytimes-4589 mephisto-2958')
    same('the day of a date in a title is no puzzle number',
         field('DATED'), 'None None independent-8865 indysunday-1038 everyman-3906')
    same("bigdave44 titles name the Telegraph's four, and no reader's puzzle",
         field('BIGDAVE'), 'telegraph-29673 toughie-443 sundaytel-3151 sundaytough-1 None None None None')
    same("the Times blog's Club and TLS titles name ours",
         field('CLUB'), 'timesclub-20212 tls-1163')
    same('blog titles name setters, and a month is not one',
         field('SETTERS'), 'Brendan Tack None Glow-worm')
    print('a cold solve against the blog')
    same('a fill the blog disagrees with is refused, naming both answers',
         field('COLD_DISAGREES')[:59], '7-across: the fill has PEIR, but fifteensquared gives PEER.')
    same('a fill the blog agrees with passes',
         field('COLD_AGREES'), '0')
    same("a blog answer the fill's crossings rule out does not refuse it",
         field('COLD_MISPARSE'), '0')
    print("fifteensquared's posts")
    same('a post about another grid is no record; .every still lists it',
         field('BLOG_POSTS'), "['post-1'] ['post-1', 'post-2']")
    same('a wordplay word that fills the light, or a number two rows share, is no answer',
         field('BLOG_ROWS'), 'None')
    print('the ledger and the write path')
    same('the ledger names the rule for each',
         field('LEDGER'), 'grid unresolved filled')
    same('write_puzzle_file corroborates every write to the corpus',
         field('WRITE_PATH'), 'Tramp')
    same('and no write anywhere else',
         field('FIXTURE'), 'None')
    same('a puzzle with no grid is left alone',
         field('GRIDLESS'), 'True')
    print('no posts manifest (a CI runner)')
    import corroborate as c, media_manifest, post_index
    was = media_manifest.DIR
    media_manifest.DIR = Path(TMP) / "no-manifest"
    post_index.forget(); c._posts.clear()
    try:
        same('fifteensquared yields nothing, not SystemExit',
             c.fifteensquared({"id": "guardian-cryptic-1", "series": "guardian-cryptic",
                               "entries": []}), [])
        same('and the index is empty', post_index.entries(c.FIFTEENSQUARED_POSTS), {})
    finally:
        media_manifest.DIR = was
        post_index.forget(); c._posts.clear()
finally:
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)

print("corroborate: all checks passed" if len(fails) == 0 else f"corroborate: {len(fails)} FAILED")
sys.exit(1 if fails else 0)
