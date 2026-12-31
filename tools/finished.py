#!/usr/bin/env python3
"""The finished picture of a Listener (`finish`, docs/PUZZLE_FORMAT.md): typed off the printed solution by two readers,
kept as two rows of data/listener_shape_eye.tsv (attribute `finish`), and put on the filed puzzle.

    python3 tools/finished.py missing                  # the puzzles that end in a picture and have none filed, by kind
    python3 tools/finished.py missing shade            # one kind of them
    python3 tools/finished.py file FOLDER              # say what would be filed; writes nothing
    python3 tools/finished.py file FOLDER --file       # keep the rows and write the puzzles
    python3 tools/finished.py file FOLDER --worked     # each reader worked the picture out from the solved grid, no page printing it

FOLDER holds a folder a reader (its name goes in the rows: name it for who looked), each with an <id>.finish, places being
column,row from 0 at the top left:

    caption: The words that say what the picture is    needed; a second "caption:" line is a second line of it
    under: ELIGIBLE              a line of what is written under the grid, where that is all the solver does and there is no picture
    cells: ..ss..                a line a row, a sign a square: "." none, s shaded, x black, r red, o orange, y yellow,
                                 g green, b blue, p purple, k pink, n brown
    bars: .r.b+.                 a line a row, only the bars added at the end, as <id>.grid writes the grid's
    line: 0,0 4,0 4,3 dashed arrow       in squares from the top left corner, fractions allowed; one point is a dot
    drawn: {"circle": [3, 3, 1.5]}       anything else that `drawn` takes, a curve or a filled shape, as the puzzle holds it
    drawn: same                  in place of all its lines, from a later reader who laid our drawing of a curve beside the page
    sign: 3,4 "*" stroke / circle        what is put in a square, as listener_marks_eye.tsv writes it; alone, an outline
    letter: 3,4 X                a letter that is another at the end than its answer has there

Two readings must be the same; their lines are compared as those of `drawn` are (file_typed_pages.finish_agreed). A page
read again takes the place of its rows. The puzzles that end so are data/listener_finish_list.tsv, by the words of their
preambles.
"""
import argparse
import collections
import datetime
import json
import re
import sys
from pathlib import Path

import dashes
import file_typed_pages
import puzzle_io
import puzzle_paths
import quotes
import typed_forms

LIST = Path(__file__).resolve().parent / "data" / "listener_finish_list.tsv"
LINE = re.compile(r"(caption|under|cells|bars|line|drawn|sign|letter):\s*(\S.*)")
#: What a row says its picture was read off.
PRINTED, WORKED = "the printed solution", "worked out from the solved grid and the preamble"
AT = re.compile(r"(\d+),(\d+)(?:\s+(\S.*))?")


def read(text):
    """(the `finish` of a reader's file, None), or (None, why it is none)."""
    out, sketch = {}, {"kind": "sketch"}
    for line in filter(None, map(str.strip, text.splitlines())):
        m, bad = LINE.fullmatch(line), f"not a line of a finished picture: {line[:60]!r}"
        if not m:
            return None, bad
        key, said = m[1], m[2]
        at = AT.fullmatch(said) if key in ("sign", "letter") else None
        if key == "caption":
            out.setdefault("caption", []).append(dashes.normal(quotes.straight(" ".join(said.split()))))
        elif key == "under":
            out.setdefault("under", []).append(dashes.normal(quotes.straight(" ".join(said.split()))))
        elif key in ("cells", "bars"):
            out.setdefault(key, []).append(said)
        elif key == "line" and out.get("lines") != "same":
            words = said.split()
            point = [w.split(",") for w in words]
            if len(words) == 1 and typed_forms.PLACE.fullmatch(said):  # a dot, which no sketch has
                out.setdefault("lines", []).append({"points": [[typed_forms.plain_number(v) for v in point[0]]]})
            elif typed_forms.keyed_line(sketch, "line", said):
                out.setdefault("lines", []).append(sketch["lines"].pop())
            else:
                return None, bad
        elif key == "drawn" and said == "same":
            out["lines"] = "same"
        elif out.get("lines") == "same" and key in ("line", "drawn"):
            return None, bad
        elif key == "drawn":
            try:
                out.setdefault("lines", []).append(json.loads(said))
            except ValueError:
                return None, bad
        elif not at or key == "letter" and not re.fullmatch(r"\S{1,3}", at[3] or ""):
            return None, bad
        elif key == "letter":
            out.setdefault("letters", []).append({"x": int(at[1]), "y": int(at[2]), "letter": at[3]})
        else:
            try:
                sign = file_typed_pages.read_marks(f"1 {at[3]}" if at[3] else "1")[1]
            except ValueError:
                return None, bad
            out.setdefault("signs", []).append({"x": int(at[1]), "y": int(at[2]), **sign})
    if "caption" not in out:
        return None, "no caption"
    out["caption"] = "\n".join(out["caption"])
    for key in ("signs", "letters"):
        if key in out:
            out[key].sort(key=lambda s: (s["y"], s["x"]))
    return out, None


