#!/usr/bin/env python3
"""Print everything needed to solve a puzzle cold: the clues and the grid's
own constraints, as text a solver can hold in one piece.

Handing a model the raw puzzle file does not work well — the answers a grid
allows are a function of where entries cross, and that lives in x/y positions
scattered across thirty objects. Precomputing the crossing map turns "letter 3
of 1 across is letter 1 of 3 down" from something to be re-derived per clue
into something stated once, which is the difference between the crossings
being used and being ignored.

Nothing here spends inference or touches the network; it is a view of a file
we already have.

Usage: python3 tools/solve_packet.py 30080
"""
import argparse

import arrow_squares
import barred_lights
import clash_dots
import clash_numbers
import clue_text
import clues_only
import cube
import cuboid
import damaged_print
import definitions
import entry_marks
import entry_method
import full_squares
import grid_parts
import heading_code
import chess_lights
import kept_letters
import left_blank
import open_grid
import paper_notes
import passage_lights
import preamble_grants
import shared_signs
import groups
import known_grids
import label_squares
import letter_sums
import letter_uses
import lettered
import puzzle_paths
import nation_key  # the setters' printed notes for a Nation puzzle
from fetch_puzzle import resolve_puzzle
from puzzle_io import read_puzzle_view
import annex
import groups
from groups import entry_id
import source_rows
import square_values
import step_lists
import stowaways
import third_way
import two_routes
from provenance import model_partial, partial_lights, printed_answers
from puzzle_integrity import grid_of, light_cells   # the hints layer may not import reconstruct_grid (tools/data/layers.json)


def crossing_map(entries):
    """entry id -> [(my position, other entry id, its position)], 1-based."""
    cells = {}
    for e in entries:
        for i, cell in enumerate(groups.cells(e)):
            cells.setdefault(cell, []).append((entry_id(e), i))
    cross = {}
    for occupants in cells.values():
        if len(occupants) < 2:
            continue
        for a_id, a_i in occupants:
            for b_id, b_i in occupants:
                if a_id != b_id:
                    cross.setdefault(a_id, []).append((a_i + 1, b_id, b_i + 1))
    return cross


def label(entry):
    return f"{entry['number']}{'A' if entry['direction'] == 'across' else 'D'}"


#: How a packet tells each kind of `figures`.
FIGURES = {"code": 'this code square ("." is an empty square)',
           "piece": 'this jigsaw piece ("." is a square, "-" none)',
           "stave": "these notes of music",
           "diagram": 'this diagram ("." is an empty square, "#" a black one, "-" none, "4:A" an A in the square numbered 4, brackets a '
                      "circle printed in the square)",
           "sketch": "this small drawing (places are x,y from its top left corner)",
           "box": 'one undivided box for the solver to write in ("." is room for any number of characters; '
                  "the page does not say which character of the answer a printed one is)",
           "lines": 'a box of lines for the solver to write on ("." is a line, after what is printed at its start)'}


def diagram_rows(figure):
    """The rows of a `diagram` as the packet writes them, then its bars, shading and whether the solver fills it."""
    circled = {tuple(at) for at in figure.get("circled") or ()}

    def square(x, y, text):
        number = figure["numbers"][y][x] if "numbers" in figure else ""
        said = f"{number}:{text or '.'}" if number else text or "."
        return f"({said})" if (x, y) in circled else said
    out = [" | ".join(square(x, y, text) for x, text in enumerate(row)) for y, row in enumerate(figure["rows"])]
    for side, mark in (("right of", "r"), ("below", "b")):
        if at := [f"{x},{y}" for y, row in enumerate(figure.get("bars") or ()) for x, ch in enumerate(row) if ch in (mark, "+")]:
            out.append(f"bars {side} the squares (column, row, from 0) {' '.join(at)}")
    if "shaded" in figure:
        out.append(f"shaded squares (column, row, from 0): {' '.join(f'{x},{y}' for x, y in figure['shaded'])}")
    return out + ["its empty squares are for the solver to fill"] * ("fill" in figure)


def sketch_rows(figure):
    """A `sketch` told in words, a line for each thing drawn."""
    def at(place):
        return ",".join(f"{v:g}" for v in place)
    return [f"{at(figure['size']).replace(',', ' wide, ')} high"] + [
        f"a {'dashed ' if 'dashed' in line else ''}{'arrow' if 'arrow' in line else 'line'} {' to '.join(map(at, line['points']))}{', shaded inside' if 'shaded' in line else ''}"
        for line in figure.get("lines") or ()] + [
        f"a circle round {at((x, y))}, radius {r:g}" for x, y, r in figure.get("circles") or ()] + [
        f"{word['text']!r} at {at(word['at'])}" for word in figure.get("words") or ()]


def figure_lines(figure):
    """What the page prints beside its grid, or inside its preamble, as packet lines."""
    kind = figure["kind"]
    where = f"In the preamble, after {figure['after']!r}," if "after" in figure else "Under the grid" if kind == "box" else "Beside the grid"
    rows = diagram_rows(figure) if kind == "diagram" else sketch_rows(figure) if kind == "sketch" \
        else [" ".join(figure["notes"])] if kind == "stave" else [" | ".join(text or "." for text in row) for row in figure["rows"]]
    return [f"{where} it prints {FIGURES[kind]}{': ' + figure['name'] if 'name' in figure else ''}",
            *(f"  its {side} side is named {' | '.join(labels)}" for side, labels in (figure.get("edges") or {}).items()),
            *("  " + row for row in rows), ""]


def preamble_lines(puzzle):
    """The paper's preamble, verbatim, as packet lines (none when the puzzle has none): a
    misprint, jumbled or themed puzzle cannot be solved without the rules it prints."""
    out = []
    if text := (puzzle.get("preamble") or "").strip():
        out += ["PREAMBLE (the paper's own instructions, verbatim; they govern how the clues "
                "and answers work):", text, ""]
        if damaged_print.MARK in text:
            out += [f"A {damaged_print.MARK} in it is a word the print has lost, of unknown length: nobody can read it, so quote it as it stands.", ""]
    for table in groups.preamble_tables(puzzle.get("preambleTable")):
        out += [f"It prints this table after {table['after']!r}:", *("  " + " | ".join(cell or "." for cell in row) for row in table["rows"]), ""]
    if steps := puzzle.get("steps"):
        out += ["Each clue is a step of this list, which the page prints under its table of lights:",
                *("  " + line for line in step_lists.lines(steps)), ""]
    if lines := puzzle.get("passage"):
        out += ["The passage it prints, line by line, the portions it underlines in <u> marks (each is the clue of one light, in order):",
                *("  " + passage_lights.marked(line) for line in lines), ""]
    for figure in puzzle.get("figures") or ():
        out += figure_lines(figure)
    if "magicSquare" in puzzle:
        out += ['That empty diagram is the magic square. In the fill give its rows beside the lights, as "magicSquare": "492/357/816".', ""]
    if any(preamble_grants.CLUE_READS in g["grants"] for g in puzzle.get("preambleGrants") or []):
        out += ['The preamble says clues are not solved as printed. In the fill give each such answer "reads", the whole clue '
                'put right, which its definition then quotes; for a code, also "clueCode" beside the entries: "WORD", the code word '
                'their letters are written in rows under, or, where one rule changes each letter for another, the letter each '
                'is printed as, {"A": "X", ...}, or a list of those where the page uses several ciphers. The '
                "check holds each to what the page prints, letter for letter.", ""]
    out += entry_marks.told(puzzle) + clash_numbers.told(puzzle) + heading_code.told(puzzle) + clash_dots.told(puzzle) + arrow_squares.told(puzzle)
    entries = puzzle.get("entries") or []
    if held := [entry_id(e) for e in entries if definitions.misplaced_definitions(puzzle, entry_id(e))]:
        lists = {i.rpartition("-")[2] for i in held}
        which = f" ({lists.pop()} clues)" if len(lists) == 1 and len(held) < len(entries) else ""
        out += [f"What to give for each clue that belongs as a whole to another light{which}: {definitions.misplaced_owed(puzzle)}.", ""]
    if entry_method.stated(puzzle):
        out += ["In the fill give each answer plain, as its clue has it, and an answer for every light: the check works out from the crossings that "
                "clash how the page has its squares entered, and enters the answers so. Two letters may clash only where that one method gives both the same."]
    if left_blank.words_of(puzzle):
        out += ["One letter of the alphabet is subtracted from every answer that has it, and the additions are squares left blank. In the fill give each answer as "
                "it goes in, with a stroke between squares and nothing where one is blank (\"A/N//T\"), and the whole answer, as the clue counts it, as its \"from\"."]
    if traded := preamble_grants.swapped(puzzle):
        out += [f"By the preamble, as a person read it, the definitions are swapped in pairs: each of the {len(traded)} clues with words of its own has the "
                "wordplay of its own light and, at one end, the definition of another light of the same length, whose clue holds this one's. "
                "In the fill give each light the definition that fits its answer, verbatim from that other clue. A light with no clue "
                "takes no definition; where the preamble puts its definition among the clues as extra words, those words belong to neither "
                "the wordplay nor the definition of the clue they stand in.", ""]
    for g in puzzle.get("preambleGrants") or []:
        if preamble_grants.TWO_STEPS in g["grants"]:
            says = "The paper's own note" if preamble_grants.quoted_note(puzzle, g) else "A message the clues spell"
            out += [f"{says} says how {g['count']} answers are altered twice before entry, {g['words']!r}: "
                    + ", or ".join(" then ".join(chain) for chain in g["chains"])
                    + '. Give each as entered, the whole answer as "from" and the word between the two steps as "via": ["..."].', ""]
    if over := preamble_grants.by_counts(puzzle):
        out += ["The counts are of whole words; a light with fewer squares holds several letters in some of them: "
                + ", ".join(f"{light} ({count})" for light, count in over.items())
                + '. Give such an answer cut at its squares, "DO/U/B/LE": an answer that crosses a full square has the same letters '
                "there, and no other way to cut the answers may agree everywhere with as few full squares.", ""]
    if shared_signs.entering_left(puzzle):
        out += ["The preamble leaves how answers are entered to you. Where a square turns out to hold a printed sign (one of "
                f"{' '.join(source_rows.SYMBOL_NAMES)}), give the squares as the answer and the word beside it: "
                '{"answer": "RE#ED", "from": "REHASHED", "definition": ...}. A sign may stand for its whole name in each answer, '
                "or have its name split between the two answers that cross there.", ""]
    if isinstance(own := puzzle.get("alphabet"), dict):
        out += [f"Some answers go into the grid translated into {own['some'].capitalize()}, in its own capitals, and their lights are as long as the "
                "translation. Where such a light crosses an English one the square holds a letter that looks the same in both "
                "(\u0412 and B, \u041d and H, \u0420 and P, \u0421 and C, \u0423 and Y, \u0425 and X). Give both words: "
                '{"answer": "\u0421\u0410\u0420\u0410\u0419", "from": "SHED", "definition": ...}.', ""]
    elif own:
        out += [f"THE ANSWERS ARE IN {own.upper()}: give each in that alphabet's capitals, without accents, a letter a square, and never in ours.", ""]
    if letter_sums.KEY in puzzle:
        out += [f"THE CLUES ARE SUMS: {letter_sums.told(puzzle)}.", ""] + ([
            f"python3 tools/search_sums.py {puzzle.get('id', '<id>')} 8-down \"? = 2 * @\" --pattern \"..R..\" prints every answer that makes an equation true, "
            "@ any word of the lexicon and n any whole number; --with 5D=WORD gives it an answer you have. Search a clue there before you weigh "
            "its words, and narrow it by the crossings.", ""] if puzzle[letter_sums.KEY]["in"] == "letters" else [])
    if said := puzzle.get("respelt"):
        out += [(f"Each answer of {said['length']} letters" if "length" in said else "An answer the preamble speaks of")
                + " goes into the grid as the dictionary's pronunciation of it, not as it is spelt, and its light is as long as that. "
                "The primary stress mark has a square of its own, given as an apostrophe, and so has a hyphen; leave out the accent "
                'over a letter, and give a schwa as E: {"answer": "MIS\'HIT", "from": "MISHIT", "definition": ...}.', ""]
    if note := puzzle.get("paperErrorNote"):
        out += [f"NOTE ({paper_notes.IS}):", note, ""]
    return out


