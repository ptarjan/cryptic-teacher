import sys, json, gzip, os
sys.path[:0] = ['tools']
import apply_solution as A
import wordplay
lex = wordplay._lexicon_words()
for w in ('ASHBIN', 'ASHPIT'):
    print(w, w in lex, w in A._known_words())
H = A._held_readings()
for k in ('REFUSE CONTAINER', 'POINT', 'CONTAINER', 'DUSTBIN'):
    print(k, sorted(H.get(k, {}).items(), key=lambda t: -t[1])[:25])
print(os.listdir('tools/data/lexicons'))
wn = json.load(gzip.open('tools/data/wordnet.json.gz', 'rt'))
print({k: (type(v).__name__, len(v)) for k, v in wn.items()})
for w in ('ashbin', 'ashpit', 'ashcan'):
    print(w, str(wn['words'].get(w) if isinstance(wn['words'], dict) else w in wn['words']))
