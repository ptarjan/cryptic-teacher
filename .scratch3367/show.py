import json
p = json.load(open('puzzles/listener/1996/listener-3367.json'))
g = {}
for e in p['entries']:
    x, y = e['position']['x'], e['position']['y']
    a = e.get('alteration') or {}
    print(e['number'], e['direction'], (x, y), e['clue']['text'], '|', e.get('solution'), a.get('from'), e.get('answerTypo'))
    for i, c in enumerate(e.get('solution') or ''):
        k = (x + i, y) if e['direction'] == 'across' else (x, y + i)
        g.setdefault(k, set()).add(c)
for u in p['unclued']:
    for c, l in zip(u['cells'], u['solution']):
        g.setdefault((c['x'], c['y']), set()).add(l)
for y in range(13):
    print(' '.join('/'.join(sorted(g.get((x, y), '.'))) for x in range(13)))