#: What a `cited` page asks whose labels are the squares (tools/index_marks.py).
#: The `arms` of a board of squares (open_grid.box_arms_faults).
BOX_ARMS = ("Each clue is a box whose sides are a, b and c and whose longest diagonal is d, and its answer is a and then b in the letters that stand for the "
            "digits of base 24, joined. Each is written outwards from the shaded cell that prints the clue's letter, in a straight line of white cells, and ends "
            "before a shaded cell or at the edge; b runs a quarter turn clockwise of a. The clue counts the digits of a, b and c. Give the path of a's cells and then "
            "b's, without the shaded one, and every row with its letters, the printed ones too; no cell is left empty.")
LABELLED = ("Each clue leads to a name, which its count is of, and is labelled with the numbers of two squares. The name does not go in as "
            "it is: a two-letter form of it does, one letter in each of the two squares, in order, and the solved grid explains what the "
            "form is. Give each line its two letters as \"answer\" and the name as \"from\".")
#: What an `openGrid`'s way (tools/open_grid.py) asks of a line's answer in the grid.
OPEN_WAYS = {
    "batches": "The grid is a magic square: its numbers go once each, and every row, column and diagonal has one sum. Each clue leads to one of "
               "the numbers of the row its batch is headed with, but not one printed there, and no clue says which square: the sums do.",
    "cited": "Each clue prints the square of every letter of its answer, in order, as the preamble names them: the letters go in "
             "those squares, and each row holds what lands in it, a square with nothing in it left empty (\"A/B//C\"). Give a line a "
             "\"path\" (column,row from 0 of each letter) only where one of its references is a misprint that names no square.",
    "cardinal": "Each answer reads in one straight line left, right, up or down from the square of its number, on at the opposite "
                "edge.",
    "straight": "Each answer reads in one straight line, in any of the eight directions, from the square of its number, on at "
                "the opposite edge.",
    "stairs": "Each answer reads from the square of its number one square right, then one down, and so on in turn.",
    "diagonal": "Each answer reads along a diagonal, as a bishop moves, up or down from the square of its number, not past an edge.",
    "touching": "Each answer reads from the square of its number to one touching it, and so on, no square twice.",
    "heading": "Each answer reads right or down from the square of its number, as its list is headed; where the list has no Across "
               "and Down, which of the two is for you to find, and two clues of one number go one each way. It goes past no edge and "
               "through no printed bar, and stops where the next answer that way begins.",
    "plain": "Each answer reads across or down, as its list is headed.",
    "either": "Each answer reads across or down.",
    "joined": "A line's label names the lights its answer is cut into, in order, one for each part of its count (33-38A-24A: the first is "
              "of the list it is in). B is an across light read backwards, U a down one. The bars and the numbers are for you to find: "
              "every run of two squares or more between bars is a light some label names, and the numbers go in reading order as usual. "
              "Give the bars in the fill as \"solvedBars\": a string for each row, \"r\" a bar right of the square, \"b\" one under it, "
              "\"+\" both, \".\" neither.",
    "spans": "A line's label names the light or lights its answer is entered in, in order (\"1 and 3\": 1 then 3, of the list the line is "
             "in; \"24 and 47 down\": 24 then 47 down), and its one count covers them all; a light named in such a label may be one square "
             "long. The bars and the numbers are for you to find: every run of two squares or more between bars is a light some label "
             "names, every square is in a named light, and the numbers go in reading order as usual. Give the bars in the fill as "
             "\"solvedBars\": a string for each row, \"r\" a bar right of the square, \"b\" one under it, \"+\" both, \".\" neither.",
    "string": "Each answer reads along the rows, each joined on to the next, or down the columns, joined the same way. "
              "A top row or a left column that a printed bar cuts off along its whole length is no part of these.",
    "cyclic": "Each row and each column is a ring of three words that fill it, the last running on from its end to its start. "
              "The letter of a clue's label is the one at the edge of its row or column. The words stand in the order of their "
              "clues, or in reverse where the label says R. Where one line clues all three, give them run together.",
    "dial": "The rows are the discs of a lock, the outer one first, each with its squares clockwise from the one under the arrow. "
            "A clue's label is the turns made before it, a disc each from the outer one in (2L: two squares anticlockwise; 1R: "
            "one clockwise), on from where the clue above left them; the first clue's discs stand as given. Each answer then "
            "reads inwards under the arrow, past the squares left empty.",
    "coordinates": "The clues whose numbers the grid prints are its edges: the answer of one that reads down gives a letter to each row, "
                   "that of one that reads across a letter to each column, as far as the next edge. Any other label is a row's letter and "
                   "a column's, and its answer starts at that square and reads across or down. A letter twice in an edge names more "
                   "squares than one, and the page may have a label's two letters the other way about.",
    "feet": "Each numbered line is a hexameter: its answers, run together, cut in six feet. The dactyls, three letters each, fill the rows "
            "in order; the spondees, two letters each, fill the columns in order, each column from the top. The lines lose a few "
            "letters by elision, which spell a word the preamble names. Give each answer whole, and each row's letters.",
    "games": "Each clue is a game and each letter of its answer a point, won by A or by B. A's points, in the order of the clues, fill the rows "
             "left to right, top to bottom; B's fill the same squares column by column, each from the top. So each answer is cut, letter by "
             "letter in order, between the next squares of the two. Give each answer whole, and each row's letters.",
    "edge": "Each line is named by a row or a column, and its answers read along it.",
    "sum": "Each row is a suit of a pack of cards, S, H, D and C, a card a square (A K Q J 10 9 ... 2); give it with strokes, a "
           "square between two: \"A/10/9/...\". A line's label is squares, a column and the rows it runs between or a row and the "
           "columns, and with A=1 ... Z=26 the letters of its answer add up to their cards: J is 14, Q 16, K 18, A 20, any other its number.",
    "value": "Each line's two answers are given run together, the one of eight letters first, and their letter goes in the "
             "square of the line's number.",
    "strides": "Each answer starts in the square of its number and goes on along its row (Across) or its column (Down) by as many "
               "squares at a time as its number, each row and column being a loop.",
    "quadrangle": "An odd number's answer starts in its square and goes on in every other square, straight left, right, up "
                  "or down, not past an edge. An even number's goes diagonally from square to square, and off a wall at 90 "
                  "degrees.",
    "reflect": "Each answer starts in the square of its number and goes straight in one of the 8 directions; from the edge it "
               "comes back along the same line, its next letter replacing the one in the edge square, and so on. The rows give "
               "the letters that stay.",
    "snooker": "Each answer starts in the square of its number and goes straight or diagonally from square to square, and off "
               "an edge at 90 degrees. Six end in the pockets, one in each (the corners and the middles of the long sides): the "
               "last two letters are in the pocket, and the square beside it holds the letter before them, which other lines "
               "through the square share. Give that square all three, its row with strokes: \"ATE/A/B/...\".",
    "split": "A line's answer is given whole. It is cut in two parts of two letters or more, which differ in length by the "
             "number its clue prints; one part reads across and the other down, and they cross, on a letter both have, in the "
             "square of the line's number.",
    "points": "A line's answer is given whole. Its letters N, E, S and W are not entered: they are the directions it takes from "
              "the square of its number, one or two together (S and E: south, east or south-east). The number its clue prints is "
              "the squares it uses, one it comes back to counted once. Every square of the grid is used at least twice.",
    "path": "Each answer starts in the square of its number; how it goes on is for you to find.",
    "sixways": "The board is of hexagons, each row half a hexagon along from the next. Each answer starts in the hexagon that prints "
               "its number and runs straight from there in any one of the six directions, stopping at the edge.",
    "strips": "The board is of triangles, and its rows are the strips between its level lines, top to bottom. Each answer starts in "
              "the triangle of its number and goes from triangle to triangle over their sides, straight along one of the three "
              "strips through it, one way or the other.",
    "chess": "A line's label gives the squares of its answer's first and last letters. From one letter to the next it goes to "
             "another numbered square by a king's move (K: one square, any direction) or a rook's (R: along the row or column, "
             "over any number of squares). Every numbered square is used twice, and only twice.",
    "compass": "A line's answer is given whole, and its clue counts all its letters. Its N, E, S and W are not entered: they are the "
               "points of the compass, one letter or two together (N, NE, E, SE, S, SW, W, NW), each the way to the letters after it, "
               "which go straight on until the next. The first letter entered goes in the square of the line's number, and those "
               "before any point of the compass go on from there in any one direction.",
    "knights": "Each answer starts in the square of its number and runs along its row (across) or down its column (down), past no bar. After "
               "its first letter in the square the page marks with dashes, each further letter is a knight's move from the one before, in or "
               "out of that square, and bars count no more. An answer that never comes to that square ends at a bar or the edge.",
    "mines": "Each answer starts in the square its clue names and goes straight on, in any of the eight directions. Some squares, "
             "which the page does not show, hold mines and no letter: before one of those, and nowhere else, a line turns, to any "
             "other direction. It ends at the grid's edge or before a mine. Every other square is used at least twice, and lines "
             "come up against each mine at least twice.",
    "pieces": "A line with a number reads along its row from there. Each other answer goes into the shapes the page prints beside its "
              "grid, turned but not turned over: as many letters to a shape as it has squares, one shape after another, the two "
              "sharing a side. In a shape the letters go from square to square over their sides, either way; in one with a stem (a "
              "T) the stem is the first letter or the last, and the rest go along the straight line. The shapes fall from the top in "
              "the order of their clues, on to the floor or the shapes there, and fill the grid.",
    "own": "Each answer starts in the square of its number, and each line says which of two ways it goes. Up: in one straight line, "
           "up or up at 45 degrees, not past an edge. Down: from square to touching square, sideways, down or down aslant, never "
           "upwards, no square twice.",
    "block": "The grid's parts are the layers of a solid, in order, a square of one behind the same square of the next. Each answer "
             "starts in the square of its number and goes from square to square parallel to the solid's edges, in one of six "
             "directions, through the layers too, never twice through one square. After a letter whose value (A=1, B=2 ...) divides "
             "by 5, and where its next step would leave the solid, it turns 90 degrees; anywhere else it goes straight on.",
    "armorial": "Each answer starts in the square of its number and goes straight across, straight down, down at 45 degrees to the "
                "right or to the left, or as a chevron: up at 45 degrees to the right as far as one square, and from there down at "
                "45 degrees to the right. It does not go past an edge. The clue's kind says which, as the preamble has it. A square "
                "that takes several letters of an answer has them all between two strokes in its row: \"R/O/SE\" puts two "
                "in the third.",
    "jigsaw": "The two answers with a row's number fill that row between them, either first. Each other answer is the letters of one "
              "of the pieces the page prints beside its grid, which fill the grid without overlapping. Turned any way they still "
              "fit; where the page lays them face down, as printed they are mirror images. One piece may be the wrong one: its line "
              "alone has no path, and its answer's letters are not in the squares it covers.",
    "pentominoes": "Each answer's five digits fill, one a square and in any order, the piece of its clue's number, printed beside the "
                   "grid. The pieces fill the grid without overlapping, turned any way but never turned over. One whose number is "
                   "printed in the grid lies there, where the bars shut it in. The filled grid is the same in both mirrors, left "
                   "to right and top to bottom.",
    "masonry": "The grid is a brick wall, a letter to a brick. Each line goes in the row (Across) or the column (Down) of its letter, and the lines of one "
               "stand in the order they go in, with bricks between them or none. A column takes one brick from each row: a whole one under its letter, and "
               "in every other row either of the two bricks that reach into it, whichever the crossing needs, and no brick serves two columns. The bars are "
               "not printed but for those shown, and the answers stand the same way after half a turn, except in the columns beside the hole. "
               "Give each line's path, and every row with a letter a brick; a brick no answer uses is nothing between two strokes, \"A/B//C\".",
    "arms": "Each clue is the side of a triangle opposite a grey cell (shaded in the diagram), and its answer is the other two sides, a and b, their digits "
            "joined. Each is written outwards from that cell in a straight line of white cells, and ends before a grey cell or at the edge; the "
            "second runs 60 degrees clockwise of the first where the grey cell is on the edge, and 120 degrees elsewhere. So the clue's square is a*a + b*b - a*b "
            "at the edge and a*a + b*b + a*b elsewhere. The clue's own letter goes in the grey cell. Give the path of the digits alone, "
            "first arm and then second, and every row (a line of hexagons down to the right), with its letters; a cell that is left empty is nothing between two strokes, \"1/2//A\". Turned by 120 degrees "
            "a right grid is still right: give one.",
    "centred": "The answer of a line named by a letter is the nine letters of the 3 x 3 block of squares centred on that letter, in any "
               "order; blocks share the squares between them. The answer of a numbered line starts in the square of its number and goes "
               "from square to touching square, aslant too, none twice and never over a square a letter is printed in, and ends in a "
               "square touching the next number, or on that number where no clue has it. A line whose label names two lights (1A/40D: 1 across and 40 down, between the "
               "bars) has half of its answer in each, either half first. No path is asked for.",
    "bends": "Each answer starts in a numbered square, runs straight in one of the eight directions, turns once, and runs straight on to end in a "
             "numbered square, over no square twice. The preamble gives the first clue's start. The answers make one chain: each starts in the square where "
             "the one before it ends. The list is not in the chain's order, and its own numbers are not the squares'. Every number "
             "is the start or the finish of some answer.",
    "maze": "The diagram's bars are the walls of a maze. Each answer starts in the square of its number and goes left, right or down from "
            "square to square, never up, through no bar and over no square twice, and finishes at a dead end; one answer, the way out, "
            "finishes instead at the bottom right square.",
    "boustrophedon": "The answers go in the clues' order along one track: down the first column, up the next and so on to the last, then "
            "along the rows from where the columns end, first leftwards, then rightwards. Each answer starts after the one before ends, "
            "with at most a few squares skipped. State each line's squares.",
    "superimposed": "Two puzzles share the grid. A row or column letter has two answers that go forward along that row or column and "
                    "take every square of it between them, the first listed from its first square. A label such as ej-an runs straight from "
                    "row e, column j to row a, column n. State each line's squares.",
    "snakes": "The board is a snakes-and-ladders board, square 1 at the bottom left, the rows numbered alternately to the right and "
              "to the left. Each list is one player's throws from square 1: a word takes the squares after the word before. A Ladder-word "
              "starts on the last square of the word before and goes straight up; a Snake-word starts there and goes a row down at each "
              "step, one column to either side. State each line's squares.",
    "aslant": "Each line is named by the two printed numbers its answer starts and ends at, and the answer runs aslant from the first to the "
              "second, straight or with one change of direction; its length is the longer of the two distances, counting both ends. Where a "
              "line names several pairs, its answer fills them one after another, and a pair named twice is gone over twice. State "
              "each line's squares, in the order of its answer's letters.",
    "chequers": "A line named by pairs of numbers runs straight from the first of each pair to the second, and the figures after its "
                "clue are its length and the sum of its letters, A = 1. The lines A, B, C and so on, with their sum alone, go along the "
                "clockwise spiral from the top left square, each in alternate squares from the first blank one, and one marked (R) goes in "
                "reversed. State each line's squares, in the order of its answer's letters.",
    "rounds": "Each row and column is three holes in order, end to end. The lines stand four to a hole, in hole order. State "
              "each line's squares.",
    "chessmen": "The top and bottom rows come first. Then each piece's words, in turn, each move starting on the last letter of "
                "the one before, from its back-row square to a square of its kind in the bottom row. State each line's squares.",
    "chessboard": "The board is empty but for the piece named: White's men start on the bottom two rows and Black's on the top two, the "
                  "Queen's Rook's file on the left. Each line starts on its man's own square and makes three of his moves, a pawn's first "
                  "of one square or two. Two different lines use every square. State each line's four squares, landings only, "
                  "and where the letters go in in another order than the answer's, the answer as `from`.",
    "doublemoves": "The board is empty but for the piece named, White's on the bottom row and Black's on the top one, the Queen's Rook's file on "
                   "the left, and each side counts the ranks from its own. Each line goes from its piece's own square, by two of its moves, to "
                   "the square named, with a letter in every square it starts on, passes over or lands on and none on its own first rank "
                   "but the first; a knight passes over the square beside him or aslant of him on his way. State each line's squares.",
    "tours": "Two knights each go round every square that holds a letter once and come back to their start: the squares of one list's answers, one "
             "after another, are one knight's tour, each answer starting at its printed number. The second half of a tour is its first half "
             "turned half round, and on a cube its sides fold. State each line's squares.",
    "bricks": "Each brick's line gives its word as `from` and states the squares of its brick left to right, top to bottom. The "
              "lines for the rows follow, the first at the bottom.",
    "isosceles": "Each clue gives three words of one triangle whose number is at its apex: two sides of one length, each running from the "
                 "apex aslant, a square at a time, and a base read left to right that joins their ends, so one letter short of both together. "
                 "It stands either way up, and the triangles use every square. The diagram prints only some of the numbers. Give each line's "
                 "answer as the base, the left side and the right side end to end.",
    "bishops": "Each clue has two answers, one for each bishop, each from a square that prints its number to the next pawn (a block) or "
               "the edge, diagonally to the side its list's heading says: one bishop always goes down, the other always up, on the "
               "other colour. Give the two end to end, the one going down first.",
    "series": "The lines take, in clue order, the squares that the preamble's digit series name in overlapping pairs, one chain "
              "after another. State each line's squares.",
    "chain": "One clockwise spiral from the first numbered square to the middle holds the numbered lines' answers, end to end in an "
             "order you find. A line named by two numbers runs straight from the first square to the second. State each line's squares.",
    "golf": "The grid is a golf course. A line with a number is a hole: from its tee (printed for 1 and 10, else beside the green "
            "before) straight or with one right-angle turn to a circled green, no two holes sharing a square. A line with a letter "
            "goes straight down that column. State each line's squares.",
    "courses": "Each clue is two clues, one to a golf course. The light of each is a whole light between bars from a square that prints "
               "its number, and both begin beside the ends of the two lights before. Answer a line with its two lights as they are "
               "entered, one after the other, and state each line's squares.",
    "interlock": "The bars bound every light, and the lights are one closed chain, across and down by turns, each crossing the next and the last the "
                 "first. Each clue is two clues side by side, for a light across and then the down one that crosses it. Answer a line with "
                 "both, one after the other, and state each line's squares.",
    "pipes": "Each list is one pipe, its answers end to end from an inlet at the top to an outlet at the bottom. The letter in a square fixes "
             "which of the three ways both pieces of pipe there run, the same for that letter everywhere; a pipe that leaves the edge comes "
             "back by the next side along it. Every square is passed exactly twice. State each line's squares.",
    "turns": "Each answer sets off from its number the way its list is headed, a letter to a square, and each N, E, S or W in it turns the "
             "letters after it that way. NE, NW, SE and SW take one square and turn them aslant. State each line's squares, the "
             "square of such a pair twice.",
    "elbow": "Each answer is the across light that starts at its number followed by a down light, or a down light read upwards "
             "followed by that across light read backwards, half of them each way; every down light serves one answer. State each "
             "line's squares.",
    "walk": "The list is four paths, each from a corner. The answers of a path, end to end, are one walk, a letter to a square, across or down from "
            "square to touching square and back over squares where it likes: each answer starts in its numbered square, which touches the last "
            "square of the one before. One path alone ends on the central square, whose letter is X. In all four walks together two steps "
            "stand still, the next letter in the same square, and every square but the central one is used exactly twice.",
    "rows": "Each answer fills a whole row of the grid, left to right, and the order of the rows is for you to find: one of the answers also reads down a "
            "column in each of the groups of columns the preamble names. The letters of each answer stand together in its clue, mixed.",
    "folds": "The diagram is the net of a cube. Each light starts at the square its clue names by the letters and numbers at the edges, and runs "
             "straight or diagonally, as its list says, going on over an edge of the folded cube to the next face. Which way it sets out is yours to find. The "
             "two figures after a clue count its colours and their sum, not its letters. Give each light's `path`.",
    "kings": "Every clue names its squares by the letters and numbers at the edges. One under Across or Down names the first square of its light, which "
             "runs on to the next printed bar or the edge. Any other names the first and the last square of a path: its answer goes from the one "
             "to the other, a letter to a square, each step to a square that touches the last, aslant too, over bars and no square "
             "twice. The path between is yours to find, by the letters of the lights it crosses. Give each line's `path`, the straight ones too.",
    "cuboid": "The diagram is the layers of a cuboid, front to back. A line's numbers fix its squares, and each line lists them: there is no path to "
              "find. A Width answer loses one letter wherever it occurs: its `answer` is the letters that go in, and its `from` the whole word.",
    "cube": "The diagram is the net of a cube. Each numbered answer runs diagonally across one face from its number; a number with R in the list runs "
            "the other way, to end at it. The letters of each lettered answer go in the squares of its face that no diagonal crosses, in an order "
            "the solver finds: the one that makes words of the face's unclued lights across and down. Its `path` gives their squares in the "
            "order of the answer's letters. Squares along borders that meet when the cube is folded hold the same letter.",
    "spiral": "The Along answers, end to end in the order of their clues, are one spiral over the whole grid, from a corner in to the "
              "middle or out from there. Each Athwart number goes straight in from the edge across the coils, as far as its answer has "
              "letters and no further than where the spiral turns to run beside it; an answer with two numbers goes on at the second. The "
              "numbers go round the edge as the spiral does, and not every row and column has one.",
    None: "Each answer runs through the square of its number; how it is entered is for you to find.",
}
#: Of an `own` page whose list does not say which of its two ways a line goes (Listener 1205).
EITHER_WAY = ("Each answer starts in the square of its number and goes one of two ways, which the list does not say. Up: in one "
              "straight line, up or up at 45 degrees, not past an edge. Or: from square to touching square, sideways, down or down "
              "aslant, never upwards, no square twice.")
