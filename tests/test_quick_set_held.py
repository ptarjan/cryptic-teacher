"""quick_set_held: a Gale Telegraph or Sunday Telegraph file filed with the Quick's clue list is held from the burn,
and released by the clues being corrected (plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import quick_set_held as q
from _check import quiet_want_got_args as check, fails


QUICK = ("Admit", "Deep thought", "Roaming", "Dutch cheese", "Crustacean", "Periodical", "Alter greatly", "Routine",
         "Of the weather", "Rugby hold")
CRYPTIC = "Hot-houses, we hear, in a tangle of old coins"


def puzzle(pid, across, down, by="tools/file_archive_org_puzzles.py"):
    entries = [{"number": i + 1, "direction": "across", "clue": {"text": t, "enumeration": "5"}}
               for i, t in enumerate(across)]
    entries += [{"number": i + 1, "direction": "down", "clue": {"text": t, "enumeration": "5"}}
                for i, t in enumerate(down)]
    return {"id": pid, "source": {"acquiredBy": by}, "entries": entries}


check("telegraph-23254: the whole Quick", q.HELD, q.held(puzzle("telegraph-23254", QUICK, QUICK)))
check("sundaytel-2049: cryptic Across, Quickie Down", q.HELD,
      q.held(puzzle("sundaytel-2049", [CRYPTIC] * 12, QUICK)))
check("a cryptic's lists", None, q.held(puzzle("telegraph-23255", [CRYPTIC] * 12, [CRYPTIC] * 12)))
check("the corrected refile releases itself", None, q.held(puzzle("sundaytel-2049", [CRYPTIC] * 12, [CRYPTIC] * 10)))
check("a feed's own file is not asked", None, q.held(puzzle("telegraph-1", QUICK, QUICK, by="tools/fetch_telegraph.py")))
check("another series is not asked", None, q.held(puzzle("times-1", QUICK, QUICK)))
check("independent-1362: a concise filed as the Independent cryptic", q.HELD,
      q.held(puzzle("independent-1362", QUICK, QUICK)))
check("one short Independent list is not held (no Quick shares its page)", None,
      q.held(puzzle("independent-1363", [CRYPTIC] * 12, QUICK)))
check("parsed_of splits by direction", [2, 1], [len(q.parsed_of(puzzle("telegraph-1", ["a", "b"], ["c"]))[k])
                                                for k in ("across", "down")])


def book(position):
    return {"id": f"book-{6000 + position}", "source": {"book": {"identifier": "heraldcrosswordb0000calu",
                                                                "numberInBook": position}}}


check("a Herald quirky quick is held", q.HELD_BOOK, q.held(book(70)))
check("the Wee Stinker after it is not", None, q.held(book(71)))

print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
