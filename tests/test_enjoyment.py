#!/usr/bin/env python3
# A puzzle's enjoyment rating is what solvers said of it, and none where they
# said too little (tools/enjoyment.py); tools/enjoyment_gather.py reads it.
#
#     python3 tests/test_enjoyment.py
import _path  # puts tools/ on sys.path
import datetime
import json
import random
import sys

import enjoyment as E
import enjoyment_gather as G

fails = 0


def check(name, ok, got=""):
    global fails
    fails += not ok
    print("ok  " if ok else "FAIL", name, "" if ok else got)


# --- stars: against the reviewer's own average ---
# Two reviewers, one a star kinder than the other, each giving a spread round their own usual.
usual = [-1] * 15 + [0] * 30 + [1] * 15
stars = {"toughie": {str(n): [["kind", 4 + d]] for n, d in enumerate(usual, 1)}}
stars["toughie"].update({str(n): [["stern", 2 + d]] for n, d in enumerate(usual, 101)})
stars["toughie"].update({"200": [["kind", 4]], "201": [["stern", 4]], "202": [["kind", 2]]})
got = E.ratings({"stars": stars})
check("four stars from someone who usually gives four is only average", got["toughie-200"] == "average", got["toughie-200"])
check("four from someone who usually gives two is loved", got["toughie-201"] == "loved", got["toughie-201"])
check("two from someone who usually gives four is mixed", got["toughie-202"] == "mixed", got["toughie-202"])
check("the bands, most enjoyed first", E.BANDS == ("loved", "liked", "average", "mixed"), E.BANDS)
cuts = [(1.0, "loved"), (0.9, "loved"), (0.89, "liked"), (0.67, "liked"), (0.66, "average"), (0.34, "average"),
        (0.33, "mixed"), (0.0, "mixed")]
check("the top tenth is loved, the rest of the top third liked, the middle third average, the bottom third mixed",
      all(E.band(s) == w for s, w in cuts), [(s, E.band(s)) for s, _ in cuts])
two = E.star_scores({"toughie": {"1": [["a", 5]], "2": [["a", 5], ["b", 5]], "3": [["a", 1]], "4": [["b", 1]]}})
check("two reviewers are trusted more than one", two["toughie-2"][1] > two["toughie-1"][1], two)
check("a puzzle nobody starred has no rating", "toughie-999" not in got)

# --- comments: praise above usual, and only where there is enough of it ---
rnd = random.Random(1)


def said(n, p):
    return [n, sum(rnd.random() < p for _ in range(n))]


def series(spread, n=60):
    return {str(i): said(n, rnd.uniform(0.3 - spread, 0.3 + spread)) for i in range(1, 301)}


real = series(0.25)
real.update({"900": [60, 45], "901": [60, 0], "902": [2, 2]})
got = E.ratings({"comments": {"times": real}})
check("a puzzle far more praised than usual is loved", got.get("times-900") == "loved", got.get("times-900"))
check("one nobody praised is mixed", got.get("times-901") == "mixed", got.get("times-901"))
check("two glowing comments rate nothing", "times-902" not in got, got.get("times-902"))
noise = E.ratings({"comments": {"timesjumbo": series(0.0, n=5)}})
check("a series whose comments are chance is not rated", len(noise) < 15, len(noise))
few = {k: v for k, v in list(real.items())[:E.SERIES_MIN - 1]}
check("a series too small to measure its noise is not rated", not E.ratings({"comments": {"times": few}}))
check("no data, no ratings", E.ratings({}) == {})

# --- one scale: the standing is among every paper's puzzles together ---
flat = series(0.12)                      # a paper whose puzzles differ little, on the same blog
both = E.ratings({"comments": {"times": real, "timesquick": flat}})
loved = {s: sum(v == "loved" for p, v in both.items() if p.startswith(s + "-")) for s in ("times", "timesquick")}
check("a paper whose puzzles hardly differ has few loved ones", loved["timesquick"] * 3 < loved["times"], loved)
share = {b: sum(v == b for v in both.values()) / len(both) for b in E.BANDS}
check("over all rated puzzles the bands are a tenth, the rest of a third, and two thirds",
      all(abs(share[b] - w) < .03 for b, w in zip(E.BANDS, (.1, .233, .333, .333))), share)
standing = E.scores({"comments": {"times": real}})
check("a score is the share of rated puzzles below it", all(0 < v < 1 for v in standing.values())
      and max(standing, key=standing.get) == "times-900", max(standing, key=standing.get))
level, E.LEVEL = E.LEVEL, {"timesquick": -5}
check("a paper's level moves all of it", all(v != "loved" for p, v in E.ratings(
    {"comments": {"times": real, "timesquick": flat}}).items() if p.startswith("timesquick-")))
