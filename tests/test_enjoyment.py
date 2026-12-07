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
stars = {"toughie": {str(n): [["kind", 4]] for n in range(1, 61)}}
stars["toughie"].update({str(n): [["stern", 2]] for n in range(61, 121)})
stars["toughie"].update({"200": [["kind", 4]], "201": [["stern", 4]], "202": [["kind", 2]]})
got = E.ratings({"stars": stars})
check("four stars from someone who always gives four is only average", got["toughie-200"] == "average", got["toughie-200"])
check("four from someone who usually gives two is loved", got["toughie-201"] == "loved", got["toughie-201"])
check("two from someone who usually gives four is mixed", got["toughie-202"] == "mixed", got["toughie-202"])
check("the bands, most enjoyed first", E.BANDS == ("loved", "liked", "average", "mixed"), E.BANDS)
cuts = [(1.0, "loved"), (0.99, "liked"), (E.LIKED_CUT, "liked"), (E.LIKED_CUT - 0.01, "average"), (0.0, "average"),
        (-E.LIKED_CUT + 0.01, "average"), (-E.LIKED_CUT, "mixed"), (-2.0, "mixed")]
check("a score is loved from 1, liked above a third, mixed below minus a third, else average",
      all(E.band(s) == w for s, w in cuts), [(s, E.band(s)) for s, _ in cuts])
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
low, high = E.trust(5, 0.05), E.trust(50, 0.05)
check("more comments are trusted more", 0 < low < E.MIN_TRUST < high < 1, (low, high))

# --- the committed file ---
data = E.load()
check("the committed file is written as dump() writes it",
      G.dump(data) == E.DATA.read_text(encoding="utf-8"))
check("only series whose stars mean something are kept", set(data["stars"]) <= set(E.STAR_SERIES))
check("the committed file rates each band", set(E.ratings(data).values()) == set(E.BANDS))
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

print(f"\n{fails} failure(s)")
sys.exit(fails > 0)
