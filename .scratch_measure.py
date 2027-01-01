import glob, json, sys
sys.path.insert(0, "tools")
import apply_solution as S
import provenance, wordplay
from groups import entry_id
lex, known = wordplay._lexicon_words(), S._known_words()
years = sys.argv[1:]
tot = {}
for y in years:
    for path in sorted(glob.glob("puzzles/%s/*.json" % y)):
        p = json.load(open(path))
        if not isinstance(p, dict) or "entries" not in p or p.get("numeric") or "openGrid" in p:
            continue
        es = [e for e in p["entries"] if e.get("solution")]
        alt = [e for e in es if e.get("alteration")]
        if len(alt) < 3 or len(es) < len(p["entries"]) * .9:
            continue
        origin = "model" if provenance.solution_origin_from_file(p) == "model" else "keyed"
        t = tot.setdefault(origin, [0, 0, 0, 0, 0])
        t[0] += 1
        t[1] += len(es)
        hit = []
        for e in es:
            a = e["solution"]
            if (e.get("alteration") or e.get("group") or len(a) < 4 or not a.isalpha() or not e["clue"].get("text")
                    or a in lex or a in known or S.SEE_CLUE.match(e["clue"]["text"])):
                continue
            en = str(e["clue"].get("enumeration") or "").strip()
            if en:
                continue
            hit.append((entry_id(e), a, "withheld" if e.get("annotationWithheld") else "parsed" if e.get("annotation") else "bare"))
        if hit:
            t[2] += 1
            t[3] += len(hit)
            t[4] += sum(h[2] == "parsed" for h in hit)
            print(origin, p["id"], len(alt), len(es), hit[:6], len(hit))
print("origin: puzzles, answers, puzzles hit, hits, of them parsed", tot)