E.LEVEL = level

# --- Cracking the Cryptic: moves a puzzle the way they spoke, and can rate one alone ---
base = E.enjoyed({"comments": {"times": real}})


def filmed(*said, pid="times-900"):
    s, n = pid.split("-")
    return E.enjoyed({"comments": {"times": real}, "ctc": {s: {n: list(said)}}}).get(pid)


check("praise lifts a puzzle even the readers loved, raves lift it more, a complaint lowers it",
      filmed(-1, 0) < base["times-900"] < filmed(0, 1) < filmed(1, 0) < filmed(2, 0) < filmed(2, 4),
      [base["times-900"], filmed(0, 1), filmed(1, 0), filmed(2, 0)])
check("saying nothing changes nothing", filmed(0, 0) == base["times-900"])
check("praised clues count for no more than a verdict's step", filmed(0, 9) == filmed(1, 0), (filmed(0, 9), filmed(1, 0)))
check("a verdict rates a puzzle too few readers wrote about", filmed(2, 0, pid="times-902") == 2 * E.MIN_TRUST, filmed(2, 0, pid="times-902"))
check("and counts for more there than where readers spoke", filmed(2, 0, pid="times-902") > filmed(2, 0) - base["times-900"])
check("a praised clue alone does not", filmed(0, 3, pid="times-902") is None)
moments = {"videos": [{"video": "a", "puzzle": "times-1"}, {"video": "b", "puzzle": "times-1"}, {"video": "c", "puzzle": None},
                      {"video": "d", "puzzle": "times-2"}, {"video": "e", "puzzle": "times-3"}],
           "moments": [{"id": f"{v}@{i}", "video": v, "entry": e and {"number": e, "direction": "down"}}
                       for i, (v, e) in enumerate([("a", 12), ("a", 3), ("b", 3), ("a", None), ("c", 4), ("d", 5), ("e", 6)])]}
reasons = {"a@0": {"verdict": "praise"}, "a@1": {"verdict": "none"}, "b@2": {"verdict": "praise"}, "a@3": {"verdict": "praise"},
           "c@4": {"verdict": "praise"}, "d@5": {"verdict": "dislike"}, "e@6": {"verdict": "praise"}}
got = G.ctc_tables(moments, reasons, {"a": [0, ""], "b": [2, "what a puzzle"], "d": [0, ""]})
check("two videos of a puzzle are one; a filmed puzzle they said nothing of, and an unjudged video, count for nothing",
      got == {("enjoyment", "ctc"): {"times": {"1": [2, 2]}}, ("picks", "crackingthecryptic"): {"times": {"1": ["3-down", "12-down"]}}}, got)
low, high = E.trust(5, 0.05), E.trust(50, 0.05)
check("more comments are trusted more", 0 < low < E.MIN_TRUST < high < 1, (low, high))

# --- the committed file ---
data = E.load()
check("the committed file is written as dump() writes it",
      G.dump(data) == E.DATA.read_text(encoding="utf-8"))
check("only series whose stars mean something are kept", set(data["stars"]) <= set(E.STAR_SERIES))
check("the committed file rates each band", set(E.ratings(data).values()) == set(E.BANDS))
check("it carries Cracking the Cryptic's view", all(len(v) == 2 and v[0] in (-1, 0, 1, 2) for s in data["ctc"].values() for v in s.values()))
check("the file stays small enough to ship", E.DATA.stat().st_size < 512 * 1024)

# --- reading a review ---
DAY = datetime.date(2012, 5, 3)


def review(title, head):
    return G.review(title, head, DAY)


check("stars read plainly, as a range and with a plus",
      [G.stars_in(t) for t in ("***", "***/****", "***+", "", "*******")] == [3, 3.5, 3.5, None, None])
HEAD = ("Toughie No 777 by Elgar Hints and tips by Dutch + + + + + + + + + + BD Rating - "
        "Difficulty **** - Enjoyment ***** Hello.")
check("the reviewer is the one who wrote the hints, not the setter",
      review("Toughie 777", HEAD) == ("toughie", 777, "dutch", 5), review("Toughie 777", HEAD))
BARE = "Toughie No 777 by Elgar BD Rating - Difficulty **** - Enjoyment *** Hello."
check("an unsigned review belongs to whoever had that day that year",
      review("Toughie 777", BARE) == ("toughie", 777, "toughie Thu 2012", 3), review("Toughie 777", BARE))
check("a daily's stars are left out",
      review("DT 27000", "Daily Telegraph No 27000 BD Rating - Difficulty ** - Enjoyment ****") is None)
reviews = [("toughie", 1, "dutch", 4, DAY), ("toughie", 1, "toughie Thu 2012", 4, DAY),
           ("toughie", 2, "dutch", 5, DAY)]
