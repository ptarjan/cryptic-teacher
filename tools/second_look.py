#!/usr/bin/env python3
"""A blind second solve of a cold-solved puzzle's cryptic and double definitions.

    python3 tools/second_look.py ID            # the puzzle's file, as the worker left it
    python3 tools/second_look.py --ask FILE ID ...   # only make the calls ID's look will want; their replies go to FILE
    python3 tools/second_look.py ID --asked FILE     # the look, a call FILE already holds not made again
    python3 tools/second_look.py ID --sweep    # the same for a published puzzle (logged as the sweep's)
    python3 tools/second_look.py ID ID ... --sweep   # a bag: one call for the lights of several puzzles
    python3 tools/second_look.py --report      # lights looked at, flagged, re-solved, changed (old -> new), off this tree's files
    python3 tools/second_look.py --switch      # the file whose existence turns the sweep on

A cold solve can fit every crossing and still be wrong, and a definition-only
clue (a cryptic or double definition) has no wordplay to prove the word. So,
once the puzzle has passed validation, one Opus call at medium effort solves
those lights again from the clue, its enumeration, the crossing letters and any
other light the clue names (named_lights) alone: never our answer, no tools, no repo (measured 2026-12-06,
memory cryptic-archive/cryptic-definition-second-look.md: 6-8 of 10 wrong
definition lights caught, 0-2 of 300 right ones flagged). A light is flagged
when the second solver's word differs from ours (by more than one letter dropped or
added, which cannot fill the light: misspelt) or it is 70% sure or less.
A flagged light goes to the existing reopen route (tools/reopen_answers.py), which
blanks it once and has the solve decide afresh; the second solver's word is
never shown to that solve, so a right answer can stand, and one that stands
ships (solutions.reopened settles the light: nothing doubts it again).

The prompt below is the one that was measured. Rewording it voids the numbers.
The lights a clue names were added to its line on 2027-01-01, after the trial:
compare --report's flags on such clues with those before it (8.8%, 1% for the rest).

Each light is second-solved once: `solutions.looked` (entry id -> {answer, sure,
flag}, provenance.SOLUTION_DETAIL) is written into the puzzle file, which is
where a sweep of published puzzles sees it too. A flagged light later carries
`now`, the answer after its re-solve, so `changed` is counted off the files.

The sweep asks for a bag of about BAG_LIGHTS lights drawn from several puzzles in
one call (the clue lines just number across the puzzles; the prompt is unchanged):
the same catches and false alarms as a puzzle a call, a third cheaper (measured
2026-12-06, 41 a call). The replies are split back by puzzle and each puzzle is
written and logged as if it had its own call. A reply missing for a light leaves
only that light unlooked; a failed call leaves every puzzle in the bag unlooked.

The burn makes the live call before the puzzle's turn to land (--ask): a call can
wait minutes for its start, and a landing that waited held its lane. The puzzles
that wait at the same time share one call, a bag as the sweep's (together()): a call
each let at most ~240 puzzles an hour land (12-24). A cloud session makes its own
puzzles' calls and sends the replies with them (tools/cloud_run.sh). The look itself
is still the landing's (--asked): it works out its text from the puzzle as it stands
then, and only a call about that very text counts as made (asked()).

A call that fails, is slow or comes back unparseable is logged and the puzzle
ships as it is; the light stays unlooked. The log is one JSON line per puzzle in
.second_look.jsonl (checked, flagged, changed old -> new, cost).

The sweep of the published puzzles is the burn's last stage
(tools/puzzle_worker.sh worker_second_look_sweep, candidates from
tools/prereset_plan.py --second-look) and stays off until the file named by
switch_path() exists. A published puzzle (published(): HEAD holds every
answer) is never blanked, by the sweep or by the live hook on a re-annotated
one: its `looked` and flags are recorded, the log names them (`held`), and its
answers stay. tools/resolve_flagged.py then solves the flagged lights again
with the answers in place (the sweep's last step, worker_resolve_flagged): a new
answer is taken only where it fits every crossing and its hint validates.
"""
import contextlib
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import claude_call
import full_squares
import gitio
import json_merge
import provenance
import puzzle_paths
from az_letters import letters  # an answer's A-Z, accents folded
from groups import cells, entry_id, leader_of, points_on, shares_light

