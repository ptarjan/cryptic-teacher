"""HELD_GONE (fa.relay_printed / _held_gone / _held_conflicts(printed); read-time, relaid_clues only; no scan or solution key reads it).
Fault (12-20, heldcut_NOTES.md): RELAY lays a cut clue whole from the two cached readers' lines, but refused it whenever the held copy held a word the
laid clue lacks or a known word a letter off, though the held copy is the damaged one (fragments "ab", split "be hind", neighbour words glued in, words lost).
Of 660 cut clues on 336 held pages, 107 were refused as "held words not in the relay text", 67 as a held conflict. On small crops the relay text was the print's.
Rule (no paper or year named): a held word the laid clue lacks is the damaged copy's when neither reader prints it in any line of the clue (the chain's lines or
any window's line opening on the clue's number); a reader printing it keeps the clue as held; the laid clue may hold no word that is not a known word where the
held clue lacks it (a shared misread "Cominonwealth"). The relay's own conditions stand (settled lines, count fills the light).
Cached-words replay on 87 held pages whose cut clues were all relay-laid or refused only here: whole 21 -> 41 (20 newly whole, 19 of them held over 1-2 cut clues:
13 Telegraph, 2 Beelzebub, 2 Sunday Times, FT, Sunday Telegraph, TLS); 60 filed whole controls through the production path (cuts_of): 3 had a cut clue, 0 changed.
23 laid clues compared with the print crops: 20 exact (beelzebub-34 prints "cafe's" for the print's "cafe's" accent), 3 crops showed another part of the page
(telegraph-13355 21-across, 10008 10-across, 6864 7-down: not checked). Two wrong lays seen in earlier versions (sundaytimes-1977, -2898) are refused now.
Due: the page's edition is in tools/data/held_gone_pages.json (20 pages, 1-2 cut clues first) and the row was read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page held for a cut clue the readers' lines lay whole but the damaged held words refused, read again with the held-words rule"
REREAD = "2026-12-20T23:59:00+00:00"  # PLACEHOLDER: the coordinator sets the cutoff at landing (UTC)
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "held_gone_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
