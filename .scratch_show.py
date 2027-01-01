import json
p = json.load(open("puzzles/listener/1994/listener-3265.json"))
print(json.dumps(p["clueGroups"]))
full = ("43-down", "49-across", "53-across", "31-down", "49-down")
for e in p["entries"]:
    i = "%s-%s" % (e["number"], e["direction"])
    rest = dict((k, v) for k, v in e.items() if k not in ("clue", "solution", "number", "direction", "position"))
    print(i, e["clue"], "|", e.get("solution"), json.dumps(rest)[:1500 if i in full else 250])
d = json.load(open("tools/data/diagnosed_misses.json"))
print(json.dumps(d["listener-3265"], indent=1))
