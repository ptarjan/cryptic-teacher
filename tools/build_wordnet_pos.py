#!/usr/bin/env python3
"""Write tools/data/wordnet_pos.json.gz: the parts of speech WordNet 3.0 gives each word of
tools/data/wordnet.json.gz, for trove_solution_ocr.wordnet() to inflect by (a noun takes a plural, a verb
-s -ed -ing -er, an adjective or adverb -er -est: "bullbat" is a noun, so BULLBATER is no word).

    python3 tools/build_wordnet_pos.py DIR      # DIR: WordNet's dict folder (index.noun, index.verb, index.adj, index.adv)

Needs no nltk: WordNet's own index files list each lemma with its part of speech (n, v, a, r; "s"
satellite adjectives are listed under index.adj as "a"). The file maps lemma -> letters of the parts
of speech it has, only for lemmas the committed wordnet.json.gz holds.
"""
import gzip
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
FILES = {"index.noun": "n", "index.verb": "v", "index.adj": "a", "index.adv": "r"}


def main(argv):
    folder = Path(argv[1])
    with gzip.open(DATA / "wordnet.json.gz", "rt", encoding="utf-8") as f:
        have = set(json.load(f)["words"])
    pos = {}
    for name, letter in FILES.items():
        for line in (folder / name).read_text(encoding="utf-8").splitlines():
            if line.startswith(" "):
                continue
            lemma = line.split(" ", 1)[0]
            if lemma in have:
                pos.setdefault(lemma, set()).add(letter)
    out = {w: "".join(sorted(p)) for w, p in sorted(pos.items())}
    raw = json.dumps(out, separators=(",", ":")).encode()
    (DATA / "wordnet_pos.json.gz").write_bytes(gzip.compress(raw, 9, mtime=0))
    print(f"{len(out)} words of {len(have)}")


if __name__ == "__main__":
    main(sys.argv)