#: Of a page that prints where its lines start: nothing is missing from it, and a run is not to give it up as if something were.
TRACED = ("THE LIGHTS ARE TRACED: the page prints no more of a light than the square it starts in, its number in the plan above{bars}, and "
          "any count its clue has. You trace it on from there. Nothing is missing from this packet, so that is no reason to withdraw.")
#: How such a fill may be given (open_grid.rows_traced).
GIVE_TRACED = ('Instead of the rows you may give every line\'s "path", the column and row of each square, from 0 at the top left, in the '
               'order of its letters ("1-offgrid": {"answer": "CAT", "definition": "Pet", "path": "0,0 1,0 1,1"}, as JSON), and no row: '
               "the check works the rows out.")
#: The same of a page whose lines state their paths anyway.
ROWS_FROM_PATHS = "With every line's path given you may leave the rows out: the check works them out."
#: Where the page prints no number and its clues name their squares.
NAMED_SQUARES = "The square of a line's number is the one its label names, given after its clue as column,row from 0."
#: What stands on a `board` of octagons.
OCTAGONS = ("The grid is octagons and small squares by turns, {first} first at the top left. An octagon touches the eight squares "
            "about it; a small square touches only the four octagons at its sides, so no line leaves it aslant.")
#: What the fill of an `openGrid` whose lines state their own squares (open_grid.STATED) gives with each.
GIVE_PATH = ('Beside each line\'s "answer" and "definition" give "path", the column and row of each square it enters a letter in, '
             'from 0 at the top left, in the order of its letters: "1-offgrid": {"answer": "CAT", "definition": "Pet", "path": '
             '"0,0 1,1 2,2"}. Write the fill as JSON. The check passes only paths that follow one method and cross often enough '
             "to prove it: bends made to fit an answer are refused.")
