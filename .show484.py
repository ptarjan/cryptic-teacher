import json
d = json.load(open("puzzles/listener/1939/listener-484.json"))
for k in d:
    if k not in ("entries", "grid"):
        print(k, "=", json.dumps(d[k], ensure_ascii=False)[:1800])
for e in d["entries"]:
    if (e["number"], e["direction"]) in ((38, "across"), (20, "down"), (29, "down"), (14, "across")):
        print(json.dumps(e, ensure_ascii=False)[:2500])
    else:
        print(e["number"], e["direction"], e["clue"].get("text"), "|", e.get("solution"))
