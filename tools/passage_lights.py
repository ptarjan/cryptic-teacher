"""A page whose clues are the underlined portions of a passage it prints (Listener 1485, Captain Kidd's cipher): "portions of the
passage have been underlined", and each, "in diagram order", is entered as an anagram or as it stands.

The page prints no clue list: portion 1 is light 1's, portion 2 light 2's. `passage` holds the passage line by line with the
spans of it that are underlined, and each entry's clue is its portion. The lights are one walk through the grid in reading order, cut at a black
square, at every bar at a square's right edge and at the bars on the right-hand frame (`frameBars`), so one may run on from the end of a
row to the start of the next. Each starts at its printed number. A portion is as long as its light; one the paper underlines otherwise
is taken only where our note on the paper's mistakes (paper_notes.py) names that light and quotes the portion."""
import re

import clue_text

KEY = "passage"
SAYS = re.compile(r"\bportions of the passage have been underlined\b.*?\bappear in the passage in diagram order\b")
MARKED = re.compile(r"<u>([^<>]+)</u>")


def said(preamble):
    """Whether the `preamble` says that the lights' clues are the portions underlined in its passage, in order."""
    return bool(SAYS.search(" ".join((preamble or "").split())))


def typed(text):
    """The lines of a reader's .passage file, each underlined portion in <u> marks."""
    return [line.strip() for line in text.splitlines() if line.strip()]


def parted(lines):
    """(`passage` of the `typed` lines: each line's `text` and the spans of it `underlined`, None), or (None, why)."""
    out = []
    for n, line in enumerate(lines, 1):
        text, spans, done = "", [], 0
        for found in MARKED.finditer(line):
            text += line[done:found.start()]
            spans.append({"at": len(text), "length": len(found[1])})
            text, done = text + found[1], found.end()
        text += line[done:]
        if re.search(r"</?u>", text):
            return None, f"line {n} of the passage opens or closes an underline alone"
        out.append({"text": text, **({"underlined": spans} if spans else {})})
    return out, None


def portions(passage):
    """([each underlined portion], None) of a `passage`, or (None, why). One that reaches the end of a line goes on in one that opens
    the next."""
    out, running = [], False
    for n, line in enumerate(passage, 1):
        text, end = line["text"], 0
        for span in line.get("underlined") or ():
            at, stop = span["at"], span["at"] + span["length"]
            if not end <= at < stop <= len(text):
                return None, f"line {n} of the passage: its underlines are not in order on the line"
            if running and not at:
                out[-1] += text[:stop]
            else:
                out.append(text[at:stop])
            end = stop
        running = end == len(text)
    return out, None


def marked(line, mark=str):
    """A `line` of a passage as markup, each underlined span in <u> marks and every other word through `mark`."""
    out, done = "", 0
    for span in line.get("underlined") or ():
        stop = span["at"] + span["length"]
        out += f"{mark(line['text'][done:span['at']])}<u>{mark(line['text'][span['at']:stop])}</u>"
        done = stop
    return out + mark(line["text"][done:])


def walk(rows, frame):
    """The squares (x, y) of each light of the .grid `rows`, in order; `frame`: the rows (from 1) with a bar on the right-hand frame."""
    runs = [[]]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != "#":
                runs[-1].append((x, y))
            if ch in "#r" or x == len(row) - 1 and y + 1 in frame:
                runs.append([])
    return [run for run in runs if run]


def excused(note, number, portion):
    """Whether our `note` on the paper's mistakes names the light `number` and quotes its `portion`."""
    return re.search(rf"(?<!\d){number}, \u201c{re.escape(portion)}\u201d", note or "") is not None


