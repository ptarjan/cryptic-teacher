"""A saved Listener page that prints a second numbered puzzle: a Christmas double issue heads one page "2,723:" and "2,724:"
(Listeners 2723 and 2724), and the page ledger (gale_listener.load_ledger) has room for one number a file.

tools/data/shared_pages.tsv names each such page: the file, the number its ledger row gives, the second number, the heading the page
prints over the second puzzle, and who saw it. The ledger row stays the first number's. A row counts only where its heading prints its
number and the ledger still has the page under the first; a page that prints one puzzle alone belongs in the ledger under that one,
never here.

tools/data/double_issues.tsv names the two Listeners of a double issue on two pages (3035 and 3036, "21/28 DECEMBER 1989"): each
number with its page's file, heading and footer. Each heading prints its number, and both footers print the one double date."""
import datetime
import functools
import re
from pathlib import Path

TABLE = Path(__file__).resolve().parent / "data" / "shared_pages.tsv"
ISSUES = TABLE.with_name("double_issues.tsv")


def prints(text, number):
    """Whether `text` prints `number`, with its comma or without, as a number of its own."""
    figures = f"{number // 1000}[,.]?\\s?{number % 1000:03d}" if number > 999 else str(number)
    return bool(re.search(rf"(?<![\d,.]){figures}(?!,?\d)", text))


@functools.cache
def rows(path=TABLE):
    """{file: (first number, second number)} of the table; ValueError for a row whose heading does not print its number."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines()[1:]:
        file, first, second, heading, looked = line.split("\t")
        if not prints(heading, int(second)) or not looked.strip() or first == second or file in out:
            raise ValueError(f"{Path(path).name}: {file} is not shown to print {second}")
        out[file] = int(first), int(second)
    return out


@functools.cache
def issues(path=ISSUES):
    """{(first number, second number): the day their issue is dated} of the double issues; ValueError for a row whose headings do not
    print its numbers, or whose two footers do not print one double date that opens on its day and ends a week on."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines()[1:]:
        day, first, file_a, head_a, foot_a, second, file_b, head_b, foot_b, looked = line.split("\t")
        opens = datetime.date.fromisoformat(day)
        ends = opens + datetime.timedelta(days=7)
        dated = re.compile(rf"(?<!\d){opens.day}\s*/\s*{ends.day}\s+{ends:%B}\s+{ends.year}(?!\d)", re.IGNORECASE)
        if not (prints(head_a, int(first)) and prints(head_b, int(second)) and int(second) == int(first) + 1 and file_a != file_b
                and dated.search(foot_a) and dated.search(foot_b) and looked.strip()):
            raise ValueError(f"{Path(path).name}: {first} and {second} are not shown to be of one issue")
        out[int(first), int(second)] = opens
    return out


def together(one, other, day=None, path=TABLE, double=ISSUES):
    """Whether the ids `one` and `other` are the two Listeners one page of the table prints, and so of one issue and one date; or
    those of two pages of the double issue of `day` (a date, or its YYYY-MM-DD)."""
    pair = {one, other}
    return pair in [{f"listener-{n}" for n in two} for two in rows(path).values()] \
        or day is not None and pair in [{f"listener-{n}" for n in two} for two, dated in issues(double).items() if f"{dated}" == f"{day}"]


def numbers(row, path=TABLE):
    """The numbers of the puzzles on the page of the ledger row `row`: its own, and the second the table gives it under that one."""
    own = row.get("number")
    first, second = rows(path).get(row.get("file"), (None, None))
    return (own, second) if own is not None and own == first else (own,)


def of_number(ledger, number, path=TABLE):
    """{sha: row} of the pages of `ledger` that print No `number`."""
    return {sha: row for sha, row in ledger.items() if number in numbers(row, path)}