filed = G.file_reviews(reviews, {"toughie-1": DAY, "toughie-2": DAY - datetime.timedelta(days=400)})
check("a signed review stands over the unsigned post, and a wrong number is dropped",
      filed == {"toughie": {"1": [["dutch", 4]]}}, filed)

# --- reading a comment ---
for text in ("A really enjoyable puzzle, thanks to both.", "Lovely stuff today.", "Great fun, 14 minutes."):
    check(f"praise: {text}", G.praises(text))
for text in ("I didn't really enjoy this one.", "Not much fun at all.", "25 minutes, held up by the NE corner."):
    check(f"no praise: {text}", not G.praises(text))
check("dump() round-trips", json.loads(G.dump(data)) == data)

# --- the Guardian daily, from fifteensquared: one say a person ---
check("a quoted comment is not the quoter's own words",
      G.fifteen_text("<blockquote>Great fun</blockquote><p>Not for me, too hard.</p>") == "Not for me, too hard.",
      G.fifteen_text("<blockquote>Great fun</blockquote><p>Not for me, too hard.</p>"))
thread = [("ann", "A really enjoyable puzzle, thanks."), ("bob", "Too hard for me, gave up on the SE."),
          ("ann", "Not much to add to my earlier comment."), ("cat", "Thanks"), ("dee", "Great fun, lots of laughs.")]
check("each person counts once, praise from any of their comments stands, a short comment is left out",
      G.praised_by_person(thread) == [3, 2], G.praised_by_person(thread))
check("only the Guardian daily is rated from fifteensquared", G.FIFTEEN_HEARTS == ("cryptic",) and "cryptic" in G.FIFTEEN_SERIES)
guardian = {"cryptic": {str(i): said(40, rnd.uniform(0.05, 0.6)) for i in range(1, 301)}}
guardian["cryptic"]["900"] = [40, 38]
got = E.ratings({"fifteensquared": guardian})
check("a Guardian puzzle its commenters praised far above usual is loved", got.get("cryptic-900") == "loved", got.get("cryptic-900"))
check("the committed file carries the Guardian daily", any(k.startswith("cryptic-") for k in E.ratings(data)))

# --- the Telegraph daily, from Big Dave's readers: their own stars, or else whether they praised it ---
for text, want in (("Great puzzle, 2*/4* for me", 4), ("**/****", 4), ("2/3.5* overall", 3.5), ("4* for enjoyment today", 4),
                   ("I only finished 3/4 of it", None), ("Liked 12/18a best", None), ("Not a 2* puzzle, more a 3*", None)):
    check(f"a reader's enjoyment stars in {text!r}", G.reader_stars(text) == want, G.reader_stars(text))
got = G.reader_table({"telegraph-1": {"ann": ["Great fun, lots of laughs today."], "bob": ["2*/5*"], "cat": ["Thanks"]},
                      "telegraph-2": {"bob": ["3*/1*"], "ann": ["Too hard for me, gave up on the SE."]}})
check("a person who gives stars counts by them, above or below their usual, and not as praise as well; no name is kept",
      got == {"telegraph": {"1": [1, 1, 1, 2, 4], "2": [1, 0, 1, -2, 4]}}, got)


def starred(n, mean):
    given = [rnd.gauss(mean, 0.8) for _ in range(n)]
    return [n, sum(given), sum(x * x for x in given)]


readers = {}
for i in range(1, 301):
    q = rnd.uniform(0.15, 0.65)
    readers[str(i)] = said(30, q) + starred(8, 2 * (q - 0.4))
readers.update({"900": [30, 29] + starred(8, 1.5), "901": [1, 1, 0, 0, 0], "902": [30, 1] + starred(8, -1.5)})
got = E.ratings({"bigdave": {"telegraph": readers}})
check("a daily its readers starred and praised far above usual is loved, one far below mixed, one comment rates nothing",
      (got.get("telegraph-900"), got.get("telegraph-902"), got.get("telegraph-901")) == ("loved", "mixed", None), got.get("telegraph-900"))
more, less = (E.reader_scores({"telegraph": {**readers, "900": v}})["telegraph-900"][1]
              for v in (readers["900"], readers["900"][:2] + [0, 0, 0]))
check("stars add to the trust of what was written", more > less, (more, less))
check("only the series that passed is read", G.BIGDAVE_HEARTS == ("telegraph",) and set(data["bigdave"]) == {"telegraph"})