ROOT = Path(__file__).resolve().parent.parent
MODEL, EFFORT = "opus", "medium"
SURE_MAX = 70          # flagged at this much surety or less
TIMEOUT = int(os.environ.get("CT_SECOND_LOOK_TIMEOUT") or 420)   # a call of up to TIMEOUT_LIGHTS lights
TIMEOUT_LIGHTS = 10    # past this many lights a call gets TIMEOUT_EXTRA seconds more for each
TIMEOUT_EXTRA = 10
ASK_AT_ONCE = 3       # calls made ahead side by side, of every process here (together)
BAG_LIGHTS = 41        # the lights a sweep's bag is filled up to (prereset_plan.second_look_bags)

# Verbatim from the trial (/tmp/defcheck.2/run.py SYS_BLIND).
SYSTEM_PROMPT = """You are an expert solver of British cryptic crosswords. You get unrelated clues, each with its enumeration and a letter pattern (known letters come from crossing answers, ? is unknown). For each, find the answer that fits the pattern and that the clue truly gives. Before settling for a cryptic or double definition, try other words that fit the pattern for letter wordplay (anagram, charade, container, hidden, homophone, deletion, reversal). Letters in the pattern are very probably right.
Reply with one JSON array and nothing else, an object per clue:
{"id": <id>, "answer": "LETTERSONLY", "type": "letters"|"double"|"cryptic"|"guess", "parse": "<at most 12 words>", "sure": <0-100 chance the answer is right>, "other": "<another fitting word nearly as good, or empty>"}"""


def log_path():
    return gitio.live_checkout(ROOT) / ".second_look.jsonl"


def scanned_path():
    """The ids the sweep's picker has seen with no light left to look at, one a line
    (prereset_plan.second_look_ids), so a call never reads those files again."""
    return log_path().with_name(".second_look.scanned")


def switch_path():
    """The sweep's one switch: the sweep runs only while this file exists."""
    return Path(os.environ.get("CT_WORKTREE_ROOT") or Path.home() / ".cryptic-teacher") / "second-look.sweep"


def settled_ids(puzzle):
    d = puzzle.get("solutions") or {}
    return (set(provenance.printed_answers(puzzle)) | set(d.get("graded") or {})
            | set(d.get("reopened") or {}) | set(d.get("looked") or {}))


def definition_lights(puzzle):
    """The entries to second-solve: a model's own answer to an annotated clue
    with no wordplay or a cryptic one, not printed, graded, reopened or looked
    at, and not part of a linked answer, one a themed puzzle alters (the
    crossings spell the altered form, so a solver from the clue always differs),
    a light holding the answers of several clues (the prompt shows only one),
    one whose clue only points at another ("See 9D.": the prompt does not show that one)
    or one the preamble defines (`definedByPreamble`: "Team C" is a row of a league table the
    prompt does not show, Listener 3342)."""
    if provenance.solution_origin_from_file(puzzle) != "model" or puzzle.get("numeric") is True:
        return []
    skip = settled_ids(puzzle) | set(leader_of(puzzle["entries"]))
    out = []
    for e in puzzle["entries"]:
        ann = e.get("annotation")
        if (entry_id(e) in skip or not isinstance(ann, dict) or not letters(e.get("solution"))
                or e.get("alteration") or shares_light(e) or len(e.get("group") or []) > 1
                or ann.get("definedByPreamble") is True
                or not (e.get("clue") or {}).get("text") or points_on(e["clue"]["text"])):
            continue
        wp = ann.get("wordplay")
        if wp is None or (isinstance(wp, dict) and wp.get("op") == "cryptic"):
            out.append(e)
    return out


