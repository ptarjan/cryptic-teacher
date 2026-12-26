#!/usr/bin/env python3
# Does the i Paper's bundle convert, and who decides its number and setter?
#
#     python3 tests/test_fetch_ipaper.py
#
# The feed prints neither a number nor a setter. The number is counted six a
# week from series.py's knownIssue; a fifteensquared post that writes up the
# same grid overrides both, and a post about another grid must not. Runs from
# the saved 28 Nov 2026 bundle (the cryptic only), never the network.
import json
import os
import sys
from datetime import date
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import fetch_ipaper as fi
import series

BUNDLE = json.load(open("tests/fixtures/ipaper-2026-11-28.json", encoding="utf-8"))
DAY = date(2026, 11, 28)
ANSWERS = [e["answer"] for e in fi.game(BUNDLE)["hor"] + fi.game(BUNDLE)["ver"]]


def post(title, answers):
    body = "".join(f"<p>1a Some clue (5) <b>{a}</b> — wordplay</p>" for a in answers)
    return {"title": {"rendered": title}, "content": {"rendered": body}, "link": "https://example/"}


failures = []


def check(what, got, want):
    if got != want:
        failures.append(f"{what}: got {got!r}, want {want!r}")


# The count: Monday to Saturday, nothing on a Sunday.
check("known issue", series.counted_issue("ipaper", DAY), 4934)
check("a Sunday prints none", series.counted_issue("ipaper", date(2026, 11, 29)), None)
check("the Monday after", series.counted_issue("ipaper", date(2026, 11, 30)), 4935)
check("a week on", series.counted_issue("ipaper", date(2026, 12, 5)), 4940)
check("the day before", series.counted_issue("ipaper", date(2026, 11, 27)), 4933)

check("Christmas Day prints none", series.counted_issue("ipaper", date(2026, 12, 25)), None)
check("Boxing Day follows Christmas Eve", series.counted_issue("ipaper", date(2026, 12, 26)), 4957)

# No post: the count, no setter.
p = fi.convert(BUNDLE, DAY)
check("id on the count", p["id"], "ipaper-4934")
check("no setter without a post", p["setter"], None)
check("entries", len(p["entries"]), 28)
one = next(e for e in p["entries"] if e["number"] == 1 and e["direction"] == "across")
check("1ac", (one["solution"], one["length"], one["position"], one["clue"]["enumeration"]),
      ("BACKTOTHEFUTURE", 15, {"x": 0, "y": 0}, "4,2,3,6"))
check("1ac separators", one["clue"]["separators"],
      [{"at": 4, "mark": ","}, {"at": 6, "mark": ","}, {"at": 9, "mark": ","}])
down8 = next(e for e in p["entries"] if e["number"] == 8 and e["direction"] == "down")
check("8dn position", down8["position"], {"x": 14, "y": 0})

# The post for this grid names the setter, and its number wins over the count.
p = fi.convert(BUNDLE, DAY, [post("The i Paper Cryptic Crossword 4934 by eimi", ANSWERS)])
check("blog setter", (p["id"], p["setter"]), ("ipaper-4934", "eimi"))
p = fi.convert(BUNDLE, DAY, [post("The i Paper Cryptic Crossword 4,936 by eimi", ANSWERS)])
check("blog number wins", p["id"], "ipaper-4936")

# A post about another grid is not this puzzle's.
p = fi.convert(BUNDLE, DAY, [post("The i Paper Cryptic Crossword 4935 by Phi",
                                  ["AGENT", "DECODED", "ANYOLDHOW"])])
check("another grid's post ignored", (p["id"], p["setter"]), ("ipaper-4934", None))

p = fi.convert(BUNDLE, DAY, [post("The i Paper 4,934/Eccles", ANSWERS)])
check("a slash title names the setter", (p["id"], p["setter"]), ("ipaper-4934", "Eccles"))

# The feed's own creator is the setter until a post says otherwise.
named = json.loads(json.dumps(BUNDLE))
fi.game(named)["creator"] = "Nimrod"
check("feed creator", fi.convert(named, DAY)["setter"], "Nimrod")
check("post over creator", fi.convert(named, DAY, [post("The i Paper 4934 by eimi", ANSWERS)])["setter"], "eimi")

# An answer the feed left blank files unanswered, at its enumeration's length.
blank = json.loads(json.dumps(BUNDLE))
fi.game(blank)["hor"][0]["answer"] = ""
light = next(e for e in fi.convert(blank, DAY)["entries"] if e["number"] == 1 and e["direction"] == "across")
check("blank answer", (light["solution"], light["length"]), (None, 15))

# A linked answer the feed gives as its first light alone, with the whole count:
# the second light comes back from the grid's symmetry, answered or not.
across = fi.game(BUNDLE)["hor"]
i, first, second = next(
    (i, a, b) for i, a in enumerate(across) for b in across[i + 1:i + 2]
    if a["r"] == b["r"] and int(a["r"]) != (int(fi.game(BUNDLE)["rows"]) + 1) // 2
    and int(a["c"]) + len(fi.letters(a["answer"])) + 1 == int(b["c"]))
words = [fi.letters(first["answer"]), fi.letters(second["answer"])]
for answer in ("", words[0] + words[1]):
    linked = json.loads(json.dumps(BUNDLE))
    fi.game(linked)["hor"][i].update(answer=answer, len=str(len(words[0] + words[1])))
    del fi.game(linked)["hor"][i + 1]
    p = fi.convert(linked, DAY)
    by_id = {f"{e['number']}-{e['direction']}": e for e in p["entries"]}
    ids = [f"{c['nb']}-across" for c in (first, second)]
    head, tail = (by_id.get(k, {}) for k in ids)
    check("linked group", head.get("group"), ids)
    check("linked lengths", [head.get("length"), tail.get("length")], [len(w) for w in words])
    check("linked pointer", tail.get("clue", {}).get("text"), f"See {first['nb']}")
    check("linked answers", [head.get("solution"), tail.get("solution")], words if answer else [None, None])

# Sundays and the reprint days before the switch are not filed.
check("Sunday skipped", fi.convert(BUNDLE, date(2026, 11, 29)), None)
check("reprint day skipped", fi.convert(BUNDLE, date(2026, 11, 27)), None)

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("ok")