def readings(folder):
    """{id: {reader: the text typed}} of a folder of one folder a reader."""
    out = collections.defaultdict(dict)
    for path in sorted(folder.glob("*/*.finish")):
        out[path.stem][path.parent.name] = path.read_text(encoding="utf-8")
    return dict(out)


def settled(texts):
    """({reader: `finish`}, the one they agree on, None) of a page's `texts` ({reader: text}), or (None, None, why)."""
    found = {}
    for reader, text in texts.items():
        found[reader], why = read(text)
        if why:
            return None, None, f"held: {reader}: {why}"
    found = dict(sorted(found.items(), key=lambda item: item[1].get("lines") == "same"))  # after the shapes it is said of
    if (value := file_typed_pages.finish_agreed(list(found.values()))) is None:
        return None, None, "held: no two readings of the finished picture which agree are typed"
    return found, value, None


def with_rows(table, pid, found, day, source=PRINTED):
    """The text of the shape table, `table`, with the readings `found` ({reader: `finish`}) in place of any `pid` had, and `source`, what they
    were read off."""
    kept = [line for line in table.splitlines() if line.split("\t")[:2] != [pid, "finish"]]
    return "\n".join(kept + [f"{pid}\tfinish\t{json.dumps(finish, ensure_ascii=False)}\t{reader}, {source}, {day}"
                             for reader, finish in found.items()]) + "\n"


def file_page(pid, texts, write, source=PRINTED):
    """What became of page `pid`: "files", "filed" with `write`, or why it is held."""
    found, value, why = settled(texts)
    if why:
        return why
    if not (path := puzzle_paths.find(pid)):
        return "held: no puzzle file here"
    was = puzzle_io.read_puzzle_file(path)
    result, _ = file_typed_pages.write_checked((was.get("source") or {}).get("acquiredBy"), "listener", {**was, "finish": value},
                                               write, {}, replace=True)
    if result == "filed":
        table = file_typed_pages.SHAPES_SEEN
        table.write_text(with_rows(table.read_text(encoding="utf-8"), pid, found, datetime.date.today().isoformat(), source), encoding="utf-8")
    return result


def listed():
    """{id: kind} of the puzzles that end in a picture."""
    return dict(line.split("\t") for line in LIST.read_text(encoding="utf-8").splitlines()[1:])


def missing(kind=None):
    """{kind: [id]} of the listed puzzles with no `finish` filed."""
    out = collections.defaultdict(list)
    for pid, what in listed().items():
        if kind in (None, what) and "finish" not in puzzle_io.read_puzzle_file(puzzle_paths.find(pid)):
            out[what].append(pid)
    return dict(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    todo = ap.add_subparsers(dest="do", required=True)
    todo.add_parser("missing").add_argument("kind", nargs="?", choices=sorted(set(listed().values())))
    filing = todo.add_parser("file")
    filing.add_argument("folder", type=Path)
    filing.add_argument("--file", action="store_true")
    filing.add_argument("--worked", action="store_true", help="the readers each worked it out from the solved grid: the rows say so")
    args = ap.parse_args(argv)
    if args.do == "missing":
        for kind, ids in (left := missing(args.kind)).items():
            print(f"{kind} ({len(ids)}): {' '.join(ids)}")
        print(f"{sum(map(len, left.values()))} with no finished picture filed")
        return 0
    held = 0
    for pid, texts in readings(args.folder).items():
        result = file_page(pid, texts, args.file, WORKED if args.worked else PRINTED)
        held += result not in ("files", "filed")
        print(f"{pid}\t{result}")
    return 1 if held else 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