def pattern(puzzle, entry):
    """The light's letters as the crossing answers give them, ? elsewhere. Its
    own answer never goes in: a cell nothing crosses stays ?."""
    held = {}
    for o in puzzle["entries"]:
        if entry_id(o) == entry_id(entry):
            continue
        for c, ch in full_squares.single(puzzle, o):
            if ch.isalpha():
                held.setdefault(c, ch.upper())
    return "".join(held.get(c, "?") for c in cells(entry))


#: A clue's words for another light: "30 down", "9dn", "6D", "16". A lone letter says the way only against its number ("26 a penny").
NAMED_LIGHT = re.compile(r"(?i)(?<![\d.,:/£$-])\b(\d{1,3})(?:\s*-?\s*(across|down|ac|dn)|([ad]))?\b(?![.,:/-]?\d)")
#: A count some papers print in the clue's words: "(9, two words)".
COUNT_SAID = re.compile(r"\(\d[^()]*\)")


def named_lights(puzzle, entry, entries):
    """What a clue that names other lights needs beside it, " [30 down: MEDUSA]", else "". Without it the second solver has
    "Origin of 30 down" and no 30 down (Listener 55: CERO, where we had CETO). A bare number names the one light that has it.
    A named light that is one of `entries`, asked about in the same call, gives its clue and never our answer."""
    by_id, asking, said = {entry_id(e): e for e in puzzle["entries"]}, {entry_id(e) for e in entries}, {}
    for number, way, letter in NAMED_LIGHT.findall(COUNT_SAID.sub(" ", entry["clue"]["text"])):
        ways = {"a": ("across",), "d": ("down",)}.get((way or letter)[:1].lower(), ("across", "down"))
        named = [i for i in (f"{number}-{w}" for w in ways) if i in by_id]
        if len(named) != 1:
            continue
        eid, light = named[0], by_id[named[0]]
        run = light.get("group") or [eid]
        if entry_id(entry) in (eid, *run):   # its answer is ours, or holds it
            continue
        if eid in asking:
            shown = f'"{light["clue"]["text"]}"'
        else:
            parts = [by_id.get(i) or {} for i in run]
            shown = "".join((x.get("alteration") or {}).get("from") or x.get("solution") or "" for x in parts)
        if shown:
            said[eid.replace("-", " ")] = shown
    return f" [{'; '.join(f'{k}: {v}' for k, v in said.items())}]" if said else ""


def prompt_text(puzzle, entries, start=0):
    """One line a clue: `n | clue (enumeration) | pattern`, and after the clue the lights it names (named_lights).
    Nothing else is shown. `start` numbers the first line: a bag numbers on across its puzzles."""
    return "\n".join(f"{n} | {e['clue']['text']}{named_lights(puzzle, e, entries)} "
                     f"({e['clue'].get('enumeration') or e['length']}) | "
                     f"{pattern(puzzle, e)}" for n, e in enumerate(entries, start))


def parse_replies(txt):
    """The reply's objects one by one: an unescaped quote broke whole-array
    JSON twice in 8 trial calls."""
    out = []
    for m in re.finditer(r"\{[^{}]*\}", txt or ""):
        t = m.group(0)
        try:
            out.append(json.loads(t))
            continue
        except ValueError:
            pass
        t = re.sub(r'("parse"\s*:\s*")(.*?)("\s*(?:,\s*"sure"|\}))',
                   lambda k: k.group(1) + k.group(2).replace('"', "'") + k.group(3), t)
        try:
            out.append(json.loads(t))
        except ValueError:
            pass
    return out


def misspelt(ours, answer):
    """Whether `answer` is `ours` with one letter dropped or added, so a letter too short or long for the light: our word
    misspelt, no rival to it (Listener 974: PHOEBEMERYL for PHOEBEMERYLL, 93 sure, had the right answer blanked)."""
    short, long = sorted((ours, answer), key=len)
    return len(long) == len(short) + 1 and any(long[:i] + long[i + 1:] == short for i in range(len(long)))


