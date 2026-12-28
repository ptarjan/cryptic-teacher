#!/usr/bin/env python3
# A linked answer's tail with a clue and count of its own is named in selfClued when the head's count cuts into the group.
#
#     python3 tests/test_self_clue_tails.py
#
# cryptic-21100's 9-down "(7,2,4,6,7,2,4)" RICHARD OF YORK GAINED BATTLES IN VAIN runs through 6-down GAINED, a clue of its
# own "(6)", then the pointers 20-down and 22-down. Nothing set selfClued but a hand edit, so the gate held 6-down's "(6)"
# against the whole answer's 32 and refused the page. repair_fetched.self_clue_tails names it. A head whose count is one word
# over two lights (independent-1592 "(14)" over 7 + 7), whose "Across" label contradicts a down tail (independent-4026), or whose
# lights begin another attested phrase (ftcryptic-10572's ROBERT LOUIS + GRAVEYARD, ROBERT LOUIS STEVENSON "(6,5,9)") is left.
import _path  # puts tools/ on sys.path
import copy

import groups
import puzzle_integrity
import repair_fetched
from _check import got_want_below_repr as check, fails


def entry(n, d, solution, text, enum=None, **more):
    clue = {"text": text, **({"enumeration": enum} if enum else {})}
    return {"number": n, "direction": d, "position": {"x": 0, "y": n}, "length": len(solution), "clue": clue,
            "solution": solution, **more}


def puzzle(head_text="Boy king heard fantastic drivel on air", head_enum="7,2,4,6,7,2,4"):
    return {"id": "cryptic-99998", "number": 99998, "series": "cryptic", "name": "Cryptic 99,998", "date": "1997-10-21",
            "dimensions": {"cols": 15, "rows": 15},
            "source": {"url": "https://example.com/c99998", "gridOrigin": "published",
                       "acquiredBy": "tools/file_archive_org_puzzles.py"},
            "entries": [
                entry(9, "down", "RICHARDOFYORK", head_text, head_enum,
                      group=["9-down", "6-down", "20-down", "22-down"]),
                entry(6, "down", "GAINED", "Rejection almost upheld after force won", "6"),
                entry(20, "down", "BATTLES", "See 9"),
                entry(22, "down", "INVAIN", "See 9")]}


def lengths(p):
    flags = []
    puzzle_integrity.check_length(p, p["entries"], flags)
    return [f for f in flags if f[0] == "LENGTH"]


p = puzzle()
check("refused before: 6-down's own count against the whole answer", len(lengths(p)), 1)
check("the clued tail is named", repair_fetched.self_clue_tails(p), [("9-down", "6-down")])
check("in the head's selfClued", p["entries"][0]["selfClued"], ["6-down"])
check("the pointers are not named", "20-down" in p["entries"][0]["selfClued"], False)
check("then the length check passes", lengths(p), [])
check("and groups reads 6-down as an answer of its own", "6-down" in groups.group_of(p["entries"]), False)
again = repair_fetched.self_clue_tails(p)
check("named once", again, [])

one = puzzle(head_enum="14")
check("a head's one-word count over lights it does not cut into is left", repair_fetched.self_clue_tails(one), [])
label = puzzle(head_text="Across Boy king heard fantastic drivel on air")
check("a head whose label names the other direction is left", repair_fetched.self_clue_tails(label), [])
grid = puzzle()
grid["entries"][1]["clue"]["countFrom"] = "grid"
check("a tail whose count the grid gave is left", repair_fetched.self_clue_tails(grid), [])
garbled = puzzle()
garbled["entries"][1]["clue"]["text"] = "Sec 9."
check("a garbled pointer is no clue", repair_fetched.self_clue_tails(garbled), [])
nocount = puzzle()
del nocount["entries"][1]["clue"]["enumeration"]
check("a tail with no printed count is left", repair_fetched.self_clue_tails(nocount), [])
roberts = puzzle(head_text="....Down the author of the Soil Trust reforms", head_enum="6,5,9")
roberts["entries"] = [entry(4, "across", "ROBERT", roberts["entries"][0]["clue"]["text"], "6,5,9", group=["4-across", "22-down", "3-down"]),
                      entry(22, "down", "LOUIS", "See 4"),
                      entry(3, "down", "GRAVEYARD", "A serious distance from the scene of unrealised hopes?", "9")]
check("lights that begin another attested phrase are left", repair_fetched.self_clue_tails(roberts), [])
fixed, notes = repair_fetched.mechanical(copy.deepcopy(puzzle()), repair_fetched.ARCHIVE_FILER)
check("mechanical names it for an archive reading", fixed["entries"][0].get("selfClued"), ["6-down"])



def luther(pid):
    return {"id": pid, "source": {"acquiredBy": "tools/file_gale_listener.py"}, "entries": [
        entry(10, "down", "LUT", "Reformer who abhorred indulgence", "6", group=["10-down", "38-down"]),
        entry(38, "down", "HER", "The feminine in 31", "3")]}


named, _notes = repair_fetched.mechanical(luther("listener-99999"))
check("a Listener's one-word head over its lights names the clued tail, whatever filed it",
      named["entries"][0].get("selfClued"), ["38-down"])
check("another paper's is left", repair_fetched.self_clue_tails(luther("cryptic-99999")), [])

print(f"self_clue_tails: {'all checks passed' if not fails else f'{len(fails)} FAILED'}")
raise SystemExit(1 if fails else 0)
