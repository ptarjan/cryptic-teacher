"""Numbers the daily Independent's pages step over between consecutive issues."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import coverage  # noqa: E402

assert {2522, 3182, 3574, 6391} <= coverage.SKIPPED_NUMBERS["independent"]
