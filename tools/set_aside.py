"""The puzzles set aside and the plain sentence /progress/ gives for each: those not yet on the site
(tools/data/better_scan.tsv), and those on it that no run can finish (on_site).

Which of the first wait still, judged by the scans held, is tools/better_scan.py's.
"""
import collections
import datetime
import subprocess
from pathlib import Path

import puzzle_paths

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "tools" / "data" / "better_scan.tsv"

#: Puzzles on the site set aside by hand: id, why (the sentence /progress/ says), the day it was set aside.
LATER = ROOT / "tools" / "data" / "onsite_later.tsv"

#: Why code sets a puzzle on the site aside: puzzle_io.stuck_unsolved's cause -> the sentence /progress/ says.
ONSITE = {
    "numbers": "A number puzzle whose answers we do not have",
    "withheld": "Some answers stay blank: their clues are missing or unsound",
}

#: The reason of a puzzle set aside for work by hand, not for a better scan.
BY_HAND = "needs work by hand"

#: The scans column of a row with no scan id to judge by: a new page does not end it, only filing its puzzle.
NO_SCANS = "-"

#: How the reason ends of a puzzle no scan held shows: its issue, or its page of it, was found nowhere.
ELSEWHERE = ": needs another source"

#: Why a puzzle is set aside, as /progress/ says it: cause -> one plain sentence.
WHY = {
    "cut": "The print is cut off on the scan",
    "lost": "Some words cannot be read on the scan",
    "faint": "The print is too faint or damaged to read",
    "blank": "Some clues print blank on the scan",
    "wrong-page": "The saved page is from another issue",
    "no-page": "No copy of its page has been found",
    "no-other-page": "There is no other page to ask for",
    "no-issue": "The archive has no copy of that day's issue",
    "not-listed": "The archive lists no crossword in that issue",
    "readers": "Two readings of the clues disagree",
    "grid": "Two readings disagree on the grid",
    "no-grid": "We have not been able to settle its grid",
    "printed-grid": "The printed grid does not match its clues",
    "numbers": "The clue numbers do not match the grid",
    "no-light": "A clue number has no place in the grid",
    "length": "A word length does not fit the grid",
    "no-clue": "Some of its clues are missing from the reading",
    "not-clue": "Part of the reading is not a clue",
    "repeat": "Its clues repeat a puzzle already on the site",
    "form": "Its special form is shared by too few puzzles",
    "other": "It is the paper's other cryptic, not one we collect",
    "by-hand": "It has been read but needs a fix of its own",
}

#: For a row with no `why`: words of its reason -> the cause in WHY, the first that fits.
SAID = (("cut off", "cut"), ("words lost", "lost"), ("clues blank", "blank"), ("another puzzle's clues", "wrong-page"),
        ("no issue", "no-issue"), ("lacks the page", "no-page"), ("faint", "faint"), ("blurred", "faint"),
        ("damaged", "faint"), ("hidden", "faint"))

#: One row of LIST: `day` is the puzzle's print date, `scans` the scans judged: a Gale document's id, or another
#: archive.org edition ("<item>/<edition>"). A BY_HAND row names none.
#: One ending ELSEWHERE may name none, where no edition of its day is held: any scan of it then ends the setting aside.
#: `why`, optional, is the sentence of WHY that /progress/ says; said() reads it from the reason where there is none.
Entry = collections.namedtuple("Entry", "id series reason day scans why", defaults=("",))


def load(path=LIST):
    """{puzzle id: Entry} of LIST."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            pid, reason, day, scans, why = (line.split("\t") + ["", ""])[:5]
            out[pid] = Entry(pid, pid.split("-", 1)[0], reason, day, frozenset(scans.split()) - {NO_SCANS}, why)
    return out


def _held(ids):
    """Those of `ids` that are puzzles on the site. A sparse tree lacks their files, so git is asked for the rest."""
    found = {i for i in ids if puzzle_paths.find(i)}
    if rest := sorted(set(ids) - found):
        said = subprocess.run(["git", "ls-files", "-z", "--", *(f":(glob)puzzles/*/*/{i}.json" for i in rest)],
                              cwd=ROOT, capture_output=True, text=True, check=True).stdout
        found |= {Path(name).stem for name in said.split("\0") if name}
    return found


def load_later(path=LATER):
    """{puzzle id: why} of LATER; ValueError names a malformed line or an id that is not on the site."""
    out = {}
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        cells = line.split("\t")
        try:
            pid, why, day = cells
            datetime.date.fromisoformat(day)
            if not puzzle_paths.is_shim_folder(pid) or "-" not in pid or pid in out or not 0 < len(why.split()) <= 20:
                raise ValueError
        except ValueError:
            raise ValueError(f"{path}:{n}: want a new id, why in at most 20 words and a date, tab-separated: {line!r}") from None
        out[pid] = why
    if gone := sorted(set(out) - _held(out)):
        raise ValueError(f"{path}: not on the site: {', '.join(gone)}")
    return out


def on_site(pid, solved, hinted, cause, later):
    """Why the puzzle `pid` on the site is set aside, as /progress/ says it, or None: `later` is load_later()'s
    answer, `cause` puzzle_io.stuck_unsolved's (the index row's "later"). One solved and hinted is finished, so it
    is never set aside, whatever is listed."""
    if solved and hinted:
        return None
    return later.get(pid) or (None if solved else ONSITE.get(cause))


def said(entry):
    """The one plain sentence /progress/ gives for `entry`."""
    if entry.why:
        return entry.why[:1].upper() + entry.why[1:]
    if entry.reason == BY_HAND:
        return WHY["by-hand"]
    return WHY[next((cause for words, cause in SAID if words in entry.reason), "no-page")]


def number(entry):
    """The puzzle's number, or None for one known by its date."""
    n = entry.id.split("-", 1)[1]
    return int(n) if n.isdigit() else None
