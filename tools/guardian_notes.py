#!/usr/bin/env python3
"""The setter's special instructions a Guardian scan prints under its own puzzle heading.

    python3 tools/guardian_notes.py                  # sweep every filed scan with no preamble
    python3 tools/guardian_notes.py ID [ID ...]      # these puzzles, asked again

The Guardian prints a note under "PUZZLE 17,233 / <SETTER> / title" and over the prize notice, the address form
and the grid, so tools/clue_preamble.py (lines standing directly over the ACROSS heading) never sees it. This
reads the issue's text at archive.org, keeps only the short block under the puzzle's heading, and lists the
ones holding words an instruction uses. It files nothing: the OCR's words are checked against the page's
picture and go into tools/data/preambles.json (tools/file_preambles.py). The same note_block() is asked at
filing (tools/edition_commit.py), which holds a puzzle carrying one back from hints (`awaitsPreamble`).

Resumable: CACHE keeps one line per puzzle asked (its block, never the issue).
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CACHE = Path(os.path.expanduser("~/.cryptic-teacher/guardian-notes.jsonl"))
#: The characters read past a puzzle's heading when nothing ends the block sooner.
SPAN = 2500
#: What ends the block: the prize notice, the address form, the clue list.
END = re.compile(r"cash\s*prize|prize\s+will|will\s+be\s+awarded|book\s+tokens?|send\s+your\s+entry"
                 r"|(?m:^\W{0,3}(?:ACROSS|Across)\W{0,3}$)|(?m:^\W{0,3}Name\b[\s.:_…-]*$)", re.I)
#: Words an instruction about a crossword uses; a paragraph with none is a news item or an advertisement.
TELLS = re.compile(r"(?i)\b(?:clue[ds]?|solutions?|answers?|across|downs?|enter(?:ed)?|entry|grid|diagram|lights?"
                   r"|definitions?|defined|letters?|words?|asterisk\w*|themed?|puzzle|solvers?)\b")


def heading(text, number):
    """The end of puzzle `number`'s own heading in `text`, or None: "PUZZLE 17,233", "CROSSWORD 12,955",
    "Guardian Crossword No 20,461", not the solution's or the prize notice's mention of it."""
    n = str(number)
    pattern = (r"(?i)(?:PUZZLE|CROSSWORD(?:\s+PUZZLE)?(?:\s+No\.?)?)[^\w\n]{0,4}\s*"
               + n[:-3] + r"[ ,.']{0,3}" + n[-3:] + r"\b")
    for m in re.finditer(pattern, text):
        before = text[max(0, m.start() - 60):m.start()]
        if not re.search(r"(?i)solution|send\s+your|entry\s+to", before):
            return m.end()
    return None


def prose(block):
    """The block's paragraphs that are words (not grid squares or specks), whitespace collapsed."""
    out = []
    for para in re.split(r"\n\s*\n", block):
        para = " ".join(para.split())
        words = re.findall(r"[A-Za-z]{2,}", para)
        letters = sum(c.isalpha() for c in para)
        if len(words) >= 3 and letters >= 0.65 * len(para.replace(" ", "")):
            out.append(para)
    return out


def note_block(text, number):
    """The paragraphs printed under puzzle `number`'s heading that read as an instruction: [] when the heading
    holds none, None when the issue's text holds no heading for it."""
    start = heading(text, number)
    if start is None:
        return None
    block = text[start:start + SPAN]
    end = END.search(block)
    paras = prose(block[:end.start()] if end else block)
    # A page that lays the clues apart from the heading prints a note over "Across".
    for m in () if end else re.finditer(r"(?m)^\W{0,3}(?:ACROSS|Across)\W{0,3}$", text[start:start + 8000]):
        paras += [p for p in prose(text[max(start, start + m.start() - 500):start + m.start()]) if p not in paras]
        break
    # From the first paragraph that reads as an instruction to the last: a note's own middle may use none.
    told = [i for i, p in enumerate(paras) if TELLS.search(p)]
    return paras[told[0]:told[-1] + 1] if told else []


#: Words that speak of this puzzle's own clues, answers or grid as a setter's note does: stricter than TELLS,
#: whose paragraphs a person reads, because filing holds a puzzle back on these.
INSTRUCTS = re.compile(r"(?i)\b(?:across|down)\s+(?:answers?|clues?|solutions?)\b"
                       r"|\b(?:answers?|clues?|solutions?)\s+(?:is|are|must|contains?|share|have)\b"
                       r"|\b(?:otherwise\s+undefined|further\s+definition|before\s+entry|asterisk\w*|unclued)\b"
                       r"|\bfeature\s+of\s+the\s+grid\b")
