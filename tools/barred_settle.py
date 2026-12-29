#!/usr/bin/env python3
"""Work out the barred grids of a typed pack that two blind readings left open.

    python3 tools/barred_settle.py GRIDS.tar CLUES OUT.tar [--picture PX] [--ids ID ..]

GRIDS.tar holds one jsonl, a record a grid ("id", "size" as [columns, rows],
"settled", "rows"), and typed/<reader>/<id>.grid, each reader's bars in the
puzzle format's row strings. CLUES is where the two clue readings are: a tar of
typed/<reader>/<id>.txt ("A 1 clue (5)" a line), or a folder of
<page>.<reader>.json. PX is a folder of <page>.json holding the bars measured
on the picture; they stand in for a typing that has a strip unread.

OUT.tar is the pack again. A grid barred_grid.between() proves, its half turn
whole, goes out settled with "settled_by": "logic". Any other stays unsettled,
with "why_open" and, where one repair of one side or one count leaves one grid,
"proposed_rows" and "proposed_if": where to look on the page, never an answer.
Prints a JSON line a grid."""
import argparse
import collections
import io
import json
import os
import re
import tarfile

import barred_grid
import json_merge
import reconstruct_grid

NUMBERED = re.compile(r"(\d+)\W*(across|down)")
WORD_COUNT = re.compile(r"\b\d+\s*(?:words?|wds)\b", re.IGNORECASE)
#: Squares one search of a repair may try; there is one for every side and every count.
REPAIR_NODES = 20_000
#: Grids looked for before a pack's grid is called open: past this the page has too little on it.
CAP = 40


def count(enum):
    """The letters a printed count adds up to, None for none: "3,4" is 7, "2 words, 9" is 9."""
    return sum(map(int, re.findall(r"\d+", WORD_COUNT.sub("", str(enum or ""))))) or None


def typed_list(text):
    """{(number, direction): count} of a typed clue list, a line a clue."""
    out = {}
    for line in text.splitlines():
        clue = re.match(r"([AD]) (\d+) (.*)$", line)
        if clue:
            enum = re.search(r"\(([^()]*)\)\s*$", clue[3])
            out[int(clue[2]), "across" if clue[1] == "A" else "down"] = count(enum and enum[1])
    return out


def read_list(answer):
    """The same of a reader's saved answer, {"text": JSON with "clues"}; {} when it is no JSON."""
    try:
        clues = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", answer["text"].strip())).get("clues") or {}
    except (ValueError, AttributeError, KeyError):
        return {}
    keys = {key: NUMBERED.fullmatch(str(key).lower().strip()) for key in clues}
    return {(int(k[1]), k[2]): count(clues[key].get("enum") if isinstance(clues[key], dict) else None)
            for key, k in keys.items() if k}


def lights_of(lists):
    """([(number, direction, count)], the lights the clue readings give differently).
    A count they do not agree on is left free, so the grid never rests on it."""
    keys = sorted({key for one in lists for key in one})
    differ = [key for key in keys if any(key not in one for one in lists) or len({one[key] for one in lists}) > 1]
    return [(*key, None if key in differ else lists[0][key]) for key in keys], differ


def numbers_at(rows, listed):
    """{number: [row, column]} as the page prints them, a run of two it leaves
    unnumbered passed over; None when the lights are not the `listed` ones."""
    starts = collections.defaultdict(dict)
    for (_, direction), cells in reconstruct_grid.light_cells(rows).items():
        starts[tuple(cells[0])][direction] = len(cells)
    at, seen = {}, set()
    for square in sorted(starts):
        here = {(len(at) + 1, direction) for direction in starts[square]}
        if not here & set(listed) and max(starts[square].values()) == 2:
            continue
        seen |= {key for key in here if key in listed or starts[square][key[1]] > 2}
        at[len(at) + 1] = list(square)
    return at if seen == set(listed) else None


def half_turn(rows):
    """Whether a half turn leaves the bars where they are."""
    high, wide = len(rows), len(rows[0])
    right = {(y, x) for y in range(high) for x in range(wide - 1) if rows[y][x] in "r+"}
    below = {(y, x) for y in range(high - 1) for x in range(wide) if rows[y][x] in "b+"}
    return right == {(high - 1 - y, wide - 2 - x) for y, x in right} and \
        below == {(high - 2 - y, wide - 1 - x) for y, x in below}


