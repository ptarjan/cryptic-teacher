import json
p = json.load(open('puzzles/listener/1996/listener-3367.json'))
print({k: v for k, v in p.items() if k not in ('entries', 'unclued', 'preamble', 'bars')})
d = json.load(open('tools/data/diagnosed_misses.json'))
d = d.get('misses', d)
print(d.get('listener-3367'))
e = [e for e in p['entries'] if (e['number'], e['direction']) in ((8, 'down'), (21, 'across'))]
print(json.dumps(e, indent=1))