#: The prize notice's and the paper's own wording, which names solutions too.
NOTICE = re.compile(r"(?i)winners|first\s+post|entries\s+to|prize|dictionary|stuck\?")


def instructions(paras):
    """The paragraphs of note_block's that are an instruction for this crossword."""
    return [p for p in paras if INSTRUCTS.search(p) and not NOTICE.search(p)]


def hold(puzzle):
    """At filing: mark a Guardian scan whose issue prints a note under its heading `awaitsPreamble`, so no
    hint is written before the note is read off the page into tools/data/preambles.json. The issue's OCR is
    one reading, too rough to file ("Jetters" for "letters"). The note found, or []."""
    url = (puzzle.get("source") or {}).get("url") or ""
    if puzzle.get("preamble") or "TheGuardian" not in url or not issue_of(url):
        return []
    try:
        text = issue_text(url, tries=2, timeout=30)
    except (urllib.error.URLError, OSError) as error:
        print(f"{puzzle['id']}: special instructions not looked for ({error}); "
              f"python3 tools/guardian_notes.py {puzzle['id']}", file=sys.stderr)
        return []
    found = instructions(note_block(text, puzzle["number"]) or [])
    if found:
        puzzle["awaitsPreamble"] = True
        print(f"{puzzle['id']}: held for its printed note: {' '.join(found)}", file=sys.stderr)
    return found


def issue_of(url):
    """(item, issue name) of an archive.org details URL, or None."""
    m = re.match(r"https://archive\.org/details/([^/]+)/(.+?)/page/", url or "")
    if m:
        item, name = m.group(1), urllib.parse.unquote(m.group(2))
    else:
        m = re.match(r"https://archive\.org/details/([^/]+)/page/", url or "")
        if not m or "%2F" not in m.group(1):
            return None
        item, name = urllib.parse.unquote(m.group(1)).split("/", 1)
    return item, name


def issue_text(url, tries=4, timeout=60):
    """The OCR text archive.org publishes for the issue a puzzle's source.url names."""
    item, name = issue_of(url)
    address = f"https://archive.org/download/{item}/{urllib.parse.quote(name)}_djvu.txt"
    request = urllib.request.Request(address, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                return reply.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError) as error:
            if attempt == tries - 1 or getattr(error, "code", 500) < 500:
                raise
            time.sleep(3 * (attempt + 1))


def wanting(ids):
    """[(id, number, url)] of the Guardian scans among `ids` filed by the archive.org filer with no preamble."""
    import edition_commit
    import puzzle_paths
    out = []
    for pid in ids:
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        puzzle = json.loads(path.read_text(encoding="utf-8"))
        url = (puzzle.get("source") or {}).get("url") or ""
        if edition_commit.off_a_scan(puzzle) and not puzzle.get("preamble") and "TheGuardian" in url:
            out.append((pid, puzzle["number"], url))
    return out


def filed_ids():
    """The cryptic ids the archive.org filer holds a reading of, off its source folder's manifest."""
    import media_manifest
    ids = {}
    with open(media_manifest.DIR / "archiveorg-source.jsonl", encoding="utf-8") as rows:
        for line in rows:
            key = json.loads(line)["key"]
            if key.startswith("cryptic-"):
                ids[key.removesuffix(".json")] = True
    return list(ids)


def ask(row):
    pid, number, url = row
    try:
        return {"id": pid, "url": url, "note": note_block(issue_text(url), number)}
    except (urllib.error.URLError, OSError) as error:
        return {"id": pid, "url": url, "failed": str(error)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args(argv)
    done = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            done[row["id"]] = row
    due = [r for r in wanting(args.ids or filed_ids()) if args.ids or r[0] not in done]
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    print(f"{len(due)} to ask, {len(done)} asked before", flush=True)
    began = time.time()
    with ThreadPoolExecutor(args.workers) as pool, CACHE.open("a", encoding="utf-8") as cache:
        for at, row in enumerate(pool.map(ask, due), 1):
            if "failed" not in row:
                cache.write(json.dumps(row) + "\n")
                cache.flush()
            state = row.get("failed") or ("no heading" if row["note"] is None else " | ".join(row["note"]))
            if state:
                print(f"{row['id']}: {state}", flush=True)
            if at == 20 or at % 100 == 0:
                print(f"-- {at}/{len(due)} at {(time.time() - began) / at:.1f} s each", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