def laid(rows, frame, numbers, passage, note):
    """([(squares, portion) of each light, 1, 2, 3 ...], None) of the page whose .grid is `rows`, its printed `numbers` {(y, x): n}, its
    `frameBars` `frame` and its `passage`; or (None, why)."""
    right = (frame or {}).get("right") or []
    if set(frame or ()) - {"right"} or right != sorted(set(right)) or any(not 1 <= n <= len(rows) for n in right):
        return None, "the bars on the frame are not at rows of the grid, each once and in order"
    if set("".join(rows)) - set(".r#"):
        return None, "the grid prints more than black squares and bars at the right of its squares"
    runs, (said_of, why) = walk(rows, right), portions(passage)
    if why:
        return None, why
    starts = {(run[0][1], run[0][0]): n for n, run in enumerate(runs, 1)}
    if starts != numbers:
        y, x = min(square for square in {*starts, *numbers} if starts.get(square) != numbers.get(square))
        return None, f"row {y + 1}, column {x + 1}: the bars start {starts.get((y, x), 'no light')} there and the page prints {numbers.get((y, x), 'no number')}"
    if len(said_of) != len(runs):
        return None, f"{len(said_of)} portions are underlined for {len(runs)} lights"
    for n, (run, portion) in enumerate(zip(runs, said_of), 1):
        if len(portion) != len(run) and not excused(note, n, portion):
            return None, f"{n}: {portion!r} has {len(portion)} signs and its light {len(run)} squares"
    return [*zip(runs, said_of)], None


def entry(number, run, portion):
    """The light `number`; one that runs on into the next row lists its `cells`. A bracket is a sign of the cipher like any other, so a
    portion with one that has no pair keeps it `asPrinted`: the passage it is cut from was typed alike by two readers."""
    odd = [part for part in dict.fromkeys(portion.split()) if clue_text.unpaired(part) is not None]
    (x, y), on = run[0], run[0][1] != run[-1][1]
    return {"number": number, "direction": "across", "position": {"x": x, "y": y}, "length": len(run),
            **({"cells": [{"x": x, "y": y} for x, y in run]} if on else {}), "clue": {"text": portion, **({"asPrinted": odd} if odd else {})}, "solution": None}


def puzzle_of(built, rows, frame, numbers, lines, preamble, note):
    """(the puzzle `built` (file_gale_listener.build) with these lights, None), or (None, why it is held)."""
    passage, why = parted(lines)
    body, why = (None, why) if why else laid(rows, frame, numbers, passage, note)
    if why:
        return None, f"held: lights from a passage: {why}"
    return {**{k: v for k, v in built.items() if k not in ("unnumberedRuns", "unclued")}, "preamble": preamble, KEY: passage,
            "lightPaths": "line", **({"frameBars": frame} if frame else {}),
            "squareLabels": [[str(numbers.get((y, x), "")) for x in range(len(row))] for y, row in enumerate(rows)],
            "entries": [entry(n, run, portion) for n, (run, portion) in enumerate(body, 1)]}, None


def faults(puzzle, rows):
    """What is wrong with the lights of a puzzle whose preamble `said` so, `rows` its .grid; `passage` is no other's."""
    if not said(puzzle.get("preamble")):
        return [f"{KEY} is for a page whose preamble says its clues are underlined in one (passage_lights)"] if KEY in puzzle else []
    numbers = {(y, x): int(v) for y, row in enumerate(puzzle.get("squareLabels") or []) for x, v in enumerate(row) if v}
    body, why = laid(rows, puzzle.get("frameBars"), numbers, puzzle.get(KEY) or [], puzzle.get("paperErrorNote"))
    if why:
        return [f"lights from a passage: {why}"]
    shown = lambda e: tuple(e.get(k) for k in ("number", "direction", "position", "length", "cells")) + tuple((e.get("clue") or {}).get(k) for k in ("text", "asPrinted"))
    want, got = [shown(entry(n, *light)) for n, light in enumerate(body, 1)], [shown(e) for e in puzzle["entries"]]
    return [] if want == got else ["lights from a passage: the lights or their clues are not those the bars, the numbers and the underlines give"]
