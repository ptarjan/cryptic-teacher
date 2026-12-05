"""clue_cutoff.short_plain_lights / concise_lights: a direction of a scanned Jumbo holding six plain clues of three words or
fewer among cryptic ones is the concise's (timesjumbo-1068's downs), also as gale_jumbo_read refuses it (plain script)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import clue_cutoff as cc
import gale_jumbo_read as gj

LONG = "Cryptic wordplay clue that runs on for a good many words"
PLAIN = ["Mutual reliance", "Final demand", "Severe headache", "Power supply rating", "Country; tableware", "Proboscis"]
PUNCT = ["Snub fruity desserts?", "Minotaur's stubborn quality?", "Bad day!", "Dog's dinner?", "Odd lot?", "Fine fare?"]


def puzzle(down, across=None, by="tools/gale_jumbo_read.py", channel="newspaper", pid="timesjumbo-1068"):
    across = across or [LONG] * 12
    entries = [{"number": 2 * i + 1, "direction": "across", "clue": {"text": t}} for i, t in enumerate(across)]
    entries += [{"number": 2 * i + 1, "direction": "down", "clue": {"text": t}} for i, t in enumerate(down)]
    return {"id": pid, "source": {"acquiredBy": by, "retrievedFrom": channel}, "entries": entries}


mixed = puzzle([LONG] * 4 + PLAIN + [LONG] * 6)
# six plain short clues among cryptic ones: the rule's lights, in one direction only
lights = cc.short_plain_lights(mixed["entries"])
assert len(lights) == 6 and {w for _, w in lights} == {"down"}, lights
assert gj.concise_run(mixed) == sorted(lights)
assert cc.concise_lights(mixed) == sorted(f"{n}-down" for n, _ in lights)
# five are not enough; nor are cryptic short clues ending "?" or "!"; nor "See N" pointers
assert cc.short_plain_lights(puzzle([LONG] * 4 + PLAIN[:5] + [LONG] * 6)["entries"]) == []
assert cc.short_plain_lights(puzzle([LONG] * 4 + PUNCT + [LONG] * 6)["entries"]) == []
assert cc.short_plain_lights(puzzle([LONG] * 4 + ["See 4"] * 8 + [LONG] * 3)["entries"]) == []
# a clean cryptic list, and the held list after its clues are corrected, hold nothing (the hold releases itself)
assert cc.concise_lights(puzzle([LONG] * 15)) == [] and gj.concise_run(puzzle([LONG] * 15)) == []
# only a scanned Jumbo is asked
assert cc.concise_lights(puzzle([LONG] * 4 + PLAIN, pid="times-5")) == []
assert cc.concise_lights(puzzle([LONG] * 4 + PLAIN, channel="publisher")) == []
print("ok")
