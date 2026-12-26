import json

o, n = (json.load(open(f"/tmp/{k}.json")) for k in ("old", "new"))


def fns(k):
    t = open(f"/tmp/{k}.txt").read()
    return t[t.index("FUNCTIONS\n") + 10:].split()


print(f"CASES old: {len(o)} names, {sum(o.values())} asked; new: {len(n)} names, {sum(n.values())} asked")
for k in sorted(set(o) | set(n)):
    print(f"CASE {'same' if o.get(k) == n.get(k) else 'DIFF'} old={o.get(k, 0)} new={n.get(k, 0)} {k[:150]}")
print(f"FUNCTIONS old {len(fns('old'))} new {len(fns('new'))}; only old: {sorted(set(fns('old')) - set(fns('new')))}; "
      f"only new: {sorted(set(fns('new')) - set(fns('old')))}")
