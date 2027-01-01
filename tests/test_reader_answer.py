#!/usr/bin/env python3
"""tools/reader_answer.py writes a reader's answer only as its transcript has it."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import reader_answer
from _check import indented as check, fails

ID = "listener-9"


def said(content, model="model-a", mid="m1", stop="end_turn"):
    return {"type": "assistant", "agentId": "agent1", "timestamp": "2026-01-01T00:00:00Z",
            "message": {"id": mid, "model": model, "stop_reason": stop, "content": content}}


def text(words):
    return {"type": "text", "text": words}


def refused(lines):
    try:
        reader_answer.answer(lines)
    except reader_answer.Refused:
        return True
    return False


final = f"=== {ID}.grid\n.r \n"
got = reader_answer.answer([said([text("looking")], mid="m0", stop="tool_use"), said([text(final)])])
check("the last text is the answer, unchanged", got["text"] == final and got["model"] == "model-a" and got["agent"] == "agent1")
call = {"type": "tool_use", "id": "t1", "name": reader_answer.HANDBACK, "input": {"message": final}}
check("a handback's message is the answer", reader_answer.answer([said([call], stop="tool_use")])["text"] == final)
denied = {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "is_error": True}]}}
check("a handback that failed is no answer", refused([said([call], stop="tool_use"), denied]))
check("a transcript ending in a tool call has no answer", refused([said([text("x"), {"type": "tool_use", "name": "Read"}], stop="tool_use")]))
check("two models are refused", refused([said([text("a")], mid="m0"), said([text("b")], model="model-b")]))
check("no model is refused", refused([said([text("a")], model=None)]))
check("no assistant line is refused", refused([]))

with tempfile.TemporaryDirectory() as tmp:
    log = Path(tmp) / "t.jsonl"
    log.write_text(json.dumps(said([text(final)])) + "\n", encoding="utf-8")
    check("written for a page it names", reader_answer.main([str(log), ID, "--out", tmp]) == 0
          and json.loads((Path(tmp) / f"{ID}.answer.json").read_text(encoding="utf-8"))["text"] == final)
    check("refused for a page it never names", reader_answer.main([str(log), "listener-90", "--out", tmp]) == 1)
    log.write_text(json.dumps(said([text(final + "more")])) + "\n", encoding="utf-8")
    check("another answer is not written over it", reader_answer.main([str(log), ID, "--out", tmp]) == 1)

sys.exit(1 if fails else 0)
