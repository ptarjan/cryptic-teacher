#!/usr/bin/env python3
# Does edition_backlog.read_editions read a ledger only from where it last stopped, and whole again once it was rewritten?
#
#     python3 tests/test_backlog_read_editions.py
import json
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import edition_backlog as eb
from _check import got_want_wanted_line as check, fails

with tempfile.TemporaryDirectory() as t:
    ledger, state = Path(t) / "filed.jsonl", Path(t) / "state.json"
    row = lambda ed, **kw: json.dumps({"edition": ed, **kw}) + "\n"
    check("no ledger, nothing read", eb.read_editions(ledger, state), set())
    ledger.write_text(row("a", inputs=1) + row("b") + row("c", inputs=1)[:-1])
    check("rows with inputs; a line still being written is not one", eb.read_editions(ledger, state), {"a"})
    ledger.write_text(row("a", inputs=1) + row("b") + row("c", inputs=1))
    parsed, real = [], eb.scan_queue.parse_line
    eb.scan_queue.parse_line = lambda line, where=None: parsed.append(line) or real(line, where)
    check("the finished line is added", eb.read_editions(ledger, state), {"a", "c"})
    check("and only it was read", len(parsed), 1)
    ledger.write_text(row("d", inputs=1) + row("e", inputs=1) + row("f", inputs=1) + row("g", inputs=1))
    check("a rewritten ledger is read whole", eb.read_editions(ledger, state), {"d", "e", "f", "g"})
sys.exit(1 if fails else 0)