def verdict(ours, reply):
    """(their answer, sure, flagged), or None when the reply has no usable answer or surety."""
    answer, sure = letters(str(reply.get("answer") or "")), reply.get("sure")
    if not answer or isinstance(sure, bool) or not isinstance(sure, (int, float)):
        return None
    same = answer == letters(ours) or misspelt(letters(ours), answer)
    return answer, int(sure), not same or sure <= SURE_MAX


def call_timeout(text):
    """Seconds a call may take: TIMEOUT for a puzzle's few lights, more for a bag
    (its answers are longer): TIMEOUT_EXTRA a light past TIMEOUT_LIGHTS."""
    return TIMEOUT + TIMEOUT_EXTRA * max(0, text.count("\n") + 1 - TIMEOUT_LIGHTS)


def call_claude(text):
    """(reply text, cost) from one tool-less `claude -p` in an empty directory;
    raises on any failure."""
    env = claude_call.quiet_env()
    with tempfile.TemporaryDirectory() as cwd:
        r = claude_call.run([os.environ.get("CT_SECOND_LOOK_CLAUDE") or "claude", "-p", "--session-id", str(uuid.uuid4()),
                             "--model", MODEL, "--effort", EFFORT, "--tools", "", "--strict-mcp-config",
                             "--setting-sources", "project", "--system-prompt", SYSTEM_PROMPT,
                             "--output-format", "json"],
                            text, env=env, cwd=cwd, timeout=call_timeout(text))
    return claude_call.json_reply(r)


def spool():
    """Where the calls wanted by the --ask processes of this machine wait for one another (together())."""
    return Path(os.environ.get("CT_SECOND_LOOK_SPOOL") or Path(tempfile.gettempdir()) / "ct-second-look")


def _try_lock(f):
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def renumber(text, start):
    """prompt_text's lines numbered from `start` on, or None when they are not one line a light."""
    out = []
    for n, line in enumerate(text.split("\n")):
        head, bar, rest = line.partition(" | ")
        if not bar or head != str(n):
            return None
        out.append(f"{start + n} | {rest}")
    return out


def call_texts(texts, ask):
    """One call for `texts` (prompt_text's, a puzzle each), as {text: {"text", "reply", "cost"} or {"text", "failed"}}:
    the bag look_bag asks, each reply numbered back to its own text's lines."""
    parts, start = [], 0
    for text in texts:
        parts.append((text, start, renumber(text, start)))
        start += len(parts[-1][2] or [0])
    try:
        reply, cost = ask(texts[0] if len(texts) == 1 else "\n".join(line for _, _, lines in parts for line in lines))
    except Exception as x:   # a failed, slow or garbled call never holds a puzzle
        return {t: {"text": t, "failed": f"{type(x).__name__}: {str(x)[:200]}"} for t in texts}
    if len(texts) == 1:
        return {texts[0]: {"text": texts[0], "reply": reply, "cost": cost}}
    said, out = parse_replies(reply), {}
    for text, at, lines in parts:
        own = [{**r, "id": r["id"] - at} for r in said if isinstance(r.get("id"), int) and at <= r["id"] < at + len(lines)]
        out[text] = {"text": text, "reply": json.dumps(own, ensure_ascii=False),
                     "cost": None if cost is None else round(cost * len(lines) / start, 6)}
    return out


