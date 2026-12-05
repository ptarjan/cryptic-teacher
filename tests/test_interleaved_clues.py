"""INTERLEAVED_CLUES: fa.interleaved_clues flags two columns' lines laid as one clue (plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


glued = {
    "9a": "Rebellion: it would 23A boat, scene of final impossible to settlement described, it except as 24To have done this with the enemy",
    "23a": "A boat, scene of final impossible to settlement described, it except as",
    "1d": "Downy. 6'Match without",
    "2d": "They would only in Yorkshire (two notice a food short words). age at the end",
    "3d": "It was certainly a across the columns very dark horse",
    "4d": "Petty perhaps, but 8He shows con-still serious",
}
check("glued clues flagged", {"9a", "23a", "1d", "2d", "3d", "4d"}, set(fa.interleaved_clues(glued)))
clean = {
    "1a": "Famous female linguist.",
    "5a": "10 across suggests one too many perhaps.",
    "6d": "Match without a foul? (two words).",
    "7d": "Fish, see 23A for the other, and 9D too (5)",
    "8d": "Double (take two words)",
    "9d": "Famous female linguist.",
}
short = {
    "2d": "Minute precipitate",
    "3d": "Minute precipitate Ring in Ben shows the time",
    "5d": "Philosopher retraces Argosy path",
    "4d": "Puts a question to initiate all scientific knowledge somehow Philosopher retraces Argosy path",
}
check("whole neighbour clue at an edge flagged", {"3d", "4d"}, set(fa.interleaved_clues(short)))
check("short or equal neighbours not flagged", {}, fa.interleaved_clues({
    "1a": "Square", "2a": "Square peg in a round hole", "3a": "Fine hat today", "4a": "Fine hat today"}))
check("clean clues not flagged", {}, fa.interleaved_clues(clean))
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
