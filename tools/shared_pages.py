"""A saved Listener page that prints a second numbered puzzle: a Christmas double issue heads one page "2,723:" and "2,724:"
(Listeners 2723 and 2724), and the page ledger (gale_listener.load_ledger) has room for one number a file.

tools/data/shared_pages.tsv names each such page: the file, the number its ledger row gives, the second number, the heading the page
prints over the second puzzle, and who saw it. The ledger row stays the first number's. A row counts only where its heading prints its
number and the ledger still has the page under the first; a page that prints one puzzle alone belongs in the ledger under that one,
never here."""
import functools
import re
from pathlib import Path

TABLE = Path(__file__).resolve().parent / "data" / "shared_pages.tsv"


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


def together(one, other, path=TABLE):
    """Whether the ids `one` and `other` are the two Listeners one page of the table prints, and so of one issue and one date."""
    return {one, other} in [{f"listener-{n}" for n in pair} for pair in rows(path).values()]


def numbers(row, path=TABLE):
    """The numbers of the puzzles on the page of the ledger row `row`: its own, and the second the table gives it under that one."""
    own = row.get("number")
    first, second = rows(path).get(row.get("file"), (None, None))
    return (own, second) if own is not None and own == first else (own,)


def of_number(ledger, number, path=TABLE):
    """{sha: row} of the pages of `ledger` that print No `number`."""
    return {sha: row for sha, row in ledger.items() if number in numbers(row, path)}
