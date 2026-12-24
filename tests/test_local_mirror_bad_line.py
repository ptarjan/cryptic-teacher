"""A line of ready.txt.wants or .got that is no JSON is skipped, the rows around it taken."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import local_mirror as lm

ready = os.path.join(tempfile.mkdtemp(), "ready.txt")
Path(ready).write_text("")
good = '{"unit": "u", "need": "item/edition", "op": "%s"}\n'
Path(ready + ".wants").write_text(good % "a" + "not json\n" + good % "b")
Path(ready + ".got").write_text('{"need": "n\n{"need": "item/edition", "state": "ok"}\n')
os.environ["CT_LOCAL_MIRROR"] = ready
lm.refresh(force=True)
assert lm._STATE["wants"]["u"] == {("item/edition", "a"), ("item/edition", "b")}
assert lm._STATE["got"] == {"item/edition": {"ok"}}
with open(ready + ".wants", "a") as f:
    f.write("\0\0 torn\n" + good % "c")
lm._new_wants()
assert ("item/edition", "c") in lm._STATE["wants"]["u"]
print("ok")
