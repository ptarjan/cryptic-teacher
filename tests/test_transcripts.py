#!/usr/bin/env python3
"""tools/transcripts.py: which files there are, a turn is its message id and not its lines, a Tail reads only what is new."""
import json
import os

import _calls
import _path  # puts tools/ on sys.path
import transcripts


def line(kind, **more):
    return json.dumps({"type": kind, **more})


def said(mid, block, **more):
    return line("assistant", message={"id": mid, "model": "m", "usage": {"output_tokens": 5}, "content": [block]}, **more)


def test_files(tmp_path):
    for name, at in (("a-cryptic/s.jsonl", 100), ("a-cryptic/s/subagents/x.jsonl", 300), ("b/t.jsonl", 200),
                     ("b/t/tool-results/no.jsonl", 300), ("b/notes.txt", 300)):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
        os.utime(path, (at, at))

    def found(*args):
        return sorted(p.relative_to(tmp_path).as_posix() for p in transcripts.files(tmp_path, *args))
    assert found() == ["a-cryptic/s.jsonl", "a-cryptic/s/subagents/x.jsonl", "b/t.jsonl"]
    assert found(200) == ["a-cryptic/s/subagents/x.jsonl", "b/t.jsonl"]
    assert found(None, "*cryptic*") == ["a-cryptic/s.jsonl"]
    assert not list(transcripts.files(tmp_path / "nowhere"))
    assert not list(transcripts.files(tmp_path / "nowhere", 0, "*"))


def test_turns(tmp_path):
    path = tmp_path / "s.jsonl"
    call = {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}
    answer = {"type": "tool_result", "tool_use_id": "t1", "content": "out"}
    path.write_text("\n".join([
        line("user", timestamp="T0", message={"content": "go"}), "{broken", "7",
        said("m1", {"type": "text", "text": " hello "}, timestamp="T1"), said("m1", call, timestamp="T2"),
        line("user", timestamp="T3", message={"content": [answer]}),
        line("assistant", uuid="u9", message={"content": None}), line("cost-state")]))
    held = transcripts.turns(path)
    assert list(held) == ["m1", "u9"]
    assert (held.started, held.ended, held.opening) == ("T0", "T3", "go")
    first, bare = held["m1"], held["u9"]
    assert (first.model, first.usage, first.text, first.times) == ("m", {"output_tokens": 5}, "hello", ["T1", "T2"])
    assert first.tools == [("Bash", {"command": "ls"})] and first.results == [answer]
    assert (bare.model, bare.usage, bare.tools, bare.text) == (None, {}, [], "")
    try:
        transcripts.records(tmp_path / "nowhere")
    except OSError:
        return
    raise AssertionError("a file that cannot be read is said at the call")


def test_tail(tmp_path):
    path = tmp_path / "s.jsonl"
    tail = transcripts.Tail()

    def read(text, *wanted):
        with open(path, "a") as f:
            f.write(text)
        return [r["n"] for r in tail.records(path, *wanted)]
    assert read('{"n": 1}\n{"n": 2}\n{"n"') == [1, 2]
    assert read("") == []
    assert read(': 3}\nbad\n{"n": 4}') == [3, 4], "half a line waited; a whole one with no newline yet does not"
    assert read('\n{"n": 5}\n{"n": 6}\n', lambda raw: b"6" in raw) == [6]
    assert tail.off == path.stat().st_size
    tail.ino = path.stat().st_ino
    assert not tail.moved(path.stat())
    stopped = transcripts.Tail()
    next(stopped.records(path))
    assert stopped.off == len('{"n": 1}\n'), "a caller that stops has read as far as it was given"
    path.write_text("")
    assert tail.moved(path.stat()), "a shorter file"
    other = tmp_path / "new"
    other.write_text("x" * 1000)
    os.replace(other, path)
    assert tail.moved(path.stat()), "another file under the name"


if __name__ == "__main__":
    _calls.run(globals())
