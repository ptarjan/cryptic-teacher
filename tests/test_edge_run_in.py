"""clue_repair.edge_run_in: a whole other clue at a clue's start or end (plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import clue_repair

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


w = lambda t: t.lower().split()
check("prefix", "start", clue_repair.edge_run_in(w("Minute precipitate Ring in Ben shows the time"), w("Minute precipitate")))
check("suffix", "end", clue_repair.edge_run_in(w("Puts a question somehow Philosopher retraces Argosy path"), w("Philosopher retraces Argosy path")))
check("one word", None, clue_repair.edge_run_in(w("Square peg in a round hole"), w("Square")))
check("short", None, clue_repair.edge_run_in(w("Fine hat today friend"), w("Fine hat")))
check("equal", None, clue_repair.edge_run_in(w("Fine hat today friend"), w("Fine hat today friend")))
check("nothing left", None, clue_repair.edge_run_in(w("Minute precipitate now"), w("Minute precipitate")))
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