def together(texts, ask, poll=1.0):
    """The calls `texts` want, one dict each (call_texts), shared with every other process here wanting some. A call can
    wait minutes for its start, and there are ASK_AT_ONCE at a time: what comes up meanwhile is one bag of up to
    BAG_LIGHTS lights for the next, the oldest first. A text is a file its asker keeps locked, so one whose asker is
    gone is dropped; a call whose maker is gone leaves its slot unlocked, and its texts are asked again."""
    folder = spool()
    folder.mkdir(parents=True, exist_ok=True)
    mine, done = {}, {}
    for n, text in enumerate(texts):
        name = f"{time.time_ns():020d}-{os.getpid()}-{n}"
        f = open(folder / f"{name}.new", "w", encoding="utf-8")   # open, and so locked, until it is answered
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(text)
        f.flush()
        os.rename(folder / f"{name}.new", folder / f"{name}.want")
        mine[name] = (text, f)
    try:
        while True:
            for name in [n for n in mine if n not in done and (folder / f"{n}.said").exists()]:
                done[name] = json.loads((folder / f"{name}.said").read_text(encoding="utf-8"))
            if len(done) == len(mine):
                return [done[n] for n in mine]
            for slot in range(ASK_AT_ONCE):
                with open(folder / f"slot-{slot}", "a") as held:
                    if not _try_lock(held):
                        continue
                    for left in folder.glob(f"*.taken-{slot}"):   # its caller is gone
                        with contextlib.suppress(FileNotFoundError):
                            left.rename(left.with_suffix(".want"))
                    if any((folder / f"{n}.want").exists() for n in mine):
                        _call_waiting(folder, slot, ask)
                    break
            else:
                time.sleep(poll)
                continue
            if not any((folder / f"{n}.want").exists() or (folder / f"{n}.said").exists() for n in mine if n not in done):
                time.sleep(poll)   # another's call has them
    finally:
        for name, (_, f) in mine.items():
            for path in folder.glob(f"{name}.*"):
                path.unlink(missing_ok=True)
            f.close()


def _call_waiting(folder, slot, ask):
    """One call, in the locked `slot`, for the texts that have waited longest."""
    bag, lights = {}, 0
    for path in sorted(folder.glob("*.want")):
        try:
            with open(path, encoding="utf-8") as f:
                if _try_lock(f):   # nobody waits for it
                    path.unlink(missing_ok=True)
                    continue
                text = f.read()
            size = text.count("\n") + 1
            if bag and (lights + size > BAG_LIGHTS or renumber(text, 0) is None or renumber(bag[next(iter(bag))], 0) is None):
                continue
            path.rename(path.with_suffix(f".taken-{slot}"))
        except FileNotFoundError:   # answered, given up or taken by another call since the listing
            continue
        bag[path.stem] = text
        lights += size
    if not bag:
        return
    said = call_texts(list(dict.fromkeys(bag.values())), ask)
    for name, text in bag.items():
        with open(folder / f"{name}.taken-{slot}", encoding="utf-8") as f:
            gone = _try_lock(f)
        if gone:
            (folder / f"{name}.taken-{slot}").unlink(missing_ok=True)
            continue
        part = folder / f"{name}.part"
        part.write_text(json.dumps(said[text], ensure_ascii=False), encoding="utf-8")
        part.rename(folder / f"{name}.said")
        (folder / f"{name}.taken-{slot}").unlink(missing_ok=True)


def made_calls(path):
    """The calls kept in `path` as {text: call}; none when it does not read."""
    try:
        return {c["text"]: c for c in json.loads(Path(path).read_text(encoding="utf-8"))}
    except (OSError, ValueError, LookupError, TypeError):
        return {}


def ask_ahead(pids, path, ask=call_claude):
    """Make the calls the looks at `pids` will want (together()), and leave each puzzle's text and reply (or why it
    failed) in `path`. One `path` already holds a reply to, from the cloud session that solved the puzzle, is not
    made again. No puzzle's file is touched. One that cannot be read, or has no light to look at, has none."""
    from fetch_puzzle import resolve_puzzle
    from puzzle_io import read_puzzle_file
    made, texts = {t: c for t, c in made_calls(path).items() if isinstance(c.get("reply"), str)}, []
    for pid in pids:
        try:
            puzzle = settle(read_puzzle_file(resolve_puzzle(pid)))[0]
            entries = definition_lights(puzzle)
        except (Exception, SystemExit) as x:   # the look itself says what is wrong with it
            print(f"second_look: {pid}: {type(x).__name__}: {x}", file=sys.stderr)
            continue
        if entries:
            texts.append(prompt_text(puzzle, entries))
    texts = [t for t in dict.fromkeys(texts) if t not in made]
    if texts:
        calls = [*made.values(), *together(texts, ask)]
        json_merge.write_atomic(path, json.dumps(calls), sync=False)


