#!/usr/bin/env python3
"""media_manifest.parse_new when a line of its store does not parse (the FT unit, 2026-12-21: the
network mount gave one torn read of a sound file and the unit died): a second read is tried, and
a line still bad costs only its own post a parse."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import media_manifest as mm  # noqa: E402

with tempfile.TemporaryDirectory() as d:
    mm.DIR = Path(d) / "manifests"
    mm.DIR.mkdir()
    posts = Path(d) / "blog" / "posts"
    posts.mkdir(parents=True)
    store = Path(d) / "store.jsonl"
    for i in (1, 2, 3):
        post = {"id": i, "title": f"t{i}", "date": "2020-01-01"}
        (posts / f"{i}.json").write_text(json.dumps(post))
        with open(mm.path(mm.posts_name(posts)), "a", encoding="utf-8") as f:
            f.write(json.dumps(mm.post_row(post)) + "\n")
    opened = []

    def run():
        opened.clear()
        return mm.parse_new(posts, "r", "v", lambda p: opened.append(p["id"]) or p["title"], store)

    out, save = run()
    save()
    assert out == ["t1", "t2", "t3"] and opened == [1, 2, 3], (out, opened)
    out, _ = run()
    assert out == ["t1", "t2", "t3"] and opened == [], (out, opened)

    good = store.read_text()
    lines = good.splitlines(True)
    store.write_text(lines[0] + lines[1][:20] + "\n" + lines[2])
    out, save = run()
    assert out == ["t1", "t2", "t3"] and opened == [2], (out, opened)
    save()
    assert store.read_text() == good

    # Torn once, sound on the second read: nothing is parsed again.
    real, reads = mm._stored, []
    mm._stored = lambda p: reads.append(p) or (({}, 1) if len(reads) == 1 else real(p))
    out, _ = run()
    mm._stored = real
    assert out == ["t1", "t2", "t3"] and opened == [] and len(reads) == 2, (out, opened, reads)
print("ok")
