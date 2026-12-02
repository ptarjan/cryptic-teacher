"""NOTICE_BLANK: a verdict written incomplete (skip "a clue is blank: ...") with a light no reading laid a clue on is one NOTICE_TAIL's
reread is due for; a verdict skipped for another reason, a complete one, or one with other blanks only is not."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))


if __name__ == "__main__":
    spec = importlib.util.spec_from_file_location(
        "nb", Path(__file__).parent.parent / "tools" / "reasons" / "20261224_2359_notice_blank.py")
    nb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nb)
    blank = {"20-down": "no reading laid a clue on it"}
    skip = "a clue is blank: only a puzzle with every clue goes to the corpus"
    assert nb.lost_verdict({"number": 21211, "blank": blank, "skip": skip})
    assert nb.lost_verdict({"number": 21211, "blank": blank})
    assert nb.lost_verdict({"number": 21249, "refused": "no reading parses"})
    assert not nb.lost_verdict({"number": 21211, "blank": blank, "skip": "already held: the reading votes"})
    assert not nb.lost_verdict({"number": 21211, "blank": {"3-down": "a stray mark inside a word"}, "skip": skip})
    assert not nb.lost_verdict({"number": None, "blank": blank})
    # The lander stamps REREAD with the push minute (UTC), so only its shape is fixed.
    from datetime import datetime, timezone
    assert datetime.fromisoformat(nb.REREAD).utcoffset() == timezone.utc.utcoffset(None), nb.REREAD
    print("ok")