#: Of a page that has unclued entries beside its lines (open_grid.unclued_said).
UNCLUED_PATHS = ("The {many} unclued entries are in no list: give each as well, \"1-unclued\": {{\"answer\": ..., \"path\": ...}}. They are "
                 "real words or phrases and run by the same method as the rest; the squares that only they use hold their letters.")
#: And of a cuboid (cuboid.edge_path_faults), whose lines need no path: the run of words round its edges does.
EDGE_PATH = ("The words round the edges are in no list: give them as one more, \"1-unclued\": {\"answer\": ..., \"path\": ...}, all of them run "
             "together, where \"path\" is every square they take, in order, as \"column,row\" counted from 0 at the top left of the whole diagram "
             "(\"0,0 1,0 2,0\"). They go from square to touching square of the cuboid along its edges, from one layer to the next too, and into "
             "no square twice; the squares that no line uses hold their letters.")
#: Of a page some of whose answers run off its edge (open_grid.runs_out).
RUNS_OUT = ("An answer too long for the grid goes straight to the edge and past it: give the whole of it, with the \"path\" of only the "
            "squares it has in the grid.")
#: Of a `heading` page that has lines beside those (open_grid.free_lines).
FREE_LINES = ("The lines {names} start at no number the grid prints and go a way of their own, which is for you to find. For those "
              "alone: ")
#: Of a page that prints only some of the numbers its list has (open_grid.in_order).
UNPRINTED = ("The grid prints only some of the numbers. The others are the list's alone, and go along the rows in turn: each number's "
             "square comes after that of the number before it.")
#: Of a page that clues its lines of crosses (open_grid.morse_faults).
MORSE_LINES = ("The grid prints no bar, only a cross at each corner of its squares. The clues named by letters are of the lines of "
               "crosses: the upright ones from left to right, both edges with them, then the level ones from top to bottom. Such an "
               "answer goes in no square. In Morse, with no gap between letters, it is exactly one dot or dash for each space between "
               "two crosses, from the top or the left, and a dash is a bar. The runs of three squares or more between the bars are "
               "the numbered answers, in the order of their lists.")
GIVE_SHAPES = ('Beside the "answer" and "definition" of each line with no number give "path", the column and row of the square of each '
               'of its letters, from 0 at the top left, in their order: "20-offgrid": {"answer": "LAMB", "definition": "Meat", "path": '
               '"0,0 0,1 0,2 1,2"}. Write the fill as JSON.')
#: And of one whose lines must prove where they lie (open_grid.CROSSED).
PROVE_PATHS = ("Every line must cross another, and every letter of a row must be on a line. A square no line runs through is "
               "nothing between two strokes, a letter a square: \"A/B//C\".")


#: Of a page that marks one whole answer in one square (preamble_grants.MARKED_SQUARE).
MARKED_SQUARE = ("One answer, the one at {number}, is no line of letters: the whole of it is marked in one square. Its \"path\" is that square "
                 "alone, whose letter in the rows is its first, as the answers that cross there have it. Number the squares where the lines "
                 "start, along the rows in turn, and it has to be number {number}.")
#: Of a page that enters only some of each answer's letters (kept_letters).
KEPT_LETTERS = ('A line goes in as its letters among {kept} alone, and its clue counts the whole answer: give both, "1-offgrid": {{"answer": '
                '"<the letters entered>", "from": "<the whole answer>", "definition": ...}}. The lines fill the grid: they cut every row and '
                "every column into whole entries, each line used once. An answer with none of those letters enters nothing: give it whole, "
                "with no `from`.")
#: The same of a chess board (chess_lights), whose lines cut no row.
KEPT_ON_BOARD = ('A line goes in as its letters among {kept} alone, and its clue counts the whole answer: give both, "1-offgrid": {{"answer": '
                 '"<the letters entered>", "from": "<the whole answer>", "definition": ..., "path": "0,7 0,5 2,5 2,1"}}. A line the preamble '
                 'enters in reverse also gives "via": ["<the letters before they are reversed>"].')


#: How a solve finds where the lines of a page of open_grid.LAID run.
PLACE_LINES = ("WHERE THEY RUN: python3 tools/place_lines.py {id} --fill <your fill> takes the answers you have so far, any number of "
               "them missing (none: leave --fill out), and prints the directions they force, the letters fixed, the pattern of each "
               "unsolved line and any answers that contradict one another. Run it first and after each pass; once every "
               "square is fixed, its rows are your fill's.")


#: What an `edge` page says of the clues that share a name (open_grid.ORDERS).
EDGE_ORDERS = {
    "printed": "Answers that share a row or column stand in it in the order of their clues, and share no square.",
    "any": "Answers that share a row or column share no square, and the page does not say which comes first.",
    "first": "The first clue under a name is to the answer that stands whole in that row, not cut by the edge. Each further one is of "
             "another row, one a row, for you to find.",
}


def edge_said(puzzle):
    """What the packet of an `edge` page says of its lines past OPEN_WAYS."""
    said = puzzle["openGrid"]
    parts = [f"The {'rows' if way == 'across' else 'columns'} clued are those of the {cols} by {rows} squares from column {x}, row {y} (from 0)."
             for way in ("across", "down") if way in said for x, y, cols, rows in [said[way]]]
    parts += [f"No clue is given to {'row' if way == 'across' else 'column'} {', '.join(names)}." for way, names in (said.get("unclued") or {}).items()]
    return " ".join(["", EDGE_ORDERS.get(said.get("order"), ""), *(["The row or column a line names is the one its answer begins in: where it does not fit, it goes on at the start of the "
                        "next row or column" + (", and from the last to the first." if said.get("wraps") else ", and none goes past the last.")]
                       if said.get("runsOn") else ["A row or column goes on over the edge to its other end."] if said.get("wraps") else []),
                     *([f"The {said['plain']} clues name no line: each answer reads {said['plain']} somewhere in the grid."] if "plain" in said else []),
                     *(["Each row has one square where the across and the down answer put different letters: write both there, as \"A/BC/D\"."]
                       if "rowClash" in said else []),
                     *(["In the squares the preamble says have clashes the across and the down answer put different letters: write both there, as \"A/BC/D\"."]
                       if "clashes" in said else []),
                     *(["The number in square brackets after a line's name is how many bars its row or column has, those printed among them. Its counts are of "
                        "the parts that fill it from end to end: give all its letters, for a line marked (rev) from its last square to its first."]
                       if "barsCounted" in said else []),
                     *(["The clues of the first list name no line: each has two answers, one along each of two strokes that cross. Give the longer, then the shorter, run together."]
                       if "crosses" in said else []),
                     *parts, "Where one line has several answers, give them run together as they stand in the grid."])


def named_squares(puzzle):
    """{k: the squares line k of an `edge` page is named by, in words}."""
    out = {}
    for k, (_, _, squares, own) in enumerate(open_grid.edge_lines(puzzle), 1):
        if squares:
            (x, y), (u, v) = squares[0], squares[-1]
            out[k] = f"{x},{y} to {u},{v}" if own else f"a row other than {x},{y} to {u},{v}"
    return out


#: Of a page whose pairs of answers make one entry each (open_grid.paired).
PAIRED = ("Two clues stand at one number for {names}, and the two answers make one entry, as the preamble says: the answers end to end, in the "
          "order of their clues, less every one of some letters, the same letters for every pair. Give each clue its full answer, and the first "
          "of the two the word that goes in the grid as well, \"{first}\": {{\"answer\": \"AESOP\", \"entered\": \"SPRY\", \"definition\": ...}}.")
#: Of a page that moves some of its down answers (open_grid.moved_lines).
MOVED = ("{many} of the down answers go down from a square that is not their number's, which is for you to find. Beside the \"answer\" of "
         "each of those {many} alone give \"path\", the column and row of each square, from 0 at the top left, straight down (\"3,0 3,1 3,2\"). "
         "Give every row's letters too.")


def open_way(puzzle):
    """What the page's way asks of a line's answer, with what it says beside (open_grid.OPTIONS) and of the lines it leaves out."""
    said = LABELLED if open_grid.option(puzzle, "labelled") else BOX_ARMS if open_grid.way_of(puzzle) == "arms" and not puzzle.get("board") else OPEN_WAYS[open_grid.way_of(puzzle)]
    if open_grid.way_of(puzzle) == "own" and not any("way" in item for item in puzzle["offGrid"]):
        said = EITHER_WAY
    if open_grid.has_sheets(puzzle):
        said += (" The grid is sheets of a map. A reference is a sheet's letter, a figure for the column and a figure for the row, which rises up "
                 "the page. " + " ".join(f"{letter}{min(at)[0]}{max(n for _, n in at)} is the square {','.join(map(str, min(at.values())))}, the top left "
                                         f"one of its sheet." for letter, at in open_grid.sheets_of(puzzle).items()))
    if open_grid.option(puzzle, "stops"):
        said = said.replace(", on at the opposite edge", ", not past an edge")
    if open_grid.option(puzzle, "inwards"):
        said += (" Each answer begins in an end square of a row or a column and reads away from that edge: rightwards from the left edge, leftwards "
                 "from the right, down from the top, up from the bottom. No two begin at the same end of one line.")
    if open_grid.option(puzzle, "overlaps"):
        said += " Two answers of one list may share squares: a line need not stop where the next one's number stands."
    if open_grid.takes_parts(puzzle):
        said += (" A clue's count is of squares. Some hold several letters, of which each line through one takes some, in a row: HOLY WAR and "
                 "RAWHEAD, both (4), meet at HOLYHEAD.") if open_grid.counts_squares(puzzle) else (
                 " A clue's count is of letters. Each answer to a starred clue, one whose text begins with *, has two or more letters in a row in "
                 "one full square, the same square as another starred answer, and no other answer runs through a full square. The unclued "
                 "entries run straight too, any of the six ways, and have one letter in each full square.") if open_grid.clumps(puzzle) else (
                 " A clue's count is of letters. The squares the preamble speaks of each hold a whole name of one list, every member once, and a "
                 "line through one may take only part of it, in a row: HOLY WAR and RAWHEAD would meet at HOLYHEAD.")
    if isinstance(puzzle["openGrid"], dict) and (below := puzzle["openGrid"].get("drift")):
        said += (f" In the first {below['after']} rows an answer across keeps to one row. Below them it goes one column right at each letter, in "
                 "the same row or the next one up or down, and never back over the line. An answer down keeps to its column, over the line too.")
    if (moved := open_grid.offset_of(puzzle)):
        lower, higher = ("lower", "higher") if moved["right"] > 0 else ("higher", "lower")
        said += (f" A line that goes right over the bar after column {moved['after']} goes on {abs(moved['right'])} row {lower}, and one that goes "
                 f"left over it {abs(moved['right'])} row {higher}.")
    if open_grid.two_fills(puzzle):
        said += (" The grid is filled twice, with one pattern of blacks. Each square that is not black holds two letters, that of the first "
                 "solution and then that of the second, and a clue's answer is its two lights end to end, in that order. The clues follow the "
                 "lights in reading order, all those across and then all those down.")
    if name := open_grid.apart_of(puzzle):
        said += (f" {name} is not printed: the answers under {name} Across and {name} Down build a square grid of their own, with bars and no black, each "
                 "list in the order of its lights. Give those answers with no path.")
    if at := isinstance(puzzle["openGrid"], dict) and puzzle["openGrid"].get("starred"):
        said += f" Each line under {at['heading']} starts at a square that prints {at['mark']}, one line at each."
    if many := isinstance(puzzle["openGrid"], dict) and puzzle["openGrid"].get("ignored"):
        said += f" The answers of {many} of the clues are not in the grid; which, is for you to find. Give those answers too."
    if open_grid.option(puzzle, "wraps") and open_grid.way_of(puzzle) != "edge":
        said += " One that goes over the right or the bottom edge goes on at the start of the same row or column."
    if open_grid.option(puzzle, "built"):
        said += (" The page prints no grid: you build it, as the preamble says. These squares are only a sheet to build it on, sized by the number of "
                 "clues and saying nothing of the grid's own size or shape. Build from the sheet's top left corner, leave every square outside your "
                 "grid empty, and where the preamble has an answer run over the edge, that is your grid's edge.")
    if open_grid.option(puzzle, "barred"):
        said += " The bars are all printed: each run of two squares or more between them is one light"
        said += (", going on over any edge with no bar." if open_grid.option(puzzle, "wraps") else ".")
        if "spareTwos" in puzzle["openGrid"]:
            said += " There are more runs of two squares than clues of two letters: any of them may have no clue."
        if puzzle.get("runningClues"):
            said += (" The clues are in the text, each cited by its light's number and length; \"(=57)\" is the answer of light 57 again. "
                     + ("The numbers are those printed in the diagram; a light that starts where none is printed has no clue in the text." if puzzle.get("marked") else
                        "The numbers go in reading order from a corner that is yours to find: along its row and over the edge, then the row beneath, the top row after the last."))
    if open_grid.way_of(puzzle) == "sum" and puzzle.get("runningClues"):
        names = open_grid.text_cites(puzzle)
        said += (f" The labels stand inside the text, each in place of the one word whose letters add up to its cards. Give each of the {len(names)} "
                 f"words by its label, \"{names[0]}{open_grid.WORD_KEY}\": \"HELD\", with no definition; the text itself has no answer.")
    if open_grid.way_of(puzzle) == label_squares.WAY and len(names := label_squares.word_names(puzzle)) > 1:
        said += (f" The groups of squares in the preamble, a row's letter and then a column's, each spell a word. Give those words in the order printed, \"{names[0]}"
                 f"{open_grid.WORD_KEY}\", \"{names[1]}{open_grid.WORD_KEY}\" and so on, and each word that it says starts at a square by that square, "
                 f"\"{names[-1]}{open_grid.WORD_KEY}\", each in capitals with no definition.")
    if open_grid.option(puzzle, "unprinted"):
        said += f" {UNPRINTED}"
    if apart := open_grid.diagrams(puzzle):
        first, own = 1, puzzle["openGrid"]["pieces"]
        for part in puzzle["openGrid"]["diagrams"]:
            said += f" {part['heading']} is rows {first} to {first + part['rows'] - 1}, and the numbers of its lines are its own."
            first += part["rows"]
        said += (f" The {len(apart)} diagrams are the same pieces put together in other ways. The answers under {own['heading']} read along no strip: "
                 "each is the letters of one piece, jumbled. Give every row's letters.")
    if open_grid.option(puzzle, "morse"):
        said += f" {MORSE_LINES}"
    if pairs := open_grid.paired(puzzle):
        first = next(cid for cid, item in groups.off_grid(puzzle) if item is pairs[0][2][0])
        said += " " + PAIRED.format(names=", ".join(f"{name} {at}" for name, at, _ in pairs), first=first)
    if many := open_grid.said_many(puzzle, "moved", open_grid.MOVED_SAID):
        said += " " + MOVED.format(many=many)
    if loose := open_grid.free_lines(puzzle):
        said += " " + FREE_LINES.format(names=", ".join(item.get("label") or "with no number" for item in loose)) + GIVE_PATH
    return said