def asked(path, ask=call_claude):
    """`ask`, but a call ask_ahead made about the same text is answered, or fails, as it did then."""
    made = made_calls(path)

    def answer(text):
        call = made.get(text)
        if call is None:
            return ask(text)
        if "reply" not in call:
            raise RuntimeError(call.get("failed"))
        return call["reply"], call.get("cost")
    return answer


def look_bag(puzzles, ask=call_claude):
    """([(puzzle with `solutions.looked` filled for the lights answered, report)],
    call_failed): ONE call for the lights of all `puzzles`, its replies split back
    by puzzle. `ask(text) -> (reply text, cost)` may raise: nothing is recorded
    then, for any puzzle of the bag. A puzzle's cost is its share of the call's."""
    plan, parts, total = [], [], 0
    for puzzle in puzzles:
        entries = definition_lights(puzzle)
        rep = {"id": puzzle["id"], "checked": 0, "flagged": [], "eligible": len(entries)}
        plan.append((puzzle, entries, rep, total))
        if entries:
            parts.append(prompt_text(puzzle, entries, total))
            total += len(entries)
    if not total:
        return [(puzzle, rep) for puzzle, _, rep, _ in plan], False
    bag = sum(1 for _, entries, _, _ in plan if entries)
    try:
        txt, cost = ask("\n".join(parts))
    except Exception as x:   # a failed, slow or garbled call never holds a puzzle
        for _, entries, rep, _ in plan:
            if entries:
                rep["failed"] = f"{type(x).__name__}: {str(x)[:200]}"
        return [(puzzle, rep) for puzzle, _, rep, _ in plan], True
    answered = {}
    for r in parse_replies(txt):
        n = r.get("id")
        if isinstance(n, int) and 0 <= n < total and n not in answered:
            answered[n] = r
    out = []
    for puzzle, entries, rep, start in plan:
        if not entries:
            out.append((puzzle, rep))
            continue
        rep["cost"] = cost if bag == 1 or cost is None else round(cost * len(entries) / total, 6)
        if bag > 1:
            rep["bag"] = {"puzzles": bag, "lights": total}
        got = {}
        for k, entry in enumerate(entries):
            v = verdict(entry["solution"], answered[start + k]) if start + k in answered else None
            if v:
                got[k] = v
        looked = dict((puzzle.get("solutions") or {}).get("looked") or {})
        for k, (answer, sure, flag) in sorted(got.items()):
            eid = entry_id(entries[k])
            looked[eid] = {"answer": answer, "sure": sure, "flag": flag}
            rep["flagged"] += [eid] if flag else []
        rep["checked"] = len(got)
        if len(got) < len(entries):
            rep["unanswered"] = len(entries) - len(got)
        if got:
            puzzle = provenance.with_solution_detail(puzzle, {**provenance.solution_detail(puzzle), "looked": looked})
        out.append((puzzle, rep))
    return out, False


def look(puzzle, ask=call_claude):
    """(puzzle with `solutions.looked` filled for the lights answered, report):
    a bag of one. `ask(text) -> (reply text, cost)` may raise: nothing is recorded then."""
    return look_bag([puzzle], ask)[0][0]


