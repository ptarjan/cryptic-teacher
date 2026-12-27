#!/usr/bin/env python3
# media_manifest.last gives the row latest() would for one key, without parsing the others.
#
#     python3 tests/test_manifest_last.py
import _path  # puts tools/ on sys.path
import json
import tempfile
from pathlib import Path

import media_manifest

with tempfile.TemporaryDirectory() as d:
    media_manifest.DIR = Path(d)
    rows = [{"edition": "A/1", "sources": [1]}, {"edition": "A/2", "sources": ["A/1"]}, {"edition": "A/1", "sources": [2]},
            {"edition": "A/11", "sources": []}, {"edition": "A/3", "sources": ["A/1"]}]
    text = "\n".join(json.dumps(r) for r in rows)
    media_manifest.path("m").write_text(text + '\n\0\0\n{"edition": "A/1", cut')
    whole = {r["edition"]: r for r in rows}
    for name in whole:
        assert media_manifest.last("m", "edition", name) == whole[name], name
    assert media_manifest.last("m", "edition", "A/9") is None
    assert media_manifest.last("none", "edition", "A/1") is None
print("ok")
