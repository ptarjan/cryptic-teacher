"""A preamble that says clues are starred needs a starred clue at filing
(puzzle_integrity.check_new_stars). Plain script; CI runs it."""
import sys

sys.path.insert(0, "tools")
import puzzle_integrity as pi

CLAIMS = [
    "Asterisked clues lack a definition; their solutions share a destination.",
    "Solutions to the asterisked clues are all characters.",
    "The ten starred clues have no definitions.",
    "Solutions to the clues marked * are synonymous.",
    "The answers to clues marked with an asterisk are entered in code.",
    "Competitors should submit a clue to replace the asterisked definition at 6.",
    "Submit a clue following these rules to replace the definition asterisked.",
    "Replace the group containing the asterisked one-word definition.",
    "Each of the clues marked* contains a word which defines the light.",
    "Solutions to the clues with asterisks are the last to take risks.",
    "* These clues are all 5 down.",
    "Asterisked solutions are of a kind and their clues may be partial.",
]
OTHER = [
    "All lights are in Chambers*. * except one proper noun",
    "* there is an error in the clue and solution for 12 down",
    "Each solution is the name of a film star.",
    "Word lengths for multi-word and hyphenated solutions are asterisked.",
    "The symbol * represents politically correct initials.",
    "",
]
assert all(pi.STARRED_CLAIM.search(t) for t in CLAIMS), [t for t in CLAIMS if not pi.STARRED_CLAIM.search(t)]
assert not any(pi.STARRED_CLAIM.search(t) for t in OTHER), [t for t in OTHER if pi.STARRED_CLAIM.search(t)]


def puzzle(text, preamble=CLAIMS[0]):
    return {"id": "cryptic-1", "preamble": preamble, "entries": [{"clue": {"text": text}}]}


def found(old, new):
    flags = []
    pi.check_new_stars(old, new, flags)
    return [f[0] for f in flags]


bare, starred = puzzle("Bird"), puzzle("* Bird")
assert found(None, bare) == ["SHAPE"]
assert found(None, starred) == []
assert found(None, {**bare, "entries": [{**bare["entries"][0], "label": "*30"}]}) == []  # the star its number has
assert found(starred, bare) == ["SHAPE"]
assert found(puzzle("Bird", ""), bare) == ["SHAPE"]
assert found(bare, bare) == []
assert found(None, puzzle("Bird", OTHER[0])) == []
print("ok")
