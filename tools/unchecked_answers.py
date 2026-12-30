#!/usr/bin/env python3
"""List the typed answers a misread letter could hide in.

An answer typed from a picture of a solution grid is only proved where another
light crosses it. This lists the answers with a letter that no crossing light
pins down and that can be swapped for another letter to make another common
word (BOAR / SOAR), and the answers that are no known word at all.

    python3 tools/unchecked_answers.py REF ID... [--ids-file F] [--out F.tsv]

A cell is at risk when every light through it still makes a word with the other
letter there, so a checked cell counts only when its crosser is at risk there too.
Words: tools/data/lexicon.tsv (rank <= --rank) plus answers seen --seen times in
the other puzzles at REF (that is where the proper nouns and phrases come from).
"""
import argparse, collections, json, pickle, re, string, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(*args, data=None):
    return subprocess.run(["git", "-C", str(ROOT), *args], input=data,
                          capture_output=True, check=True).stdout


def read_blobs(shas):
    p = subprocess.Popen(["git", "-C", str(ROOT), "cat-file", "--batch"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for sha in shas:
        p.stdin.write((sha + "\n").encode())
        p.stdin.flush()
        size = int(p.stdout.readline().split()[2])
        yield p.stdout.read(size + 1)[:-1]
    p.stdin.close()
    p.wait()


def tree(ref):
    out = {}
    for line in git("ls-tree", "-r", ref, "puzzles").decode().splitlines():
        meta, path = line.split("\t", 1)
        if path.endswith(".json"):
            out[Path(path).stem] = (path, meta.split()[2])
    return out


def letters(s):
    return re.sub(r"[^A-Z]", "", (s or "").upper())


def corpus_answers(files, skip, cache):
    if cache and Path(cache).exists():
        return pickle.loads(Path(cache).read_bytes())
    seen = collections.Counter()
    for blob in read_blobs([sha for i, (_, sha) in files.items() if i not in skip]):
        try:
            entries = json.loads(blob).get("entries", [])
        except (ValueError, AttributeError):
            continue
        seen.update(letters(e.get("solution")) for e in entries)
    if cache:
        Path(cache).write_bytes(pickle.dumps(seen))
    return seen


def key(e):
    return f"{e['number']}-{e['direction']}"


def lights(puz):
    """Each entry with its cells and the word segments its enumeration cuts."""
    by_key = {key(e): e for e in puz["entries"]}
    out = {}
    for k, e in by_key.items():
        x, y = e["position"]["x"], e["position"]["y"]
        across = e["direction"] == "across"
        cells = [(x + i, y) if across else (x, y + i) for i in range(e["length"])]
        out[k] = {"e": e, "cells": cells, "sol": letters(e.get("solution"))}
    for k, lt in out.items():
        group = [g for g in lt["e"].get("group", [k]) if g in out] or [k]
        head = out[group[0]]["e"]
        back = lt["e"].get("backwards") or ()
        whole = "".join(out[g]["sol"][::-1 if g in back else 1] for g in group)
        offset = sum(len(out[g]["sol"]) for g in group[:group.index(k)]) if k in group else 0
        parts = [int(n) for n in re.findall(r"\d+", head["clue"].get("enumeration", ""))]
        if sum(parts) != len(whole):
            parts = [len(whole)]
        lt.update(whole=whole, offset=offset, parts=parts, head=head)
    return out


class Words:
    def __init__(self, lexicon, seen, rank, min_seen):
        self.all, self.common = set(), set()
        for line in open(lexicon):
            if line.startswith("#"):
                continue
            w, r = line.split("\t")[:2]
            self.all.add(w.upper())
            if int(r) <= rank:
                self.common.add(w.upper())
        self.all |= {w for w, n in seen.items() if n >= 2}
        self.common |= {w for w, n in seen.items() if n >= min_seen}
        self.seen = seen

    def known(self, w):
        return w in self.all

    def splits(self, w):
        return self.known(w) or any(
            self.known(w[:i]) and self.known(w[i:]) for i in range(2, len(w) - 1))


def swaps(words, lt, i):
    """{letter: word} that position i of this light could read instead."""
    pos, start = lt["offset"] + i, 0
    for n in lt["parts"]:
        if pos < start + n:
            break
        start += n
    whole, out = lt["whole"], {}
    for c in string.ascii_uppercase:
        if c == whole[pos]:
            continue
        new = whole[:pos] + c + whole[pos + 1:]
        word = new[start:start + n]
        if new in words.common or (len(word) > 2 and word in words.common):
            out[c] = new
    return out


def risks(puz, words):
    ls = lights(puz)
    through = collections.defaultdict(list)
    for k, lt in ls.items():
        if len(lt["sol"]) == lt["e"]["length"]:
            for i, cell in enumerate(lt["cells"]):
                through[cell].append((k, i))
    alts = collections.defaultdict(set)
    for uses in through.values():
        found = [swaps(words, ls[k], i) for k, i in uses]
        for c in set.intersection(*map(set, found)):
            for (k, _), f in zip(uses, found):
                alts[k].add(f[c])
    for k, lt in ls.items():
        if not lt["sol"]:
            continue
        start, noword = 0, False
        for n in lt["parts"]:
            noword |= not words.splits(lt["whole"][start:start + n])
            start += n
        unchecked = any(len(through[c]) == 1 for c in lt["cells"])
        noword = noword and unchecked and not words.known(lt["whole"])
        if alts[k] or noword:
            yield k, lt, sorted(alts[k], key=lambda w: -words.seen[w]), noword


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref")
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--ids-file")
    ap.add_argument("--out")
    ap.add_argument("--rank", type=int, default=60000)
    ap.add_argument("--seen", type=int, default=3)
    ap.add_argument("--lexicon", default=str(ROOT / "tools/data/lexicon.tsv"))
    ap.add_argument("--corpus-cache", help="pickle of corpus answer counts, made if missing")
    a = ap.parse_args()
    ids = a.ids + (Path(a.ids_file).read_text().split() if a.ids_file else [])
    files = tree(a.ref)
    seen = corpus_answers(files, set(ids), a.corpus_cache)
    words = Words(a.lexicon, seen, a.rank, a.seen)
    total = listed = 0
    out = open(a.out, "w") if a.out else sys.stdout
    for pid, blob in zip(ids, read_blobs([files[i][1] for i in ids])):
        puz = json.loads(blob)
        total += sum(1 for e in puz["entries"] if letters(e.get("solution")))
        for k, lt, alts, noword in risks(puz, words):
            listed += 1
            head = lt["head"]["clue"]
            print(pid, k, lt["sol"], ",".join((["NOWORD"] if noword else []) + alts[:6]),
                  f"{head.get('text', '')} ({head.get('enumeration', '')})", sep="\t", file=out)
    print(f"{listed} of {total} answers at risk in {len(ids)} puzzles", file=sys.stderr)


if __name__ == "__main__":
    main()
