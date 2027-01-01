"""The numbers The Listener gave to something other than a crossword."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import coverage

# "Competition No. 398" to "No. 433" are writing competitions, and 306 is two sentences in cipher.
assert {306, 398, 402, 406, 411, 415, 420, 424, 428, 433} <= coverage.SKIPPED_NUMBERS["listener"]