def part_lines(puzzle):
    """What a grid of several diagrams (`numberedParts`) says of its lines: which lights each may be for, by its name."""
    may = grid_parts.choices(puzzle, light_cells(grid_of(puzzle)))
    out = [f"  The grid is {len(puzzle['numberedParts'])} diagrams side by side ({', '.join(p['name'] for p in puzzle['numberedParts'])}), "
           + ("each with lists of its own. By their headings:" if (ordered := any("clued" in p for p in puzzle["numberedParts"])) else
              "and lights of one name stand in several of them. By the lines' names:")] if may else []
    if may and ordered:
        out.append("    (Each list is of one diagram, across its rows or down its columns, in the order they stand in, so the lines of a list go to "
                   "lights that follow one another. Which rows and columns have no clue is for you to find: give those the letters they "
                   "take and no \"line\".)")
    out += [f"    line {k}: " + (f"{item['answers']} answers, one for each of " if (item := puzzle["offGrid"][k - 1]).get("answers") else "half its one answer in each of " if item.get("halved") else "its one answer's letters dealt among " if item.get("dealt") else "for one of ")
            + ", ".join(f"{entry_id(e)} [{e['label']}]" for e in lights) for k, lights in may.items()]
    if left := [p["name"] for p in grid_parts.open_parts(puzzle)]:
        out.append(f"  The page leaves the bars of {', '.join(left)} out, for you to find, so its lights below are its whole rows and "
                   "columns. Fill those with every letter and name no \"line\" for them; a clue line that is answered there gives its "
                   "answer as \"<its place in this list>-offgrid\", and it must read along one of those rows or columns.")
    return out


def from_numbers(puzzle):
    """Whether each line of an `openGrid` page starts in the one square that prints its number, but for those `free` of it."""
    loose = open_grid.free_lines(puzzle)
    return open_grid.way_of(puzzle) not in (None, *open_grid.EMPTY) and any(map(any, puzzle["squareLabels"])) and all(
        len(at) == 1 for (_, item), at in zip(groups.off_grid(puzzle), open_grid.begins(puzzle))
        if "starts" not in item and not item.get("noAnswer") and not any(item is one for one in loose))


def among_said(item):
    """How many of the lights it is `among` a clue line's answers go in."""
    answers = item.get("answers", 1)
    if "spare" in item:
        return f"{answers} (an answer in each, the page having no clue for {item['spare']})"
    return "each" if answers == len(item["among"]) > 1 else "one"


def line_lines(puzzle):
    """The clue lines of a `looseClues` puzzle, numbered as a fill names them, and how to name one."""
    if not puzzle.get("looseClues"):
        return []
    lights, traced, way = groups.line_lights(puzzle), "openGrid" in puzzle, open_grid.way_of(puzzle)

    def turned(item, lid):
        return lid + (" read backwards" if lid in (item.get("backwards") or ()) else "")
    where = named_squares(puzzle) if way == "edge" else {}
    out = ["CLUE LINES (the page leaves where each answer runs to the solver, so the lights below are only the rows of the "
           "grid, with no clue). The fill gives each row's letters by its light (\"1-across\") and each line's answer as "
           "\"<its place in this list>-offgrid\", with its definition; no light takes a \"line\"."
           + (f" {TRACED.format(bars=', the bars drawn there' if puzzle.get('bars') else '')}" if from_numbers(puzzle) else "")
           + f" {open_way(puzzle)}"
           + (edge_said(puzzle) if way == "edge" else "")
           + (f" {NAMED_SQUARES}" if any("starts" in item for item in puzzle["offGrid"]) else "")
           + (f" {OCTAGONS.format(first='a small square' if puzzle['board'].get('squareFirst') else 'an octagon')}"
              if (puzzle.get("board") or {}).get("shape") == "octagon" else "")
           + (" It goes only left, right, up or down, and through no bar." if way == "touching" and puzzle.get("bars") else "")
           + (f" {GIVE_SHAPES if way in ('pieces', 'jigsaw') else GIVE_PATH}" if way in open_grid.STATED else "")
           + (f" {EDGE_PATH if way == cuboid.WAY else UNCLUED_PATHS.format(many=many)}" if (many := open_grid.unclued_said(puzzle)) else "")
           + (f" {RUNS_OUT}" if open_grid.runs_out(puzzle) else "")
           + (f" {stowaways.told(puzzle)}" if stowaways.stated(puzzle) else "")
           + (f" {ROWS_FROM_PATHS if way in open_grid.STATED else GIVE_TRACED}" if way in open_grid.TRACED and not (
               way in open_grid.LINED and full_squares.fill_finds(puzzle)) else "")
           + (f" {PROVE_PATHS}" if way in open_grid.CROSSED and way not in ("pieces", "jigsaw", "pentominoes", "spiral", "arms", "masonry") else "")
           + (" A square left empty is nothing between two strokes, a letter a square: \"A/B//C\"."
              + "".join(f" By the page {g['count']} squares hold no letter, or several; the rest hold one." for g in grants if "count" in g)
              if (grants := full_squares.granted(puzzle)) else "")
           + (" A row of one square left empty is given as \"/\"."
              if "openGrid" in puzzle and full_squares.fill_finds(puzzle) and any(e["length"] == 1 for e in puzzle["entries"]) else "")
           + (f" {(KEPT_ON_BOARD if open_grid.way_of(puzzle) == chess_lights.WAY else KEPT_LETTERS).format(kept=''.join(sorted(kept)))}" if (kept := kept_letters.stated(puzzle)) else "")
           + (f" {MARKED_SQUARE.format(number=number)}" if (number := preamble_grants.marked_number(puzzle)) else "")
           + (" A square the solver blacks out is nothing between two strokes, a letter a square (\"A/B//C\"), and no answer runs over it."
              if "blocksToAdd" in puzzle else "")
           + (" After each line, its squares (column,row from 0)." if where else "") + " The lines:"] if traced else [
           "CLUE LINES (each names the lights its answers go in, and the fill gives those lights' answers as any light's):"
           ] if all("lights" in item for item in puzzle["offGrid"]) else [
           "CLUE LINES (the page ties each to no one light: finding its light is part of the solve). A light below with no "
           "clue of its own takes the number of the line it answers in its fill, \"line\": 3 (a list where it answers "
           "several); a line may run over two lights, each naming it, and every line that has an answer is used:"]
    if traced and open_grid.placeable(puzzle):
        out[0] = out[0].replace(" The lines:", " " + PLACE_LINES.format(id=puzzle.get("id", "<id>")) + " The lines:")
    for k, item in enumerate(puzzle["offGrid"], 1):
        if item.get("heading"):
            out.append(f"  {item['heading']}")
        clue = item["clue"]
        name = f"{k}." + (f" [{item['label']}]" if item.get("label") else "")
        out.append(f"  {name} {clue.get('text', '')}" + (f" ({clue['enumeration']})" if clue.get("enumeration") else "")
                   + (" -- its closing number is no length: see the preamble" if letter_uses.said(puzzle) and clue.get("pairedCount") else "")
                   + (f" -- {where[k]}" if k in where else "")
                   + (f" -- goes {item['way']}" if "way" in item else "")
                   + (f" -- starts at {item['starts']['x']},{item['starts']['y']}" if "starts" in item else "")
                   + (f", ends at {item['ends']['x']},{item['ends']['y']}" if "ends" in item else "")
                   + (" -- no answer of its own" if item.get("noAnswer") else "")
                   + (f" -- leads to {1 + len(item['alsoAnswers'])} answers, each by the whole of its words (of a pair of clues, its own clue's) and of that length, "
                      f"each in a light of its own" if item.get("alsoAnswers") else "")
                   + (f' -- answered but not entered: no light names it, so its answer is "{k}-offgrid" in the fill'
                      if item.get("notEntered") else "")
                   + (f" -- goes in {among_said(item)} of {', '.join(item['among'])}" if item.get("among") else "")
                   + (f" -- its {len(item['lights'])} answers go, in this order, at "
                      f"{'; '.join(' then '.join(turned(item, lid) for lid in answer) for answer in item['lights'])} (the page says so: name no \"line\")"
                      if item.get("lights") else f" -- answered at {', '.join(map(entry_id, lights[k]))}" if k in lights else ""))
    if traced:
        return [*out, ""]
    if "numberedParts" in puzzle:
        out[1:1] = part_lines(puzzle)
    if "headLetters" in puzzle:
        out[1:1] = ["  The numbered lights are the first row and the first column, and their letters, all different, head the columns and "
                    "the rows. A line's letter is the one at the head of its row or column, and its answers are all the lights of that, "
                    "in an order the page does not say: each of those lights takes its \"line\". Solve the numbered lights first."]
    bare = [entry_id(e) for e in puzzle["entries"] if e["clue"].get("lines") == []]
    return [*out, f"  Lights with no line named yet: {', '.join(bare) or 'none'}", ""]


