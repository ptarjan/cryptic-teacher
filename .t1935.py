import sys; sys.path[:0] = ['tools', 'tests']
import json
import preamble_grants as G, apply_solution as A, puzzle_schema, read_preamble
src = open('tests/test_apply_refusal.py').read()
i = src.index('# Listener 1935 tells'); j = src.index('# A scan that kept some')
exec(src[i:j], {'check': lambda n, ok: print('ok' if ok else 'FAIL', n), 'apply_solution': A})
d = json.load(open('puzzles/listener/1967/listener-1935.json'))
new = puzzle_schema.order({**d, 'preambleGrants': G.with_counted(d, G.with_squares_read(d, d['preambleGrants']))})
print(new['preambleGrants'], [p for p in puzzle_schema.validate(new) if 'preambleGrants' in p], read_preamble.refused(new))
defs = {f"{e['number']}-{e['direction']}": ((e.get('annotation') or {}).get('definitions') or [{'text': 'food-fish'}])[0]['text'] for e in d['entries']}
print('before', A.check_definitions(d, defs)); print('after', A.check_definitions(new, defs)); print(G.over_count(new))
