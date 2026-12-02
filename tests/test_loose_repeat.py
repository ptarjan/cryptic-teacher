"""LOOSE_REPEAT: a clue a later reading lays by count on a free light is not laid when the merge holds it on another light."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa

text = "Fellow who plays a part in the first act (6)"
loose = {"4-down": (text, "6", None), "7-across": ("Something else entirely in this list (5)", "5", None)}
assert fa.loose_repeat("11-down", (text, "6", None), loose)
assert not fa.loose_repeat("11-across", (text, "6", None), loose)
assert not fa.loose_repeat("11-down", ("Another quite different clue here (6)", "6", None), loose)
assert not fa.loose_repeat("4-down", (text, "6", None), loose)
print("ok")