# --- a Times post found by the number in its title ---
for title, want in (("Times 28,123 – Some title", "times-28123"), ("Times 26369: Taking A Bath", "times-26369"),
                    ("Saturday Times 24119  (10th Jan)", "times-24119"), ("23,582 – Puzzle protocol?", "times-23582"),
                    ("Sunday Times Cryptic 4801, by David McLean", "sundaytimes-4801"), ("ST 4226 (Sun 27 May) – Artful", "sundaytimes-4226"),
                    ("Quick Cryptic no 57 by Joker", "timesquick-57"), ("Times Jumbo Cryptic 1197", None),
                    ("Mephisto 3000", None), ("Times Listener 4800", None), ("A post about nothing", None)):
    check(f"the title {title!r} names {want}", G.title_puzzle(title) == want, G.title_puzzle(title))
check("answers named: five letters or more, in any case, spaced or run together",
      G.answers_named(["THROWAWAY", "PLOUGHSHARE", "ROTA", "ZEBRA"], "I liked throw away and Plough-share. ROTA too, and zebra") == 3)
check("answers named: not inside a longer word", G.answers_named(["SHARE"], "PLOUGHSHARE") == 0)

SOLUTIONS = ["ALPHABET", "BRAVERY", "CHARLIE", "DELTA", "ECHO", "FOXTROT"]


def tmp_puzzles(root, pids):
    from pathlib import Path
    out = {}
    for pid in pids:
        out[pid] = Path(root) / f"{pid}.json"
        out[pid].write_text(json.dumps({"entries": [{"solution": s} for s in SOLUTIONS]}), encoding="utf-8")
    return out


import tempfile
with tempfile.TemporaryDirectory() as tmp:
    held = tmp_puzzles(tmp, ["times-1", "times-2", "times-3"])
    thread = ["ALPHABET and BRAVERY were fun", "charlie was the last in", "nothing else"]
    texts = {10: thread, 11: ["no answers here"] * 5, 12: thread + ["delta"], 13: thread[:2]}
    got = G.title_joins({10: "times-1", 11: "times-2", 12: "times-3", 13: "times-3"}, held, texts)
    check("a title join stands with three of the puzzle's answers in the thread; one with none does not",
          10 in got and got[10] == "times-1" and 11 not in got, got)
    check("of two posts naming one puzzle the one with more comments is its own", got.get(12) == "times-3" and 13 not in got, got)
    check("two answers are not enough", G.title_joins({10: "times-1"}, held, {10: ["ALPHABET BRAVERY"]}) == {})

# --- setters' fans: unrated puzzles whose setter's other puzzles were mostly loved or liked ---
def fan_row(pid, year, setter="Paul", series="cryptic"):
    return {"id": pid, "series": series, "date": f"{year}-06-01", "setter": setter}


fan_rows = [fan_row(f"cryptic-{n}", 2000 + n) for n in range(1, 13)]   # 2001..2012, one setter
fan_rows += [fan_row("cryptic-30", 2030), fan_row("cryptic-31", 2012)]  # 2030 is far outside the window
joy = {f"cryptic-{n}": "loved" for n in range(1, 11)}                   # ten rated, all loved
joy["cryptic-11"] = "mixed"
got = E.setter_fans(fan_rows, joy)
check("an unrated puzzle whose setter has ten rated puzzles in the window, all loved, is flagged",
      got.get("cryptic-12") == [10, 11], got)
check("a rated puzzle is not flagged", "cryptic-1" not in got and "cryptic-11" not in got, got)
check("a puzzle more than twelve years past the rated ones is not flagged", "cryptic-30" not in got, got)
check("the window runs either side: a puzzle before the rated ones is flagged too",
      E.setter_fans([fan_row("cryptic-0", 2000)] + fan_rows, joy).get("cryptic-0") == [10, 11])
few = {f"cryptic-{n}": "loved" for n in range(1, 10)}
check("a setter with nine rated puzzles flags nothing", E.setter_fans(fan_rows, few) == {})
split = {f"cryptic-{n}": "loved" if n <= 5 else "average" for n in range(1, 11)}
check("a setter whose rated puzzles are half loved or liked flags nothing", E.setter_fans(fan_rows, split) == {})
nameless = [fan_row(f"cryptic-{n}", 2000 + n, setter="") for n in range(1, 13)]
check("a puzzle with no named setter is not flagged", E.setter_fans(nameless, joy) == {})
quick = [fan_row(f"quick-{n}", 2000 + n, series="quick") for n in range(1, 13)]
check("a Quick puzzle is not flagged", E.setter_fans(quick, {f"quick-{n}": "loved" for n in range(1, 11)}) == {})
check("a Toughie is flagged",
      E.setter_fans([fan_row(f"toughie-{n}", 2000 + n, series="toughie") for n in range(1, 13)],
                    {f"toughie-{n}": "liked" for n in range(1, 11)}).get("toughie-12") == [10, 10])

print(f"\n{fails} failure(s)")
sys.exit(fails > 0)
