"""NEIGHBOUR_WORDS: neighbour_words_dropped takes a clean reread clue over a held clue holding other clues' words (plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


def entry(n, text, annotation=None):
    e = {"number": n, "direction": "across", "length": 5, "clue": {"text": text, "enumeration": "5"}}
    if annotation:
        e["annotation"] = annotation
    return e


def held(*clues, annotated=()):
    return {"id": "times-0", "entries": [entry(i + 1, t, "x" if i in annotated else None) for i, t in enumerate(clues)]}


other = "Hidden crime in the harbour"
old = held("Queenly fruit two is crime, words", other)
new = held("Queenly fruit two words", other)
check("words of another clue taken out", {"1-across"}, fa.neighbour_words_dropped(old, new))
old = held("Mr. Smollett serve", other)
new = held("Mr. Smollett", other)
check("words no other clue has stay", set(), fa.neighbour_words_dropped(old, new))
old = held("Dwellers in Grub Street", "Hidden in the harbour")
new = held("Dwellers Grub Street", "Hidden in the harbour")
check("function words alone", set(), fa.neighbour_words_dropped(old, new))
old = held("Queenly fruit two is crime, words", other, annotated=(0,))
new = held("Queenly fruit two words", other)
check("annotated", set(), fa.neighbour_words_dropped(old, new))
old = held("Queenly fruit two is crime, words", other)
new = held("Queenly pear two words", other)
check("gained word", set(), fa.neighbour_words_dropped(old, new))
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