def bar_lines(puzzle):
    """The bars an `openGrid` page prints, which no light in its packet shows (Listener 2448's maze)."""
    bars = puzzle.get("bars") if "openGrid" in puzzle else None
    out = [f"PRINTED BARS {side} these squares (column,row from 0): " + " ".join(at) for side, mark in (("RIGHT OF", "r"), ("UNDER", "b"))
           if (at := [f"{x},{y}" for y, row in enumerate(bars or []) for x, ch in enumerate(row) if ch in (mark, "+")])]
    if dashed := puzzle.get("dashedBars"):
        said = [f"{side} " + " ".join(at) for side, mark in (("right of", "r"), ("under", "b"))
                if (at := [f"{x},{y}" for y, row in enumerate(dashed) for x, ch in enumerate(row) if ch in (mark, "+")])]
        out.append(f"DASHED BARS: of its bars the page prints these dashed (column,row from 0): {'; '.join(said)}.")
    if "barsToAdd" in puzzle and open_grid.way_of(puzzle) not in barred_lights.SOLVER_BARS:
        out.append("The page leaves bars out of its grid for the solver to add, as the preamble says. They are no part of a fill.")
    if "blocksToAdd" in puzzle and "openGrid" not in puzzle:
        out.append("The page has the solver black out squares of its grid, as the preamble says. That is no part of a fill.")
    return [*out, ""] if out else []


#: What the rows and columns are on the figures of tools/nets.py.
BOARD_FIGURES = {
    "diamonds": "THE GRID IS SQUARES WITH A DIAMOND IN EACH: three columns by three rows to a square, the diamond at its middle and a triangle in "
                "each corner.",
    "isometric": "THE GRID IS A SOLID seen from above its south-west corner, its three sides one under the other in the rows: the south "
                 "side from the west, the west side from the north, and the plan with north at the top.",
    "shield": "THE GRID IS A SHIELD: under its rows of squares the columns bend and end on the middle line, whose cells are in the middle column.",
    "dome": "THE GRID IS A DOME OVER A BODY OF SQUARES: the first rows are its rings from the outer one in, a column a radius from the left, then "
            "a row of the spaces in its middle, and then the body.",
    "circles": "THE GRID IS CIRCLES JOINED BY LINES: row 0 is the one in the middle, and each row under it a layer about it, clockwise from the top.",
    "globe": "THE GRID IS A GLOBE DRAWN AS TWO ROUND MAPS: the first row is one pole and the last the other, one cell each, and each row between "
             "is a ring that closes on itself, a column going on from one map to the other.",
}


def figure_board_lines(puzzle):
    """What a solver is told of a `tiles` board that is a figure, of lights that close on themselves, and of a page with no clue."""
    out = [BOARD_FIGURES[net]] if (net := (puzzle.get("board") or {}).get("net")) in BOARD_FIGURES else []
    if (puzzle.get("startHidden") or True) is not True and puzzle["startHidden"].get("way") == "path":
        out.append("LIGHTS ALONG A PATH: but for " + ", ".join(puzzle["startHidden"].get("told", ())) + ", which are read plainly, each answer follows the one path "
                   "the page draws, one way only and closing on itself, from a square the page does not tell. A light's squares are listed along that path, from "
                   "the topmost of them, and a crossing's pos counts them so and says nothing of the letter's place. Give the answer as it is read; where each "
                   "starts is worked out from the whole fill.")
    elif (puzzle.get("startHidden") or True) is not True and puzzle["startHidden"].get("squares") == "light":
        rule = puzzle["startHidden"]
        out.append("LIGHTS THAT GO ROUND: where a light's squares close on themselves its answer is read round them, clockwise"
                   + (", but anticlockwise for " + ", ".join(rule["anticlockwise"]) if "anticlockwise" in rule
                      else "" if rule.get("way") == "clockwise" else " or anticlockwise") + ", from a square the page does not tell"
                   + (", but for " + ", ".join(rule["told"]) + ", which start at their first square and whose pos is the letter's place" if "told" in rule else "")
                   + (". " + ", ".join(rule["open"]) + " do not close on themselves: each is read from either end, and its pos counts its squares clockwise from one end to the other" if "open" in rule else "")
                   + (", and one in the middle holds " + ("the letter that labels its clue" if "centreIs" in rule else "a letter of it") if "centre" in rule else "")
                   + ". A crossing's pos counts such a light's squares clockwise from the top left, one in the middle last, and says nothing of the letter's place. "
                     "Give the answer as it is read; where each starts is worked out from the whole fill.")
    if (puzzle.get("startHidden") or True) is not True and "centreIn" in puzzle["startHidden"]:
        rule = puzzle["startHidden"]
        out.append(f"SOME ANSWERS ARE A LETTER LONGER: each light is listed with the squares round its number, but {rule['centreIn']} of the answers, and the "
                   "page does not say which, have one letter more, "
                   + ("the first, " if rule["centre"] == "first" else "")
                   + "which goes in the numbered square itself. Give such an answer whole. An answer runs clockwise or anticlockwise from a square the page "
                     "does not tell, and a crossing's pos says nothing of the letter's place; where each starts is worked out from the whole fill.")
    if (puzzle.get("startHidden") or True) is not True and "equalWays" in puzzle["startHidden"]:
        out.append("HALF EACH WAY: as many answers are read clockwise round their numbers as anticlockwise. Give each as it is read; where each starts, and which "
                   "way it goes, is worked out from the whole fill.")
    if (puzzle.get("startHidden") or True) is not True and "beside" in puzzle["startHidden"]:
        out.append("LETTERS PLACED BY THE ALPHABET: the letters of an answer go into its light's squares in any order, each next in the alphabet (A and Z are next "
                   "to each other) to every letter over a thick line from it. Give the answer as it is read; where each letter goes is worked out from the whole fill.")
    if (puzzle.get("startHidden") or True) is not True and puzzle["startHidden"].get("way") == "any" and "beside" not in puzzle["startHidden"]:
        out.append("LETTERS IN ANY ORDER: the letters of an answer go into its light's squares in any order that agrees with the lights that share them. Give the "
                   "answer as it is read, and each unclued light's letters too: where each letter goes is worked out from the whole fill.")
    if (puzzle.get("startHidden") or True) is not True and "jumbled" in puzzle["startHidden"]:
        out.append("SOME LIGHTS JUMBLED: the letters of " + ", ".join(puzzle["startHidden"]["jumbled"]) + " go into their squares in any order that agrees with the "
                   "lights that share them, and each other light goes round its number, clockwise or anticlockwise, from a square the page does not tell. Give each "
                   "as it is before it is jumbled or turned; where each letter goes is worked out from the whole fill.")
    for e in puzzle.get("entries") or ():
        if two_routes.KEY in e:
            one, two = (" ".join(f"({x},{y})" for x, y in way) for way in two_routes.routes(e))
            out.append(f"ONE OF TWO WAYS: {groups.entry_id(e)} ({e.get('label')}) runs {one} or {two}, each (column,row) from 0: the page does not say which. Give the "
                       "answer as it is read, and each unclued light's letters too: the whole fill settles which way it runs.")
    if any("joinLoses" in e for e in puzzle.get("entries") or ()):
        out.append("TWO ANSWERS RUN TOGETHER: a light's answer is its first clue's answer without two or more of its last letters, and then its second clue's "
                   "without two or more of its first, as the preamble says; the counts printed are of the clues' own answers. Give what is left, in that order.")
    if (puzzle.get("startHidden") or True) is not True and "pair" in puzzle["startHidden"]:
        out.append("TWO ANSWERS A LIGHT: a light of eight holds two answers of four letters, one read clockwise and the other anticlockwise. Give the "
                   "two run together as they are entered, read one way round: TAPE and CORD as TAPEDROC.")
    if "inMorse" in puzzle:
        out.append("ENTERED IN MORSE: a square holds a dot or a dash, letters run together, so a light's length counts signs, not letters. Give the entry in "
                   "signs, \".\" and \"-\", with the word as \"from\": YAWS is \"-.--.-.--...\".")
    if "turnedAlphabet" in puzzle:
        out.append(f"ENTERED UPSIDE-DOWN: the alphabet is {puzzle['turnedAlphabet']['letters']}. A light entered upside-down is read from its other end, and turned over "
                   f"these letters change places: {' '.join(puzzle['turnedAlphabet']['turns'])}; any other stays itself. Letters given for squares are those seen with the page upright. "
                   "Give such a light as its squares read so, with the word as \"from\".")
    if high := source_rows.high_figures(puzzle):
        out.append(f"FIGURES ABOVE NINE: a square holds one of 0-9 or {high}. Give an answer in those figures, as it is entered.")
    if puzzle.get("squaresHold"):
        out.append("EACH SQUARE HOLDS " + ("A PLAYING CARD: give a light's cards in order, rank and then suit, with a stroke between two, \"AS/10H/KC\"."
                                           if puzzle["squaresHold"] == "card" else "ONE TERM OF AN EXPRESSION IN x, WITH ITS SIGN: give a light's terms with a stroke between two, the power after the x, \"8X4/4X3/-2X/13\" for 8x^4 + 4x^3 - 2x + 13."
                                           if puzzle["squaresHold"] == "terms in x" else "A WHOLE NUMBER OR ONE WITH A HALF: give a light's numbers with a stroke between two, \"106½/47/½\"."
                                           if puzzle["squaresHold"] == "halves" else f"A NUMBER FROM {puzzle['squaresHold'].upper()}: give a light's numbers with a stroke between two, \"7/18/2\"."
                                           if puzzle["squaresHold"].startswith(("0 to ", "1 to ")) else "A NUMBER OF TWO DIGITS: give a light's numbers with a stroke between two, \"37/52\"."
                                           + (" One of a single digit has a 0 before it: \"07/52\"." if puzzle["squaresHold"] == "00 to 99" else "")))
    if square_values.ranks_as_letters(puzzle):
        out.append("WORDS FOR THE RANKS: the answer to a clue is a word with a letter for each card of its light, and a letter stands for the same rank throughout. "
                   "Only where the preamble says so do the letters stand in the order of the cards. Work out which letter is which rank, give the cards, and say each light's word.")
    if puzzle.get("noClueList"):
        out.append("THE PAGE PRINTS NO CLUE: the preamble says what every light holds. A light that goes round (\"k-unclued\") is given clockwise "
                   "from its first square, whichever way it reads.")
    return [*out, ""] if out else []


def board_lines(puzzle):
    """How the rows and lights of a `round` board lie on the page, which the lights below do not say, and how a fill gives an
    answer that runs the other way."""
    board = puzzle.get("board") or {}
    if board.get("shape") != "round" or "openGrid" in puzzle:
        return figure_board_lines(puzzle)
    out = ["THE GRID IS ROUND: a row is a ring, row 0 the outer one, and a column a segment, clockwise from the top. Each light below "
           "is given one way whatever its answer does: a down light from the outside in, an across one clockwise. Where the "
           "preamble has an answer entered the other way, give its light the letters as they then stand, and the word clued as "
           '"from": {"answer": "TAC", "from": "CAT", "definition": "Pet"}.']
    if "wraps" in board:
        out.append("Its radii WRAP: one runs on from the innermost ring to the outermost, and back, as its cells say.")
    if "spiral" in board:
        out.append("The rings are one SPIRAL: the last square of each runs on into the first of the ring inside it, and an across light goes on with it.")
    if "numberRing" in board:
        out.append("Outside row 0 the page has one more ring, for the numbers of the clues. It is no part of a fill: each light's "
                   '"line" says which number stands over it.')
    if dots := [f"{x:g},{y:g}" for line in puzzle.get("drawn") or [] if len(line.get("points") or ()) == 1 for x, y in line["points"]]:
        out.append("DOTS the page prints (segments clockwise from the top, rings in from the outer edge of row 0): " + " ".join(dots))
    return [*out, "", *figure_board_lines(puzzle)]


