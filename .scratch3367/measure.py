"""How often a one-letter-misprint light in no word list has a listed rival that no sound crossing rules out."""
import sys, json, glob
sys.path[:0] = ['tools']
import apply_solution as A
import wordplay
from apply_solution import groups, entry_id, held_letters, normalise
lex, known = wordplay._lexicon_words(), A._known_words()
words = {}
for w in lex | known:
    if w.isalpha():
        words.setdefault(len(w), []).append(w)


def scan(p, fill, froms):
    spots = {entry_id(e): groups.cells(e) for e in p['entries']}
    slip = {}    # square -> lights misprinted there
    subs = {}
    for eid, whole in froms.items():
        a = fill.get(eid) or ''
        if len(a) == len(whole) == len(spots[eid]) and a.isalpha():
            d = [i for i in range(len(a)) if a[i] != whole[i]]
            if len(d) == 1:
                subs[eid] = d[0]
                slip.setdefault(spots[eid][d[0]], set()).add(eid)
    at = {}
    for eid, cs in spots.items():
        if fill.get(eid):
            for c in cs:
                at.setdefault(c, set()).add(eid)
    out = []
    for eid, i in subs.items():
        whole, a = froms[eid], fill[eid]
        if len(whole) < 4 or whole in lex or not whole.isalpha():
            continue
        free = [not (at[c] - {eid} - slip.get(c, set())) for c in spots[eid]]
        r = [w for w in words[len(whole)] if w != whole and any(free[j] and w[j] != whole[j] for j in range(len(w)))
             and sum(x != y for j, (x, y) in enumerate(zip(w, a)) if not free[j]) == 1]
        if r:
            out.append((eid, whole, whole in known, sorted(r)[:12], len(r)))
    return len(subs), out


if __name__ == '__main__':
    tot = {}
    for f in sorted(glob.glob('puzzles/listener/*/*.json') + glob.glob('puzzles/genius/*/*.json') + glob.glob('puzzles/azed/*/*.json')):
        raw = open(f).read()
        if '"substitution"' not in raw:
            continue
        p = json.loads(raw)
        fill, froms = {}, {}
        for e in p.get('entries') or []:
            s = held_letters(p, e.get('solution') or '', normalise)
            fill[entry_id(e)] = s
            al = e.get('alteration') or {}
            if al.get('from') and [x.get('op') for x in al.get('steps') or []] == ['substitution']:
                froms[entry_id(e)] = held_letters(p, al['from'], normalise)
        try:
            n, out = scan(p, fill, froms)
        except Exception as x:
            print('ERR', f, repr(x))
            continue
        origin = (p.get('solutions') or {}).get('origin')
        t = tot.setdefault(origin, [0, 0, 0, 0, 0])
        t[0] += 1; t[1] += n; t[2] += len(out); t[3] += sum(not o[2] for o in out); t[4] += bool(out)
        for o in out:
            print(p['id'], origin, *o)
    print('origin: puzzles, misprinted lights, fires, fires not in known words, puzzles fired', tot)
