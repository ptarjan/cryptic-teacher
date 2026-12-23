"""The relay's ligature repair (LIGATURE_READ) puts back a "fi"/"ffi" both readers took for one letter, and nothing else."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

assert fa._ligatured_line("Rent that has nnally a Arm holder") == "Rent that has finally a firm holder"
assert fa._ligatured_line("A dimcult place for an omcer") == "A difficult place for an officer"
assert fa._ligatured_line("A smoke nlter") == "A smoke filter"
# a sentence's own "A" word, a name, a broken word's front and a known word stay
for kept in ("Arm in arm", "Home? Arm yourself", "Ask for Nico", "The fre- quent caller", "A man and a name"):
    assert fa._ligatured_line(kept) == kept, (kept, fa._ligatured_line(kept))
assert fa._COUNT_BRACE.search("very doubtful {8}") and fa._COUNT_BRACE.search("a fire (3}") and not fa._COUNT_BRACE.search("in 1812")
print("ok")
