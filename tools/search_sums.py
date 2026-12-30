#!/usr/bin/env python3
"""Search the sums of a puzzle whose clues are sums on words (`sums` in "letters": tools/letter_sums.py says what an equation holds).

    python3 tools/search_sums.py listener-240 8-down "? = 2 * @"                 # @: any word of the lexicon
    python3 tools/search_sums.py listener-240 11-across "5 * (? + 14) = AQDSP"
    python3 tools/search_sums.py listener-240 15-across "@ = ? - 521 * n^4" --pattern "..R.."   # n: a whole number
    python3 tools/search_sums.py listener-240 1-across "? * 5D = @" --with 5D=SOMEWORD
    python3 tools/search_sums.py listener-240 "LANCE * 2"                        # no light: just the sum

It prints the answers that make the equation true, as long as the light, that fit the pattern, words first. It guesses nothing:
which sum a clue means is for its reader."""
import argparse

import az_letters
import groups
import letter_sums
from fetch_puzzle import resolve_puzzle
from puzzle_io import read_puzzle_view


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("puzzle")
    ap.add_argument("light", nargs="?", help="8-down; left out for a plain sum")
    ap.add_argument("equation")
    ap.add_argument("--pattern", help='the letters known, "..R.."')
    ap.add_argument("--with", dest="known", nargs="+", default=[], metavar="5D=WORD", help="answers to other lights, not filed yet")
    ap.add_argument("--words", action="store_true", help="only letter_sums.answers that are words of the lexicon")
    ap.add_argument("--most", type=int, default=60)
    args = ap.parse_args()
    puzzle = read_puzzle_view(resolve_puzzle(args.puzzle))
    words = letter_sums.answers(puzzle)
    for said in args.known:
        name, _, word = said.partition("=")
        words[letter_sums.parse(name.upper())[1]] = az_letters.letters(word)
    try:
        if not args.light:
            got = letter_sums.work(letter_sums.parse(args.equation), words)
            print(got, next((w for k in range(1, 40) if got == int(got) and got >= 0 and (w := letter_sums.spelt(got, k))), ""))
            return
        entry = next((e for e in puzzle["entries"] if groups.entry_id(e) == args.light), None)
        if entry is None:
            raise SystemExit(f"{args.puzzle} has no {args.light}")
        lexicon = letter_sums.lexicon_words()
        got = [row for row in letter_sums.solve(args.equation, entry["length"], words, args.pattern) if not args.words or row[0] in lexicon]
    except letter_sums.SumError as err:
        raise SystemExit(f"letter_sums: {err}") from None
    got.sort(key=lambda row: (row[0] not in lexicon, row[0]))
    for answer, word, n in got[:args.most]:
        print(answer + (" (a word)" if answer in lexicon else "") + (f"  @ = {word}" if word else "") + (f"  n = {n}" if n is not None else ""))
    print(f"{len(got)} answers" + (f", the first {args.most} shown: give a --pattern or --words" if len(got) > args.most else ""))


if __name__ == "__main__":
    main()
