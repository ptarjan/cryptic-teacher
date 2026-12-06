import json, sys
sys.path.insert(0, 'tools')
import apply_solution as a
p = json.load(open('puzzles/book/2001/book-8053.json'))
fill, defs = {}, {}
for e in p['entries']:
    fill[a.entry_id(e)] = e['solution']
    for d in ((e.get('annotation') or {}).get('definitions') or [])[:1]:
        defs[a.entry_id(e)] = d['text']
defs['23-across'] = 'Pursuit'
cells = a.check_fill(p, fill)[0]
print(a.check_hidden(p, fill, defs, cells))
fill['23-across'] = 'SUIT'
print(a.check_hidden(p, fill, defs, cells))
print(a.check_hidden(p, fill, defs, cells, {'23-across': 'HUNT'}))
