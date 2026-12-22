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

# BORROWED_RUN: a hinted clue holding a line another held clue has too gives it up, hints and all; a right hinted clue is not cut.
promontory = ("He introduces himself by the shorter promontory form of his name", "Surprising state of a self by the shorter promontory")
clean = held("He introduces himself by the shorter form of his name", "Surprising state of a promontory")
for who in ((), (0, 1)):
    old = held(*promontory, annotated=who)
    check(f"shuffled pair, hinted {who}", {"1-across", "2-across"}, fa.neighbour_words_dropped(old, clean))
    check(f"shuffled pair corrected, hinted {who}", {"1-across", "2-across"}, set(fa.corrected_clues(clean, old)))
    check(f"shuffled pair's old hints gone, hinted {who}", [], [e["number"] for e in old["entries"] if e.get("annotation")])
coat = "Second naked performance coat required"
old = held("Rabbit seen in the garden " + coat, coat, annotated=(0, 1))
check("tacked-on clue taken off, its neighbour kept", {"1-across"}, set(fa.corrected_clues(held("Rabbit seen in the garden", coat), old)))
check("the neighbour's hints stay", [2], [e["number"] for e in old["entries"] if e.get("annotation")])
old = held("Rabbit seen in the garden " + coat, coat, annotated=(0, 1))
check("a right hinted clue read short is not cut", {}, fa.corrected_clues(held("Rabbit seen in the garden " + coat, "Second naked performance"), old))
old = held("Rabbit seen in the garden by a gardener", "Plan for the garden", annotated=(0,))
check("a hinted clue is not cut for a word another clue has", {}, fa.corrected_clues(held("Rabbit seen by a gardener", "Plan for the garden"), old))
old = held("See 17 Across " + coat, coat)
check("a clue pointing at another light gives up its neighbour's", {"1-across"}, set(fa.corrected_clues(held("See 17 Across", coat), old)))
# WORDS_KEPT leaves a borrowed line alone: readers that joined two columns print it in both clues
saved = fa.words_kept
fa.words_kept = lambda *a, **k: True
old = held(*promontory)
check("a borrowed line is not kept by the readers' joined lines", {"1-across", "2-across"}, set(fa.corrected_clues(clean, old)))
fa.words_kept = saved
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