def repairs(lights, size, reads):
    """[(what was let go, rows)]: each half-turn grid that is the only one left
    when one count, or one side both readings give alike, is not believed."""
    out = []
    for k, (number, direction, cells) in enumerate(lights):
        if cells:
            got = barred_grid.between([*lights[:k], (number, direction, None), *lights[k + 1:]], size, reads,
                                      max_nodes=REPAIR_NODES)
            if got["status"] == "settled":
                out.append((f"the count of {number} {direction}, read as {cells}, is wrong", list(got["rows"])))
    cols, rows = size
    for y in range(rows):
        for x in range(cols):
            for side, name in (("r", "right"), ("b", "below")):
                if x + (side == "r") == cols or y + (side == "b") == rows:
                    continue
                square = reads[0][y][x]
                if len({one[y][x] in (side, "+") for one in reads}) > 1:
                    continue
                shut = ("r" * ((square in "r+") != (side == "r")) + "b" * ((square in "b+") != (side == "b")))
                freed = [*reads[0]]
                freed[y] = freed[y][:x] + {"": ".", "rb": "+"}.get(shut, shut) + freed[y][x + 1:]
                got = barred_grid.between(lights, size, [freed, *reads[1:], reads[0]], max_nodes=REPAIR_NODES)
                if got["status"] == "settled":
                    out.append((f"both readings are wrong {name} of row {y + 1} column {x + 1}", list(got["rows"])))
    return out


def work_out(size, readings, lists):
    """What `readings` ({reader: rows}) and `lists` ([{(number, direction): count}],
    one per clue reading) leave: {"settled", "rows", "why", "evidence",
    "numbers_at", "proposed_rows", "proposed_if", "clue_readings_differ"}."""
    lists = [one for one in lists if one]
    out = {"settled": False, "rows": None, "why": None, "evidence": [], "numbers_at": None, "proposed_rows": None,
           "proposed_if": None, "clue_readings_differ": []}
    if len(readings) < 2:
        return {**out, "why": "the bars were not read twice"}
    if not lists:
        return {**out, "why": "no clue list was read"}
    lights, differ = lights_of(lists)
    out["clue_readings_differ"] = [f"{number} {direction}" for number, direction in differ]
    reads = list(readings.values())
    got = barred_grid.between(lights, size, reads, cap=CAP)
    if got["status"] in ("settled", "look"):
        at = numbers_at(got["rows"], [light[:2] for light in lights])
        counted = sum(1 for light in lights if light[2])
        why = got["why"] or (None if at else "the numbers do not fall as the clue list has them")
        if why:
            return {**out, "why": f"one grid fits, but {why}", "proposed_rows": got["rows"],
                    "proposed_if": "the page shows these bars"}
        same = [name for k, name in enumerate(readings) if k in got["is_reading"]]
        return {**out, "settled": True, "rows": got["rows"], "numbers_at": at, "evidence": [
            (f"the one grid that holds every side {' and '.join(readings)} both read, every clue number and "
             f"{counted} letter counts of {len(lights)}"),
            f"{len(lists)} clue reading{'s' * (len(lists) > 1)}, {len(differ)} lights read differently and left free",
            f"it is the bars {' and '.join(same)} read" if same else "it is neither reading whole",
            "half-turn symmetric, which was not assumed"]}
    if got["status"] == "several":
        cap = len(got["grids"]) == CAP
        turned = [grid for grid in got["grids"] if half_turn(grid)]
        one = not cap and len(turned) == 1
        return {**out, "why": f"{len(got['grids'])}{' or more' * cap} grids fit", "proposed_rows": turned[0] if one else None,
                "proposed_if": "the bars have a half turn, as only this one of them does" if one else None}
    out["why"] = got["why"] or {"none": "no grid holds the agreed bars, the numbers and the counts",
                                "stopped": "the search was cut off"}[got["status"]]
    fixes = repairs(lights, size, reads) if got["status"] == "none" else []
    if len({tuple(rows) for _, rows in fixes}) == 1:
        out.update(proposed_rows=fixes[0][1], proposed_if=" or ".join(what for what, _ in fixes))
    return out