def solid_lines(puzzle):
    """How the diagrams of a cube lie together (`solid`): its layers and the lights through them, or the squares of a net that meet."""
    names = ", ".join(p["name"] for p in puzzle.get("numberedParts") or ())
    if name := third_way.called(puzzle):
        first = next(e for e in puzzle["entries"] if third_way.printed_number(puzzle, e))
        return [f"THE LIGHTS RUN THREE WAYS over a board of hexagons: across, down, and {name}, from a square to the one right of it in the "
                f"row above (column+1, row-1). {name} lights are listed below as down lights under numbers of ours, with their printed names: "
                f"{entry_id(first)} is {first['label']}. In a clue \"9 {name.lower()}\" is the light printed 9 {name}, and \"down\" is never one of those.", ""]
    if cube.layered(puzzle) and puzzle.get("lightPaths") == "listed":
        return [f"THE GRID IS A CUBE, its layers laid out in order ({names}): a square of one lies against the same square of the next. Each "
                "light is the squares its clue lists, all in the layer its clue is headed with, and the same names stand in every layer.", ""]
    if cube.layered(puzzle):
        first = next((e for e in puzzle["entries"] if cube.way_of(puzzle, e) == "through"), None)
        shut = " ".join(f"{x},{y}" for y, x in sorted(cube.shut_squares(puzzle)))
        return [f"THE GRID IS A CUBE, its layers side by side in order ({names}): a square of one is in front of the same square of the "
                "next. A Through light goes from its square to the same square of each next layer"
                + (f", but not past these squares, which have a bar behind them (column,row from 0): {shut}" if shut else "") + "."
                + (f" It is listed below as a down light under a number of ours, with its printed name: {entry_id(first)} is {first['label']}. "
                   "\"Down\" in a clue is never one of those." if first else ""), ""]
    if isinstance(puzzle.get("edgesMatch"), list):
        said = "THE BOARD GOES ON OVER ITS EDGES, and each two cells either side of a thick line" if "seam" in puzzle["board"] else (
            "THE DIAGRAM FOLDS TO A SOLID: each two cells that meet over an edge of it")
        return [said + " hold the same letter, as the preamble says, and the check refuses "
                "a fill where they do not. They are (column,row from 0): " + "; ".join(f"{x},{y} = {u},{v}" for (x, y), (u, v) in puzzle["edgesMatch"]), ""]
    if puzzle.get("solid") != "net":
        return []
    out = [f"THE DIAGRAMS ARE THE FACES OF A CUBE, laid out flat ({names}): it folds along each side where one lies next to another. "
           "Each light below is given from left to right or downwards, whatever its answer does. Where the page has an answer run up or to the "
           'left, give its light the letters as they then stand, and the word clued as "from": {"answer": "TAC", "from": "CAT", "definition": "Pet"}.']
    if pairs := cube.alike(puzzle):
        out.append("Each two squares that meet over an edge of the folded cube" + (", or stand either side of a bar in a face," if puzzle["edgesMatch"] == "bars" else "") + " hold the same, as the preamble says, and the check refuses a fill where "
                   "they do not. They are (column,row from 0): " + "; ".join(
                       " = ".join(f"{x},{y}" for y, x in sorted({at, *same})) for at, same in sorted(pairs.items()) if at < min(same)))
    return [*out, ""]


def marked_lines(puzzle):
    """The squares the page marks (`marked`), and of those it prints split in halves how an answer goes in them."""
    said, split = [], []
    for m in puzzle.get("marked") or ():
        at = f"{m['x']},{m['y']}"
        if m.get("split"):
            split.append(f"{at} ({m['stroke']})")
        what = ([repr(m["text"])] if "text" in m else []) + [k for k in ("black", "shaded", "circle") if m.get(k) is True] \
            + (["shaded? (our copy is too poor to be sure)"] if m.get("shaded") == "unsure" else []) \
            + ([f"stroke {m['stroke']}"] if "stroke" in m and "split" not in m else []) \
            + [f"a dot in the {'top right' if way == 'across' else 'bottom left'} corner" for way in m.get("dots") or ()]
        if what or "split" not in m:
            said.append(f"{at} {' '.join(what) or 'outlined'}")
    if split and full_squares.USED_TWICE.search(preamble_grants.stated(puzzle)):
        halves = ("One split (-) takes one letter of its across answer and two of its down answer, and one split (|) two of the across answer and one of the "
                  'down. The one is always of the two. Give each answer cut at its squares, "DO/U/B/LE"')
    else:
        halves = ("Each half takes a letter: there the across answer and the down answer may differ, and nowhere else. Give each light its own "
                  "answer whole")
    return ([f"MARKED SQUARES the page prints (column,row from 0): {'; '.join(said)}", ""] if said else []) + (
        [f"SPLIT SQUARES (column,row from 0), each parted by a printed line, from corner to corner or (| and -) through its middle: {' '.join(split)}. "
         f"{halves}.", ""]
        if split else [])


def walled_plan(puzzle):
    """The grid of an `openGrid` page that prints bars, drawn with them: a list of the squares beside a bar does not show a
    solver where a line of a maze can go."""
    names, bars, held = puzzle["squareLabels"], puzzle["bars"], {sq for e in puzzle["entries"] for sq in groups.cells(e)}
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    wide = max(len(str(cols - 1)), *(len(name or "") for row in names for name in row)) + 2
    out = ["THE GRID AS PRINTED, with its bars: each square by its column (along the top) and row, both from 0, and what is printed in "
           "it (a dot: nothing; #: in no light). | and --- are the bars and the edge; there is none where a side is left open:",
           " " * 6 + " ".join(str(x).center(wide) for x in range(cols)).rstrip(), " " * 5 + ("+" + "-" * wide) * cols + "+"]
    for y in range(rows):
        out.append(f"{y:>4} |" + "".join((names[y][x] or ("." if (x, y) in held else "#")).center(wide)
                                        + ("|" if x == cols - 1 or bars[y][x] in "r+" else " ") for x in range(cols)))
        out.append(" " * 5 + "".join("+" + ("-" if y == rows - 1 or bars[y][x] in "b+" else " ") * wide for x in range(cols)) + "+")
    return [*out, ""]


def number_lines(puzzle):
    """The numbers the page prints in its squares, as a plan of the grid (none where `squareLabels` holds none). Where a line
    starts is nowhere else in the packet of an `openGrid`; elsewhere a number may stand off its light's first square."""
    names = puzzle.get("squareLabels") or []
    if "openGrid" in puzzle and names and puzzle.get("bars") and "board" not in puzzle and not open_grid.option(puzzle, "wraps"):
        return walled_plan(puzzle)
    if not any(map(any, names)):
        return []
    held = {sq for e in puzzle["entries"] for sq in groups.cells(e)}
    rows = [[name or ("." if (x, y) in held else "#") for x, name in enumerate(row)] for y, row in enumerate(names)]
    width = max(len(name) for row in [*rows, [str(len(names[0]) - 1)]] for name in row) + 1
    unlit = any("#" in row for row in rows)
    return ["PRINTED IN THE SQUARES: what the page prints in each square, by its column (along the top) and row, both from 0; "
            "a dot is a square with nothing printed" + (", # one in no light" if unlit else "") + ":",
            " " * 5 + "".join(str(x).rjust(width) for x in range(len(names[0]))),
            *(f"{y:>4}:" + "".join(name.rjust(width) for name in row) for y, row in enumerate(rows)), "",
            *(["LIGHTS NAMED BY LETTERS: a letter printed in a square names the light that starts there"
               + (", a capital the across light and a small letter the down one" if lettered.cased(names) else
                  ", always a down one, and a number the across one" if lettered.numbered(names) else "")
               + ". Clues use those names (\"[printed a]\" below); the numbers below are ours, for the fill alone. In a hint call a light by its "
               "letter, never by our number.", ""] if lettered.by_letter(names) and not {"lightPaths", "numberedParts"} & puzzle.keys() else []),
            *(["NUMBERS WITH A HALF: the page numbers these lights so, and its clues name them so (\"See "
               + next(filter(None, map(lettered.half, puzzle["entries"]))) + "\"). The fill calls them by a number of ours: "
               + ", ".join(f"{entry_id(e)} is {lettered.half(e)} {e['direction']}" for e in puzzle["entries"] if lettered.half(e))
               + ". In a hint call a light by its printed number, never by ours.", ""] if any(map(lettered.half, puzzle["entries"])) else [])]


def group_lines(puzzle):
    """The page's groups of clues (`clueGroups`) where it prints a line under one (`foot`), with that line, or sets some apart
    by a space alone (`gap`), which the order of the clues does not show."""
    listed = puzzle.get("clueGroups") or []
    if not any("foot" in g or "gap" in g for g in listed):
        return []
    return ["THE PAGE'S GROUPS OF CLUES" + (", and the line it prints under each:" if any("foot" in g for g in listed) else ":")] + [
        f"  {g.get('heading') or ('(set apart by a space)' if 'gap' in g else '(no heading)')}: {', '.join(g.get('lights') or ())}" + (f" -- under them: {g['foot']}" if "foot" in g else "")
        for g in listed] + [""]


def unclued_lines(puzzle):
    """The unclued lights, with the name a fill answers each by."""
    lights, cross_of = groups.unclued(puzzle), {}
    if not lights:
        return []
    beside = [(a["name"], annex.lights(puzzle, a)) for a in annex.each(puzzle)]
    given = {(p["x"], p["y"]): p["letter"] for p in puzzle.get("printed") or ()}
    letters = {name: [f"{uid} pos{i} is {given[at]}" for uid, light in own for i, at in enumerate(groups.cells(light), 1) if at in given]
               for name, own in beside}
    for e in puzzle["entries"]:
        for i, cell in enumerate(groups.cells(e)):
            cross_of.setdefault(cell, []).append((entry_id(e), i))
    out = [f"A SECOND GRID, {name!r}: the page prints it beside the numbered one, {'with ' + ', '.join(letters[name]) + ' and every other square empty' if letters[name] else 'empty'}, {len(own)} rows with no number and "
           f"no clue. Its words are part of the solve: work them out from the preamble and the solved clues, and give each as an answer, "
           f"{own[0][0]} for the first row to {own[-1][0]} for the last. A row crosses nothing, and its columns need make no words." for name, own in beside]
    out += [] if sum(len(own) for _, own in beside) == len(lights) else ["UNCLUED LIGHTS (no clue; the preamble says what they are). Give the letters of one you have worked out as an "
            "answer in the fill (\"1-unclued\": {\"answer\": ...}); they are held to the crossings below:"]
    for uid, light in lights:
        at = [f"pos{i}={eid} pos{k + 1}" for i, sq in enumerate(groups.cells(light), 1) for eid, k in cross_of.get(sq, [])[:1]]
        out.append(f"  {uid} ({len(light['cells'])}) {light.get('note', '')}".rstrip()
                   + (f"\n    solved: {light['solution']}" if light.get("solution") else "")
                   + (f"\n    crossings: {'; '.join(at)}" if at and "startHidden" not in puzzle else ""))
    return [*out, ""]


def looked_line(puzzle, entry, was):
    """The line for a light the blind second look flagged (tools/second_look.py,
    solutions.looked), or None. It is not the no-parse line: that one says no
    parse was found, which is false here (the light was parsed, or is a
    definition with no letters to derive, and about 199 in 200 such answers are
    right), and it pushes the solver off right answers. The second solver's
    answer is never shown, only that it was unsure or differed."""
    looked = ((puzzle.get("solutions") or {}).get("looked") or {}).get(entry_id(entry))
    if not (looked or {}).get("flag"):
        return None
    return (f"an earlier solve's {was} was checked by a second solver, who was unsure or "
            f"differed. Decide afresh from the clue and its crossings; keeping {was} is fine")


def damaged(puzzle):
    """{entry id: why} of the clues whose held text may not be what was printed, where the page that would show it
    cannot be opened (a cloud run: annotate_check.scan_at_home). A run that can open the page looks at it."""
    import annotate_check
    import clue_cutoff
    from puzzle_io import WITHHELD
    if not annotate_check.scan_at_home(puzzle):
        return {}
    held = {entry_id(e): e[WITHHELD] for e in puzzle["entries"] if clue_cutoff.asks_for_page(e)}
    return {**{eid: str(note.get("why") if isinstance(note, dict) else note) for eid, note in held.items()},
            **clue_cutoff.suspects(puzzle)}


