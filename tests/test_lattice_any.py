"""LATTICE_ANY: a refused-"not a grid" row of any paper is due only while read before the cutoff; a row read after, or refused otherwise, is not."""
import importlib.util
from pathlib import Path

import _path  # noqa: F401  (puts tools/ on sys.path)

spec = importlib.util.spec_from_file_location("lattice_any", Path(__file__).parent.parent / "tools" / "reasons" / "20261212_2359_lattice_any.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

refused = [{"number": 3001, "leaf": 0, "refused": "the ink under the title is 706x755, not a grid", "cause": "not-a-grid"}]
row = {"edition": "GaleSundayTimes1983UKEnglish/1983-10-30", "inputs": "x", "readAt": "2999-01-01T00:00:00+00:00", "verdicts": refused}
if __name__ == "__main__":
    assert not mod.due(row)  # read after the push
    assert not mod.due({**row, "readAt": "2020-01-01T00:00:00+00:00", "verdicts": [{"number": 1, "refused": "no reading parses"}]})
    assert not mod.due({})
    print("ok")