def measured(folder, page):
    """The rows measured on the picture, the largest lattice found, or None."""
    path = os.path.join(folder or "", f"{page}.json")
    if not folder or not os.path.exists(path):
        return None
    with open(path) as handle:
        found = [one["rows"] for one in json.load(handle) if one.get("rows") and one.get("lattice")]
    return max(found, key=lambda rows: len(rows) * len(rows[0]), default=None)


def clue_lists(source, name, page):
    """The clue lists of one puzzle from a folder of answers or an open tar's {member name: bytes}."""
    if isinstance(source, dict):
        return [typed_list(text.decode()) for path, text in sorted(source.items())
                if re.fullmatch(rf"(?:.*/)?typed/\w+/{re.escape(name)}\.txt", path)]
    out = []
    for path in sorted(os.listdir(source)):
        if re.fullmatch(rf"{re.escape(page)}\.\w+\.json", path):
            with open(os.path.join(source, path)) as handle:
                out.append(read_list(json.load(handle)))
    return out


def contents(path):
    with tarfile.open(path) as tar:
        return {member.name: tar.extractfile(member).read() for member in tar if member.isfile()}


def settle_record(record, files, clues, picture=None):
    """`record` with what work_out() makes of it; a settled one is returned as it is."""
    name, page = record["id"], record.get("page") or record["id"]
    if record["settled"]:
        return record
    if record.get("black") or record.get("blacks") or record.get("voids"):
        return {**record, "proposed_rows": None, "proposed_if": None, "why_open": "not every square is open"}
    cols, rows = record["size"]
    readings = {}
    for path in sorted(files):
        reader = re.fullmatch(rf"(?:.*/)?typed/(\w+)/{re.escape(name)}\.grid", path)
        if reader:
            readings[reader[1]] = files[path].decode().split()
    seen = measured(picture, page)
    if len(readings) == 1 and seen and (len(seen[0]), len(seen)) == (cols, rows):
        readings["picture"] = seen
    got = work_out((cols, rows), readings, clue_lists(clues, name, page))
    if not got["settled"]:
        keep = ("proposed_rows", "proposed_if", "clue_readings_differ")
        return {**record, **{key: got[key] for key in keep}, "why_open": got["why"]}
    return {**record, "settled": True, "bars_settled": True, "settled_by": "logic", "rows": got["rows"], "why": "",
            "evidence": got["evidence"], "numbers_at": got["numbers_at"], "half_turn": True,
            "count_disagreements": [], "other_disagreements": [], "clue_readings_differ": got["clue_readings_differ"]}


def settle_pack(pack, clues, out, picture=None, ids=(), say=print):
    """Write `pack` to `out` with its open grids worked out; how many it settled, of how many open."""
    files = contents(pack)
    source = clues if os.path.isdir(clues) else contents(clues)
    done = tried = 0
    for path in [path for path in files if path.endswith(".jsonl")]:
        records = [json.loads(line) for line in files[path].decode().splitlines() if line.strip()]
        for k, record in enumerate(records):
            if record.get("settled", True) or ids and record["id"] not in ids:
                continue
            records[k] = new = settle_record(record, files, source, picture)
            tried += 1
            done += new["settled"]
            say(json.dumps({"id": new["id"], "settled": new["settled"], "why": new.get("why_open"),
                            "proposed_if": new.get("proposed_if")}), flush=True)
        files[path] = "".join(json.dumps(record) + "\n" for record in records).encode()
    with json_merge.atomic(out, "wb", sync=False) as whole, tarfile.open(fileobj=whole, mode="w") as tar:
        for path, data in files.items():
            member = tarfile.TarInfo(path)
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))
    return done, tried


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pack")
    ap.add_argument("clues")
    ap.add_argument("out")
    ap.add_argument("--picture")
    ap.add_argument("--ids", nargs="*", default=())
    args = ap.parse_args()
    done, tried = settle_pack(args.pack, args.clues, args.out, args.picture, args.ids)
    print(f"{done} of {tried} open grids settled")


if __name__ == "__main__":
    main()