def shared_link(puzzle, entry):
    """What the packet adds at a linked clue one of whose lights ends another linked answer too (Listener 2852), or None: each
    clue's "See 3 and 12" pointer stands at that light alone, and neither leader says it is shared."""
    group = entry.get("group") or []
    if back := entry.get("backwards"):
        return (f"    its answer runs through {' + '.join(group)}, and reads {' and '.join(back)} backwards: give the light as its "
                "squares are listed, from its number on" if not any("cells" in e for e in puzzle["entries"] if entry_id(e) in back)
                else f"    its answer runs through {' + '.join(group)}, and reads {' and '.join(back)} from the far end")
    others = {g: entry_id(e) for e in puzzle["entries"] if e is not entry for g in (e.get("group") or [])[1:] if g in group[1:]}
    if not others:
        return None
    return (f"    its answer runs through {' + '.join(group)}; "
            + "; ".join(f"{light} also ends the answer clued at {head}" for light, head in others.items()))


def packet(puzzle):
    lines = [
        f"{puzzle['name']} — setter {puzzle.get('setter') or 'unknown'}",
        f"grid {puzzle['dimensions']['cols']}x{puzzle['dimensions']['rows']}, "
        f"{len(puzzle['entries'])} entries",
        "",
    ]
    lines += preamble_lines(puzzle) + board_lines(puzzle) + solid_lines(puzzle) + number_lines(puzzle) + marked_lines(puzzle) + bar_lines(puzzle) + group_lines(puzzle) + line_lines(puzzle) + \
        unclued_lines(puzzle)
    cross = crossing_map(puzzle["entries"])
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    # The answers the paper printed, where it printed some (a scan that kept
    # part of its answer grid): the fill must agree with them. A previous model
    # fill is shown only where an annotation explains it: those clues are done,
    # and a solve sent back for the reopened lights works out only those.
    printed = printed_answers(puzzle)
    reopened = (puzzle.get("solutions") or {}).get("reopened") or {}
    explained = {entry_id(e): e["solution"] for e in puzzle["entries"]
                 if e.get("solution") and e.get("annotation") and entry_id(e) not in printed}
    if explained:
        lines += [f"{len(explained)} answers below are solved and explained already: copy each "
                  f"into your fill as given and work out only the rest. Change one only if no "
                  f"answer to an open light fits its crossings, since a changed answer loses "
                  f"its explanation.", ""]
    open_lights = partial_lights(puzzle)
    filed = {entry_id(e): e["solution"] for e in puzzle["entries"] if e.get("solution")} \
        if model_partial(puzzle) else {}
    if filed:
        lines += [f"{len(filed)} answers below were filed by an earlier solve, which left "
                  f"{len(open_lights)} light(s) blank ({', '.join(open_lights)}). Copy each given "
                  f"answer into your fill unchanged (a changed one is refused) and work out only the "
                  f"blank lights, whose answer and definition the usual check applies to: a definition "
                  f"sits at one end of its clue, so reparse until the blank light's does.", ""]
    elif open_lights:
        lines += [f"{len(printed)} answers below come from a blog's write-up, which left "
                  f"{len(open_lights)} light(s) out on purpose ({', '.join(open_lights)}). Every "
                  f"given answer is right: copy each into your fill as given and work out only "
                  f"the open lights, which must agree with every crossing.", ""]
    suspect = damaged(puzzle)
    if suspect:
        lines += [f"The text of {len(suspect)} clue(s) below may be misprinted or cut short ({', '.join(suspect)}), and the "
                  f"printed page cannot be opened here. Solve the rest first, then answer each of these from its crossings "
                  f"and what its text does say. Annotate it if the text proves sound; else withhold that clue, saying what "
                  f"its text lacks, and it is read again off the page. It is no reason to withdraw the puzzle.", ""]
    notes = nation_key.notes_for(puzzle)
    for e in sorted(puzzle["entries"],
                    key=lambda e: (e["direction"], lettered.place(e))):
        named = e["clue"].get("lines")
        words = e["clue"].get("text", "") if named is None else \
            f"[clue line {', '.join(map(str, named))}]" if named else "[its clue is one of the lines above]" if not puzzle.get("noClueList") else "[no clue: see the preamble]"
        if e.get("unnumbered") and e["clue"].get("missing"):
            words = "[no clue, and neither a number nor a letter in its squares: see the preamble]"
        if "openGrid" in puzzle and named == []:
            x, y, n = e["position"]["x"], e["position"]["y"], e["length"]
            words = f"[squares {x},{y} to {x + n - 1},{y}: a row of the grid, no light of its own]" if "cells" not in e else "[a row of the grid, no light of its own]"
        printed_name = f" [printed {e['label']}]" if e.get("label") not in (None, label(e), str(e["number"])) else ""
        lines.append(f"{entry_id(e)}  {label(e)}{printed_name} ({e['length']}) {words}")
        if said := shared_link(puzzle, e):
            lines.append(said)
        if coded := e["clue"].get("coded"):
            lines.append(f"    printed before it: {'. ' * len(coded)}= {coded} (the letters in code, blanks for the plain ones)")
        if e.get("route"):
            lines.append(f"    goes in these squares, in order, as printed: {e['route']}")
        if e["clue"].get("bold"):
            lines.append("    printed in bold type")
        if e["clue"].get("countNote"):
            lines.append(f"    printed after its count, a note of the editor's on the answer: {e['clue']['countNote']}")
        if "block" in e:
            lines.append(f"    printed in one block with {', '.join(e['block'][1:])}, a line for each light")
        if "printedNumber" in e:
            lines.append(f"    the page misprints its number as {e['printedNumber']}")
        for clue in e.get("alsoClued") or []:
            count = f" ({clue['enumeration']})" if clue.get("enumeration") else ""
            lines.append(f"    a further clue to this same light, whose answer goes in with the first's as the preamble says: "
                         f"{clue['text']}{count}")
        for item in e.get("alsoLeads") or []:
            cells = sum(by_id[g]["length"] for g in item["group"])
            count = f" ({item['clue']['enumeration']})" if item["clue"].get("enumeration") else ""
            named = f"printed \"{item['label']}\", " if item.get("label") else ""
            lines.append(f"    a second clue starts here, {named}for the answer that runs through {' + '.join(item['group'])} "
                         f"({cells}){', reading ' + ' and '.join(item['backwards']) + ' backwards' if item.get('backwards') else ''}: "
                         f"{item['clue'].get('text', '')}{count}")
        if said := damaged_print.told(e["clue"]):
            lines.append(f"    {said}")
        if entry_id(e) in suspect:
            lines.append(f"    may be misprinted: {suspect[entry_id(e)]}")
        if entry_id(e) in printed:
            lines.append(f"    printed answer: {printed[entry_id(e)]} (the paper's own: your fill must agree)")
        elif entry_id(e) in filed:
            lines.append(f"    filed by an earlier solve: {filed[entry_id(e)]} (a crossing pattern: your fill must agree)")
        elif entry_id(e) in explained:
            lines.append(f"    solved and explained: {explained[entry_id(e)]}")
        elif reopened.get(entry_id(e)):
            lines.append("    " + sent_back_line(puzzle, e, reopened[entry_id(e)]))
        if notes.get(entry_id(e)):
            lines.append(f"    the setters' own note on it: {notes[entry_id(e)]}")
        pairs = sorted(cross.get(entry_id(e), []))
        if pairs:
            lines.append("    crossings: " + "; ".join(
                f"pos{i}={label(by_id[other])}pos{j}" for i, other, j in pairs))
    return "\n".join(lines)


def sent_back_line(puzzle, entry, was):
    """What a run that works out a light again is told of the answer `was` that was sent back."""
    return (looked_line(puzzle, entry, was)
            or f"an earlier solve's {was} was sent back: no parse "
               f"of this clue was found for it. Keep it only if you can derive it")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("number", help="puzzle id or bare number")
    args = ap.parse_args()
    # A filed puzzle wins over a clues-only copy of the same id (a stale reading).
    waiting = (clues_only.read(args.number)
               if "-" in args.number and not puzzle_paths.find(args.number) else None)
    if waiting is not None:
        print(clues_only_packet(waiting))
        return
    path = resolve_puzzle(args.number)
    print(packet(read_puzzle_view(path)))


def clues_only_packet(record):
    """The packet for a puzzle held as its clues alone (tools/clues_only.py):
    the clues in order and the fill shape, since there is no grid to cross."""
    if record.get("cluesUnplaced"):
        return jigsaw_packet(record)
    lines = [(f"{record['id']} is held as its clues alone: no grid yet, so no "
              f"numbers and no crossing map. Fill shape, one answer per clue in "
              f"the order below:"),
             '    {"across": [{"answer": ..., "definition": ...}, ...], "down": [...]}',
             ("The check derives the grid your answers cross in; it passes only "
              "when exactly one grid holds them all, so a wrong answer shows as no "
              "grid. A light's length is its own cells: a linked clue's answer is "
              "split across its lights.")]
    lines += [""] + preamble_lines(record)
    grid = known_grids.for_record(record)
    cross = {}
    if grid is not None:
        lines += ["", ("These lengths are those of one grid already on file, so this is very likely the grid. The "
                       "crossings below are read off it, by each clue's place in its list: \"2=D5.1\" is this answer's "
                       "letter 2, the same square as letter 1 of down clue 5."), *("  " + row for row in grid)]
        for a, k, d, n in known_grids.crossings(grid):
            cross.setdefault(("across", a), []).append((k, f"{k + 1}=D{d + 1}.{n + 1}"))
            cross.setdefault(("down", d), []).append((n, f"{n + 1}=A{a + 1}.{k + 1}"))
    for direction in clues_only.DIRECTIONS:
        lines.append(f"\n{direction.upper()}")
        for i, light in enumerate(record["clues"][direction], 1):
            clue = light["clue"]
            count = f" ({clue['enumeration']})" if clue.get("enumeration") else ""
            length = f" [{light['length']} cells]" if light.get("length") else ""
            lines.append(f"  {i}. {clue.get('text', '')}{count}{length}")
            if met := cross.get((direction, i - 1)):
                lines.append("     crosses " + " ".join(text for _, text in sorted(met)))
    return "\n".join(lines)


def jigsaw_packet(record):
    """The packet for a jigsaw held clues-only: its preamble, its one flat
    list of clues, and the fill shape. Placing the answers is not the solve's
    job: tools/apply_solution.py fits them into the grid."""
    lines = [(f"{record['id']} is a JIGSAW: the paper printed its clues as one list, "
              f"with no numbers and no across or down, under this instruction:"),
             f"    {record.get('preamble') or '(no instruction printed)'}",
             ("Answer each clue; do not place them. Fill shape, one answer per clue "
              "in the order below:"),
             '    {"unplaced": [{"answer": ..., "definition": ...}, ...]}',
             ("The check fits your answers into the grid (tools/jigsaw_fit.py): the "
              "one the paper printed, or with none printed the one grid they interlock "
              "in. It passes only when they fill it exactly one way, so a wrong answer "
              "shows as no fit. An answer longer than the grid is linked across two "
              "lights: give it whole. An answer the instruction enters off the grid "
              "takes no light: give it too, exactly its count long."),
             "\nCLUES"]
    if wrong := clues_only.misprinted_counts(record):
        lines.insert(-1, (f"{wrong} of the printed counts is misprinted: the grid's lights do not match them. "
                          "Answer what each clue gives, whatever its count says."))
    if any(clue_text.LETTER_LABEL.match(c["clue"].get("text") or "") for c in record["clues"]["unplaced"]):
        lines.insert(-1, ("A bracketed letter opening a clue, \"(A) \", is the paper's label for it (the preamble says "
                          "what it stands for), no part of its definition or wordplay."))
    for i, light in enumerate(record["clues"]["unplaced"], 1):
        clue = light["clue"]
        count = f" ({clue['enumeration']})" if clue.get("enumeration") else ""
        length = f" [{light['length']} letters]" if light.get("length") else ""
        lines.append(f"  {i}. {clue.get('text', '')}{count}{length}")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
