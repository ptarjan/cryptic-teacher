#!/usr/bin/env python3
"""Write a blind reader's own whole answer, <id>.answer.json, from its subagent transcript.

    tools/reader_answer.py TRANSCRIPT.jsonl ID... --out DIR

TRANSCRIPT is the output_file the Agent tool names (JSONL). The file written for each ID holds the reader's final answer
unchanged ("text"), the model the transcript records, the agent's id and the time of the answer. settled_grid.one_typing
takes it as proof of who typed a page, so nothing here is ever composed or edited: a transcript with no final answer, or
whose model is missing or mixed, is refused, as is an ID the answer never names and a file already there that says
something else.
"""
import argparse
import json
import re
import sys
from pathlib import Path

#: The tool a subagent reports through, where it has it: its `message` is the final answer.
HANDBACK = "SubagentHandback"


class Refused(Exception):
    pass


def lines_of(transcript):
    return [json.loads(line) for line in Path(transcript).read_text(encoding="utf-8").splitlines() if line.strip()]


def final_answer(lines):
    """(text, time) of the reader's final answer: the message of its handback call that did not fail, else the text of
    its last message where that ended the turn."""
    failed = {block.get("tool_use_id") for line in lines if line.get("type") == "user"
              for block in blocks(line) if block.get("type") == "tool_result" and block.get("is_error")}
    said = [line for line in lines if line.get("type") == "assistant"]
    for line in reversed(said):
        for block in blocks(line):
            if block.get("type") == "tool_use" and block.get("name") == HANDBACK and block.get("id") not in failed:
                return (block.get("input") or {}).get("message"), line.get("timestamp")
    if not said:
        return None, None
    last = said[-1]["message"].get("id")
    parts = [line for line in said if line["message"].get("id") == last]
    content = [block for line in parts for block in blocks(line)]
    if parts[-1]["message"].get("stop_reason") != "end_turn" or any(b.get("type") == "tool_use" for b in content):
        return None, None
    return "".join(b.get("text", "") for b in content if b.get("type") == "text"), parts[-1].get("timestamp")


def blocks(line):
    content = (line.get("message") or {}).get("content")
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def answer(lines):
    """{"model", "agent", "time", "text"} of a transcript's lines; Refused where it cannot say them."""
    models = {line["message"].get("model") for line in lines if line.get("type") == "assistant"}
    if len(models) != 1 or not (model := next(iter(models))) or model.startswith("<"):
        raise Refused(f"the model is missing or mixed: {sorted(map(str, models))}")
    agents = {line.get("agentId") for line in lines if line.get("type") == "assistant"}
    if len(agents) != 1 or not (agent := next(iter(agents))):
        raise Refused("no one agent id: not a subagent's own transcript")
    text, time = final_answer(lines)
    if not text or not text.strip():
        raise Refused("no final answer")
    return {"model": model, "agent": agent, "time": time, "text": text}


def write(transcript, pid, out):
    got = answer(lines_of(transcript))
    if not re.search(rf"(?<![\w-]){re.escape(pid)}(?![\w-])", got["text"]):
        raise Refused(f"the answer never names {pid}")
    path = Path(out) / f"{pid}.answer.json"
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != got:
        raise Refused(f"{path} holds another answer")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("transcript")
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    try:
        for pid in args.ids:
            print(write(args.transcript, pid, args.out))
    except Refused as why:
        print(f"refused: {why}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
