"""tools/build_clue_joints.link_words: a word is a link word by the SHARE of the clues printing it that
declare it, so the same habits in a corpus twice (or ten times) as big give the same words. The old rule
(10 uses by 5 setters) let `translation` and `hides` in once the corpus grew."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import build_clue_joints as B

CORE = {"is"}


def corpus(copies=1):
    """Rows as joint_row makes them: (setter, {word: clues declaring it}, {word: clues printing it}, revs)."""
    rows = []
    for i in range(8):
        setter = f"s{i}"
        for _ in range(copies):
            rows.append((setter,
                         {"then": 3, "hides": 1, "is": 3},          # joinery 3 of 4; `hides` once in 40
                         {"then": 4, "hides": 40, "is": 10, "rare": 1}, []))
    # `rare` is declared by one setter only: not enough setters whatever its share.
    rows.append(("lone", {"rare": 5}, {"rare": 5}, []))
    return rows


def check(label, got, want):
    if got != want:
        print(f"FAIL: {label}: got {got!r}, want {want!r}")
        raise SystemExit(1)


one = B.link_words(corpus(1), CORE)
check("joinery qualifies, an indicator used once does not, a core word is left to the core, one setter is no habit",
      sorted(one), ["then"])
for k in (2, 10):
    check(f"the corpus x{k} qualifies the same words", B.link_words(corpus(k), CORE), one)
# The old count rule: 10 uses by 5 setters. `hides` reaches it in a big enough corpus with its share unchanged.
big = corpus(10)
check("hides has 10+ uses by 5+ setters in the big corpus (what the old rule counted)",
      (sum(r[1].get("hides", 0) for r in big) >= 10, len({r[0] for r in big if r[1].get("hides")}) >= 5), (True, True))
check("and still does not qualify", "hides" in B.link_words(big, CORE), False)
check("an authored puzzle (None) is skipped", B.link_words([None] + corpus(1), CORE), one)
print("3 clue-joints share cases")
