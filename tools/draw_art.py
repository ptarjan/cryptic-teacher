#!/usr/bin/env python3
"""Draw a puzzle's artwork (`drawn`, docs/PUZZLE_FORMAT.md) as the app draws it, to lay beside the page.

    python3 tools/draw_art.py listener-1850 ~/art/1850.svg                    # as filed, or else as last typed in listener_shape_eye.tsv
    python3 tools/draw_art.py listener-1850 ~/art/1850.svg --value typed.json # the JSON of one value of `drawn` ("-": from stdin)

The squares are ruled and their lines numbered along the edges, on a board from its centre, so that a place on the page can be
read off. The file must be outside the repository, which holds no pictures. Says what is wrong with the shapes, and draws them
all the same when they can be read. The reader who then finds the drawing right types "same" (drawn_art.agreed).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import drawn_art
import file_typed_pages
import puzzle_paths
import puzzle_schema

TOOLS = Path(__file__).resolve().parent


def white_squares(puzzle):
    """{(x, y)} of the squares some light goes through."""
    out = set()
    for light in [*puzzle["entries"], *(puzzle.get("unclued") or ())]:
        if "cells" in light:
            out |= {(c["x"], c["y"]) for c in light["cells"]}
        elif "position" in light:
            across = light["direction"] == "across"
            out |= {(light["position"]["x"] + i * across, light["position"]["y"] + i * (not across)) for i in range(light["length"])}
    return out


def drawing(puzzle):
    """The SVG of `puzzle` with its art."""
    asked = json.dumps({"puzzle": {k: puzzle[k] for k in ("dimensions", "drawn", "bars", "blank", "board", "marked", "numberedParts") if k in puzzle},
                        "white": sorted(white_squares(puzzle))})
    return subprocess.run(["node", str(TOOLS / "draw_art.js")], input=asked, capture_output=True, text=True, check=True).stdout


def main(argv=None):
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("id")
    args.add_argument("out", type=Path)
    args.add_argument("--value")
    args = args.parse_args(argv)
    if args.out.resolve().is_relative_to(TOOLS.parent):
        raise SystemExit(f"{args.out} is in the repository, which holds no pictures: name a file outside it")
    path = puzzle_paths.find(args.id)
    if not path:
        raise SystemExit(f"no puzzle file of {args.id} here")
    puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
    if args.value:
        puzzle["drawn"] = json.loads(sys.stdin.read() if args.value == "-" else Path(args.value).read_text(encoding="utf-8"))
    elif "drawn" not in puzzle:
        typed = [v for v in file_typed_pages.seen_shapes().get(args.id, {}).get("drawn", ()) if v != "same"]
        if not typed:
            raise SystemExit(f"{args.id} has no `drawn`, filed or typed: give a --value")
        puzzle["drawn"] = typed[-1]
    puzzle = puzzle_schema.order(puzzle)
    if wrong := [why for why in puzzle_schema.validate(puzzle) if "drawn" in why] or drawn_art.written_wrong(puzzle):
        raise SystemExit("\n".join(["these shapes cannot be read:", *wrong]))
    for why in drawn_art.faults(puzzle, white_squares(puzzle)):
        print("WRONG", why)
    args.out.write_text(drawing(puzzle), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()