def committed_path(pid):
    """Where HEAD holds the puzzle's file, or None when it has none. Found in
    HEAD, never by the tree's own file: a grid promoted from a clues-only record
    has none once its run is discarded, and that read as an error, so
    published() refused to reopen a light the look had just flagged (book-9058)."""
    folder = f"puzzles/{puzzle_paths.series_folder(pid)}/"
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", "HEAD", folder],
                           cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    return next((n for n in names if n.endswith(f"/{pid}.json")), None)


def committed_puzzle(pid, rel=None):
    """The puzzle's file as HEAD holds it, or None when HEAD has none. `rel`: its committed_path(), when known."""
    rel = rel or committed_path(pid)
    if rel is None:
        return None
    return json.loads(subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True,
                                     text=True, check=True).stdout)


def published(pid):
    """Whether the puzzle already ships with all its answers: HEAD's file has
    every light answered. A puzzle solved in this very run has no such file
    (its solve is not committed; one with no HEAD file was never published at
    all), so its flagged lights may be blanked and solved again; a published
    one is never blanked, since a blank light makes it unsolved on the site.
    An error reading HEAD says published: the safe side."""
    from puzzle_io import puzzle_is_solved
    try:
        head = committed_puzzle(pid)
        return head is not None and bool(puzzle_is_solved(head))
    except (Exception, SystemExit):   # series_folder exits on an id of no series
        return True


def settle(puzzle):
    """(puzzle, [{light, was, now}]): each flagged light whose re-solve is in
    gets `now`, once. `was` is solutions.reopened's answer."""
    d = provenance.solution_detail(puzzle)
    looked, done = dict(d.get("looked") or {}), []
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    for eid, rec in list(looked.items()):
        was, e = (d.get("reopened") or {}).get(eid), by_id.get(eid)
        if rec.get("flag") and "now" not in rec and was and e and e.get("solution"):
            looked[eid] = {**rec, "now": e["solution"]}
            done.append({"light": eid, "was": was, "now": e["solution"]})
    if not done:
        return puzzle, []
    return provenance.with_solution_detail(puzzle, {**d, "looked": looked}), done


def log(rec):
    rec = {"at": time.strftime("%FT%T"), **rec}
    try:
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass
    print("second_look: " + json.dumps(rec, ensure_ascii=False), file=sys.stderr)


def may_go_back(puzzle, flagged):
    """Those of the `flagged` lights the reopening accepts (reopen_answers.reopenable), which rules on the file with
    its looks in it. The rest ship: a fill that proved its grid's shared squares does so only whole."""
    import reopen_answers
    allowed = set(reopen_answers.reopenable(puzzle))
    return [i for i in flagged if i in allowed]


def second_look_bag(pids, via="live", ask=call_claude, reps_out=None):
    """Look at the files of puzzles `pids` in place with ONE call: ({id: the
    flagged light ids (leader ids) the caller may reopen}, whether the call
    failed). A published puzzle's are none: its look and flags are recorded and
    its answers stay (see published()); nor is one the reopening would
    refuse (may_go_back). `reps_out`, a dict, gets each puzzle's
    report (checked, failed, ...) for a caller that must tell a call that failed
    from one with nothing flagged."""
    from fetch_puzzle import resolve_puzzle
    from puzzle_write import write_puzzle_file
    from puzzle_io import read_puzzle_file
    loaded, reps = [], {}
    for pid in pids:
        try:
            path = resolve_puzzle(pid)
            puzzle = read_puzzle_file(path)
        except (Exception, SystemExit) as x:   # one unreadable puzzle never holds the bag
            reps[pid] = {"id": pid, "checked": 0, "flagged": [], "failed": f"read: {type(x).__name__}: {str(x)[:200]}"}
            continue
        loaded.append((pid, path, puzzle) + settle(puzzle))
    results, call_failed = look_bag([settled for _, _, _, settled, _ in loaded], ask)
    for (pid, path, puzzle, _, changed), (out, rep) in zip(loaded, results):
        rep.update(via=via, changed=changed)
        if rep["flagged"] and published(pid):
            rep.update(published=True, held=rep["flagged"], flagged=[])
        elif rep["flagged"]:
            may = may_go_back(out, rep["flagged"])
            rep.update(held=[i for i in rep["flagged"] if i not in may], flagged=may)
        if out is not puzzle:
            try:
                write_puzzle_file(path, out)
            except Exception as x:   # refused write: the puzzle ships as it was
                rep.update(failed=f"write: {str(x)[:200]}", flagged=[], checked=0)
        reps[pid] = rep
    for rep in reps.values():
        if rep["checked"] or rep.get("changed") or rep.get("failed") or via == "sweep":
            log(rep)
    if reps_out is not None:
        reps_out.update(reps)
    return {pid: reps[pid]["flagged"] for pid in pids}, call_failed


