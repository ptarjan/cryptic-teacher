#!/usr/bin/env python3
"""A Gale file whose clue list is a Quick's (or a concise), held from the hint burn.

    python3 tools/quick_set_held.py check ID [ID ...]    # 1, saying why, for the first one that is held

The Gale pages print the Quick (Telegraph) or the Quickie (Sunday Telegraph) beside the cryptic, and the reader
laid one of their lists on the cryptic's grid (12-05: 47 Telegraph and 40 Sunday Telegraph files, none hinted). A hint
session on such a puzzle invents wordplay for plain definitions. file_archive_org_puzzles.concise_gale is the write-time
refusal of the same lists; held() asks it of the stored clues, so there is no id list: a reread that files the cryptic's
clues passes it, and the correction changes the puzzle's hash, which releases the failed-inputs record
(tools/puzzle_worker.sh worker_quickset). Only files that tool filed are asked (a feed's clues are the paper's own).
"""
import json
import sys
from pathlib import Path

HELD = ("quick_set_held.py: the stored clue list is the Quick's, not the cryptic's (a list averaging under 3 words a "
        "clue): a page reading that took the Quick crossword beside the cryptic. Held for #cryptic-desktop's reread of "
        "the page's cryptic columns; it is released by itself once the clues are corrected")


HELD_BOOK = ("quick_set_held.py: the book prints this puzzle in its quick set (books.json \"quick\"), plain definitions "
             "with no wordplay to hint")


def parsed_of(puzzle):
    """{"across": [{"text"}], "down": [...]}: the stored clues as the reader's parse() gives them."""
    out = {"across": [], "down": []}
    for e in puzzle.get("entries") or []:
        clue = e.get("clue")
        text = clue.get("text") if isinstance(clue, dict) else clue
        out.setdefault(e.get("direction"), []).append({"text": text or ""})
    return out


def held(puzzle):
    """Why a puzzle filed with a quick's list is held (HELD for the Gale reader's, HELD_BOOK for a book's), else None."""
    book = (puzzle.get("source") or {}).get("book")
    if book:
        import book_queue
        quick = book.get("numberInBook") in book_queue.quick_positions(book.get("identifier"))
        return HELD_BOOK if quick else None
    # The reader's own parts, not file_archive_org_puzzles: that loads the whole of it, half a launch window's time.
    import edition_commit
    import fa_papers as fa
    if (puzzle.get("source") or {}).get("acquiredBy") != edition_commit.TOOL:
        return None
    # Every paper the write-time guard covers (fa_page.CONCISE_GUARDED): independent-1362, filed before the guard,
    # was solved as a cryptic because only the two Telegraphs were asked here.
    papers = {p.series: p for p in (fa.GALE_TELEGRAPH, fa.GALE_SUNDAY_TELEGRAPH, fa.GALE_INDEPENDENT,
                                    fa.GALE_INDY_SUNDAY)}
    paper =papers.get(str(puzzle.get("id", "")).rsplit("-", 1)[0])
    if paper is None:
        return None
    import fa_page
    return HELD if fa_page.concise_gale(paper, parsed_of(puzzle)) else None


def main(argv):
    import puzzle_paths
    if len(argv) < 2 or argv[0] != "check":
        print(__doc__, file=sys.stderr)
        return 2
    for pid in argv[1:]:
        path = puzzle_paths.find(pid)
        if not path:
            continue
        why = held(json.loads(Path(path).read_text(encoding="utf-8")))
        if why:
            print(why)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