def second_look(pid, via="live", ask=call_claude, rep_out=None):
    """Look at puzzle `pid`'s file in place (a bag of one); its flagged light
    ids. `rep_out`, a dict, gets the report."""
    reps = {}
    flagged, _ = second_look_bag([pid], via, ask, reps)
    if rep_out is not None:
        rep_out.update(reps[pid])
    return flagged[pid]


def report(root=None):
    """Counts of looked, flagged, re-solved and changed lights over the files
    under `root`, and each change as {puzzle, light, was, now}: `was` is
    solutions.reopened's answer, `now` the answer after the re-solve."""
    n = {"puzzles": 0, "lights": 0, "flagged": 0, "resolved": 0, "changed": 0, "changes": []}
    for f in sorted(Path(root or ROOT / "puzzles").rglob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8")).get("solutions") or {}
        except (OSError, ValueError, AttributeError):
            continue
        looked = d.get("looked")
        if not isinstance(looked, dict) or not looked:
            continue
        n["puzzles"] += 1
        for eid, r in looked.items():
            n["lights"] += 1
            n["flagged"] += bool(r.get("flag"))
            if "now" in r:
                n["resolved"] += 1
                was = (d.get("reopened") or {}).get(eid)
                if was and was != r["now"]:
                    n["changed"] += 1
                    n["changes"].append({"puzzle": f.stem, "light": eid, "was": was, "now": r["now"]})
    return n


def main(argv):
    if argv[:1] == ["--report"]:
        r = report()
        print(json.dumps({k: v for k, v in r.items() if k != "changes"}))
        for c in r["changes"]:
            print(f"{c['puzzle']} {c['light']}: {c['was']} -> {c['now']}")
        return 0
    if argv[:1] == ["--switch"]:
        print(switch_path())
        return 0
    if argv[:1] == ["--ask"] and len(argv) > 2:
        ask_ahead(argv[2:], argv[1])
        return 0
    ask = call_claude
    if argv[1:2] == ["--asked"] and len(argv) == 3:
        ask = asked(argv[2])
        argv = argv[:1]
    sweep = "--sweep" in argv
    pids = [a for a in argv if a != "--sweep"]
    if not pids or any(a.startswith("-") for a in pids) or (len(pids) > 1 and not sweep):
        print(__doc__)
        return 2
    reps, flagged, call_failed = {}, {}, False
    try:
        flagged, call_failed = second_look_bag(pids, via="sweep" if sweep else "live", ask=ask, reps_out=reps)
    except Exception as x:   # whatever goes wrong here, the puzzles ship
        print(f"second_look: {' '.join(pids)}: {type(x).__name__}: {x}", file=sys.stderr)
        call_failed = True
    print("flagged: " + " ".join(i for p in pids for i in flagged.get(p, [])))
    # The sweep's caller (puzzle_worker.sh worker_lane_job) must know a call that
    # failed (a spent window, a timeout) from one that answered: 3, once for the
    # whole bag. The live hook always ships the puzzle, so it stays 0.
    one_failed = len(pids) == 1 and any(r.get("failed") for r in reps.values())
    return 3 if sweep and (call_failed or one_failed) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
