#!/usr/bin/env python3
"""Private Eye Cyclops crosswords the Eye no longer serves, from the Wayback Machine.

Usage:
  python3 tools/privateeye_wayback.py fetch        # list and download every capture
  python3 tools/privateeye_wayback.py index        # print number -> what the captures hold
  python3 tools/privateeye_wayback.py read-scans 13 25   # read scans' page images (privateeye_scans.py)

The Eye's own .puz downloads (tools/fetch_privateeye.py) start at No 300
(Nov 2005) and fifteensquared's posts at Dec 2006. Before that the Eye's site
printed the current crossword as HTML text, and the Wayback Machine kept it:

  1998-2005  private-eye.co.uk/xword.htm (and /noframe/xword.htm): "EYE
             CROSSWORD 105 by Cyclops" / "No. 249", the clues, then
             "Solution to Crossword No. 104" (or "Crossword 248 winner") and
             that puzzle's answers. From about 2003 it links
             download/cyclops<N>.puz and images/grid<issue>.gif.
  2005-2012  sections.php?section_link=crossword[&issue=<issue>]: "No. 307 by
             Cyclops", the clues, then "Previous Crossword Solution".

So each capture gives one puzzle's clues and the one before's answers. The
crossword number is the issue number - 845 throughout (No 105 = issue 950,
May 1998; No 249 = issue 1094; No 307 = issue 1152).

Captures go to downloads.PRIVATE_EYE_WAYBACK/<timestamp>.html (one per
distinct digest), the CDX listing to cdx.txt beside them. They are untrusted
downloads: this only reads them as text.
"""
import argparse
import collections
import datetime
import html
import json
import pickle
import re
import sys
import time
import unicodedata
import urllib.parse
from pathlib import Path

import clue_repair
import clue_text
import downloads
import provenance
from http_fetch import polite_bytes as get

TOOL = "tools/privateeye_wayback.py"
DIR = downloads.PRIVATE_EYE_WAYBACK
ISSUE_OFFSET = 845
MAX_NODES = 4_000_000
# Longest line of blocks in any of the 777 Cyclops 15x15s filed (a column's).
MAX_BLACK_RUN = 9
# (url, matchType) of every page that printed the crossword, and the .puz/.gif
# files the 2003-2005 page linked.
# The CDX key sorts a query's arguments ("issue=1165&section_link=crossword"),
# so sections.php is listed whole and filtered on the original URL.
PAGES = [("private-eye.co.uk/xword.htm", "exact", None),
         ("private-eye.co.uk/noframe/xword.htm", "exact", None),
         ("private-eye.co.uk/frames/xword.htm", "exact", None),
         ("private-eye.co.uk/sections.php", "prefix", "original:.*section_link=crossword.*")]
FILES = [("private-eye.co.uk/download/", "prefix", "original:.*puz"),
         ("private-eye.co.uk/images/grid", "prefix", None)]


def cdx(url, match, flt=None, to="2013"):
    # No collapse=digest: on these urlkeys it dropped most captures (sections.php:
    # 4 of 132); listing() dedupes by digest instead.
    q = urllib.parse.urlencode({"url": url, "matchType": match, "to": to, "filter": "statuscode:200",
                                "fl": "timestamp,original,digest"})
    if flt:
        q += "&" + urllib.parse.urlencode({"filter": flt})
    return [line.split() for line in get("http://web.archive.org/cdx/search/cdx?" + q).decode().splitlines()]


def listing():
    rows = []
    for url, match, flt in PAGES + FILES:
        rows += [r for r in cdx(url, match, flt) if len(r) == 3]
    seen, out = set(), []
    for ts, orig, digest in rows:
        if digest not in seen:
            seen.add(digest)
            out.append((ts, orig, digest))
    return out


def local_name(ts, orig):
    tail = orig.rsplit("/", 1)[-1]
    if tail.endswith((".puz", ".gif")):
        return f"files/{ts}_{tail}"
    return f"{ts}.html"


def fetch():
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / "files").mkdir(exist_ok=True)
    rows = listing()
    (DIR / "cdx.txt").write_text("".join(" ".join(r) + "\n" for r in rows))
    got = 0
    for ts, orig, _digest in rows:
        path = DIR / local_name(ts, orig)
        if path.exists():
            continue
        try:
            path.write_bytes(get(f"http://web.archive.org/web/{ts}id_/{orig}"))
            got += 1
        except Exception as e:
            print(f"{ts} {orig}: {e}", file=sys.stderr)
    print(f"{len(rows)} captures listed, {got} downloaded to {DIR}")
    save_summary()


# ---------- reading a capture ----------

NUMBER = re.compile(r"EYE CROSSWORD\s+(\d{1,3})\b|\bNo\.\s*(\d{1,3})\s+(?=by Cyclops|'|ACROSS)", re.I)
SOLUTION = re.compile(r"Solution to Crossword No\.?\s*(\d{1,3})|Crossword\s+(\d{1,3})\s+winner"
                      r"|(Previous Crossword Solution)", re.I)
TAIL = re.compile(r"\bEntries to\b|Back to Private Eye|£\s?\d|\bThis site features\b"
                  r"|Arrived here unexpectedly|Send your entries", re.I)
#: A link's tail naming its direction: "23/4dn" (No 112), "4/16ac/22dn".
LINK_SIDE = r"\s*(?:across|down|ac|dn)\b\.?|[ad]\b\.?"
ENUM = clue_text.ENUM_OR_SEE
#: "See Preamble" is a clue's whole text too (Cyclops 199's 1/29/40/78/58/60).
SEE_TAIL = r"See (?:\d{1,2}\s*(?:ac|dn|across|down)?|Preamble)\.?"
#: Written by hand into a page reading where the page was seen to print no count;
#: the light files only with a source_rows.PRINTED_COUNT_WRONG row (printed None).
NO_COUNT = "(no count)"
CLUE = re.compile(r"(?:^|(?<=\s))(\d{1,2}(?:\s*/\s*\d{1,2}(?:" + LINK_SIDE + r")?)*)\s+(.*?)\s*(" + ENUM + "|"
                  + SEE_TAIL + "|" + re.escape(NO_COUNT) + r")(?=\s+\d{1,2}\s*[/\s(A-Za-z\"'£]|\s*$)", re.I)
#: A printed solution's number, a link's tail maybe naming its direction ("5/7 ac.", No 147).
ANSWER_KEY = r"(\d{1,2}(?:/\d{1,2}(?:\s*(?:ac|dn)\b\.?)?)*)"
ANSWER = re.compile(ANSWER_KEY + r"\s+([^\d]+?)(?=\s+\d{1,2}[\s/]|\s*\.?\s*$)")
#: The last answer before the page's next item, ending at its full stop ("26 Mimic. ur) .1S", No 271).
LAST_ANSWER = re.compile(r"\s*" + ANSWER_KEY + r"\s+([^\d.]+?)\.(?=\s)")


def text_of(raw, encoding="cp1252", plain=False):
    """One line of text. `plain` (an archive.org scan's OCR text) is not HTML:
    a stray "<" in the OCR would otherwise eat everything up to the next ">"
    as a tag, which lost the crossword from 6 in 10 scans."""
    t = raw.decode(encoding, "replace")
    if not plain:
        t = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", t)
        t = re.sub(r"<[^>]+>", " ", t)
        t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def split_dirs(part):
    """'ACROSS ... DOWN ...' -> (across text, down text) or None."""
    # Headings by case and a following number, so a clue's "going down on" isn't one
    # (or a scan's "|", "l", "I" misread for 1 before a capital: "DOWN | Picture"),
    # and not the direction of a pointer ("13 See 4 Down", No 271).
    m = re.search(r"\b(?:ACROSS|Across)\b\s*:?(.*?)\b(?<!\d )(?:DOWN|Down)\b\s*:?(?=\s*(?:\d|[|lIi]\s+(?:[A-Z]|\(see)))(.*)$", part, re.S)
    return (m.group(1).strip(), m.group(2).strip()) if m else None


def clue_rows(part, scan=False):
    """light_spec rows ({"number", "clue", "enumeration"}) of one direction's
    text, or None if any text is left between or after the clues. A scan's
    OCR (`scan`) may leave punctuation specks between clues, and after the
    last across clue the grid's OCR junk: text with no enumeration in it,
    dropped (a real clue lost in it leaves a light the grid rebuild refuses)."""
    if scan:
        part = clue_text.tidy_ocr_clues(" " + part, scope="run")
        # Grid junk with no digit straight after the last clue's enumeration
        # ("... Dead mad-looking (4-4) eS ; i aes Ane", No 328) hid that clue.
        last = None
        for last in re.finditer(ENUM, part, re.I):
            pass
        if last and not re.search(r"\d", part[last.end():]):
            part = part[:last.end()]
    rows, pos = [], 0
    for m in CLUE.finditer(part):
        gap = part[pos:m.start()]
        if gap.strip() and not (scan and not re.search(r"[A-Za-z0-9]", gap)):
            return None
        pos = m.end()
        nums = re.findall(r"\d{1,2}", m.group(1))
        # "23/4dn": the tail's direction kept, for from_rows to link by.
        sides = {n: "across" if d.strip()[0].lower() == "a" else "down"
                 for n, d in re.findall(r"/\s*(\d{1,2})(" + LINK_SIDE + ")", m.group(1), re.I)}
        text, tail = m.group(2).strip(), m.group(3)
        if re.match(r"see preamble", tail, re.I) and not text:
            rows.append({"number": ",".join(nums), "clue": "See Preamble", "enumeration": None})
            continue
        if tail.lower() == NO_COUNT:
            rows.append({"number": ",".join(nums), "clue": text, "enumeration": None,
                         **({"linkSides": sides} if sides else {})})
            continue
        see = re.match(r"\(?\s*see (\d{1,2})", tail, re.I)
        if see and not text:
            # "(see 15, also 45)": a light two linked answers share names both heads (No 147).
            also = re.match(r"\(?\s*see \d{1,2},? also (\d{1,2})", tail, re.I)
            rows.append({"number": nums[0], "enumeration": None,
                         "clue": f"See {see.group(1)}" + (f", also {also.group(1)}" if also else "")})
            continue
        if see:
            return None
        rows.append({"number": ",".join(nums), "clue": text,
                     "enumeration": clue_text.enum_figures(tail[1:-1]),
                     **({"linkSides": sides} if sides else {})})
    left = part[pos:]
    if scan and not re.search(ENUM, left, re.I) and not re.search(r"\bSee \d", left):
        left = ""
    if left.strip() or not rows:
        return None
    return rows


def answer_rows(part, direction):
    """fetch_privateeye.solve_from_rows rows [(key, direction, LETTERS)]."""
    out = []
    # The page's next item runs on after the last answer ("23 Blair. MONDAY,
    # MARCH 3, 44 BC ..."): it swallowed No 73's 23dn and added keys 0, 4, 94.
    # A headline in capitals needs no stop before it ("26 Dick STOP THIS INHUMAN", No 18).
    part = re.split(r"\.\s+(?=[A-Z]{4,}\b)|(?<=[a-z])\s+(?=[A-Z]{3,}\s+[A-Z]{3,}\b)", part)[0]
    part = clue_text.mend_numbered_run(part)
    seen = set()
    found = []
    matches = [m for m in ANSWER.finditer(part) if len(re.sub(r"[^A-Za-z]", "", m.group(2))) <= 40]
    for m, after in zip(matches, matches[1:] + [None]):
        found.append(m.groups())
        # A break after a full stop ends the list: the rest is the page's next item (No 287).
        if after is None or after.start() > m.end() + 1:
            last = LAST_ANSWER.match(part, m.end())
            if last:
                found.append(last.groups())
                break
    for key, words in found:
        key = re.sub(r"[\s.]", "", key)
        words = _unjunk(words)
        # "28 See. factor": the column broke inside the linked "12/14 Feel-good
        # factor"; the lowercase tail belongs to the last linked answer (No 27).
        wrap = re.match(r"([A-Z][a-z]+\.)\s+([a-z][a-z' \-]*)$", words)
        linked = [i for i, r in enumerate(out) if "/" in r[0]]
        if wrap and linked:
            k, d, lt = out[linked[-1]]
            out[linked[-1]] = (k, d, lt + re.sub(r"[^A-Z]", "", wrap.group(2).upper()))
            words = wrap.group(1)
        # "7 (see 5 ac.)": the pointer's direction is no answer.
        if re.match(r"\s*(?:\(?see\b(?!\.)|(?:ac|dn)\b\.?\))", words, re.I) or key in seen:
            continue
        letters = re.sub(r"[^A-Z]", "", unicodedata.normalize("NFKD", words).upper())
        if letters and len(letters) <= 40 and int(re.match(r"\d+", key)[0]) > 0:
            seen.add(key)
            out.append((key, direction, letters))
    return out


def grid_rows(puzzle, rows):
    """answer_rows' rows less those numbered over 40 that name no light of this
    grid: a jumbo's numbers run past 80, a number that size in the page's other
    text is no answer."""
    lights = {e["number"] for e in puzzle["entries"]}
    return [r for r in rows
            if int(re.match(r"\d+", r[0])[0]) <= 40 or int(re.match(r"\d+", r[0])[0]) in lights]


def _unjunk(words):
    """An answer's words without the speckle the scan read from the picture
    beside them ("Minors JA, : yy, ee", No 61): from the first token with a
    stray comma, colon or bar, if only short tokens follow it."""
    toks = words.split()
    for i, t in enumerate(toks[1:], 1):
        if re.search(r"[,:;|]", t) and not re.search(r"[A-Za-z]{4}", " ".join(toks[i:])):
            return " ".join(toks[:i])
    return words


def scan_number(t, issue):
    """(number, end of heading) of a scan whose "EYE CROSSWORD N" the OCR
    mangled ("EYE CROSSWORI by Cyclops D 157"): a number near "by Cyclops"
    within 2 of the one the issue implies (issue - ISSUE_OFFSET, which drifts
    by one in the early years), else the solution's number + 1 if that is."""
    want = issue - ISSUE_OFFSET
    for m in re.finditer(r"\bby Cyclops\b", t, re.I):
        near = t[max(0, m.start() - 60):m.end() + 40]
        for n in re.findall(r"(?<![\d£])(\d{1,3})(?![\d,)])", near):
            if abs(int(n) - want) <= 2:
                return int(n), m.end()
        sol = SOLUTION.search(t, m.end())
        if sol and sol.group(1) and abs(int(sol.group(1)) + 1 - want) <= 2:
            return int(sol.group(1)) + 1, m.end()
    return None


def read_capture(raw, encoding="cp1252", plain=False, issue=None):
    """{"number", "rows": {"across", "down"} | None, "prev", "answers": [...] | None}.
    `plain` and `issue`: an archive.org scan's OCR text, of that issue."""
    t = text_of(raw, encoding, plain)
    m = NUMBER.search(t)
    if m and issue and abs(int(m.group(1) or m.group(2)) - (issue - ISSUE_OFFSET)) > 2:
        m = None  # a misread heading ("EYE CROSSWORD 883" in issue 883)
    if m:
        num, end = int(m.group(1) or m.group(2)), m.end()
    elif issue and scan_number(t, issue):
        num, end = scan_number(t, issue)
    else:
        return None
    body = t[end:]
    sol = SOLUTION.search(body)
    clues = body[:sol.start()] if sol else body
    # The print issue (archive.org scans) sets "£100 prize" above ACROSS and
    # the entry notice under the last down clue: keep ACROSS up to that notice.
    # The heading in capitals first: an article's "across London" (No 245) is not it.
    across = re.search(r"\bACROSS\b", clues) or re.search(r"\bACROSS\b", clues, re.I)
    if across:
        clues = TAIL.split(clues[across.start():])[0]
    out = {"number": num, "rows": None, "prev": None, "answers": None}
    dirs = split_dirs(clues)
    if dirs:
        a, d = clue_rows(dirs[0], plain), clue_rows(dirs[1], plain)
        if a and d:
            a, d = clue_repair.repair_rows(a, d)
        # Square 1 starts a light: a list missing it lost its first clues
        # (a scan's column set above its heading), refused before the
        # minutes a grid search spends finding no grid.
        if a and d and "1" in (a[0]["number"].split(",")[0], d[0]["number"].split(",")[0]):
            out["rows"] = {"across": a, "down": d}
    if sol:
        out["prev"] = int(sol.group(1) or sol.group(2)) if not sol.group(3) else num - 1
        rest = body[sol.end():]
        rest = re.sub(r"^\s*Winner:?\s*[^A-Z]*[A-Z.\s'\-]+?(?=ACROSS)", "", rest)
        rest = TAIL.split(rest)[0]
        dirs = split_dirs(rest)
        if dirs:
            out["answers"] = answer_rows(dirs[0], "across") + answer_rows(dirs[1], "down")
    return out


#: Seconds between saves of index()'s readings, so a killed run resumes.
SAVE_EVERY = 60

#: The issues, counted from number + ISSUE_OFFSET, whose scans can hold a
#: number's clues or its answers: the offset drifts by one, and the answers
#: are printed up to two issues on.
ISSUES_AROUND = range(-1, 4)


def index(numbers=None):
    """{number: {"clues": [(ts, rows)], "answers": [(ts, rows)], "puz": path|None}}.
    With `numbers`, only the captures that can hold them are read (every web
    capture; a scan by its issue), so the other numbers are partial: never
    summarize such a result."""
    got = {}
    kept, read = load_readings(), {}
    wanted = None if numbers is None else {n + ISSUE_OFFSET + k for n in numbers for k in ISSUES_AROUND}
    scans = [p for pattern in ("*_djvu.txt", "*_page.txt") for p in sorted((DIR / "ia").glob(pattern))
             if wanted is None or int(p.stem.split("_")[0]) in wanted]
    saved = time.monotonic()
    # Web captures, then the archive.org print scans (IA/<issue>_djvu.txt, UTF-8).
    # Last, a scan's clues read off its page image (privateeye_scans.py), so
    # build() takes them over the same scan's OCR text.
    for path in sorted(DIR.glob("*.html")) + scans:
        try:
            scan = path.suffix == ".txt"
            st = path.stat()
            key = (path.name, st.st_size, st.st_mtime_ns)
            # Read again only what is new: the daily run must not reread every
            # capture off the network drive.
            cap = kept[key] if key in kept else read_capture(
                path.read_bytes(), "utf-8" if scan else "cp1252", plain=scan,
                issue=int(path.stem.split("_")[0]) if scan else None)
            read[key] = cap
            if key not in kept and time.monotonic() - saved >= SAVE_EVERY:
                save_readings({**kept, **read})
                saved = time.monotonic()
        except Exception as e:  # one odd capture never stops the rest
            print(f"{path.name}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        if not cap:
            continue
        ts = path.stem
        if cap["rows"]:
            got.setdefault(cap["number"], {}).setdefault("clues", []).append((ts, cap["rows"]))
        if cap["answers"]:
            got.setdefault(cap["prev"], {}).setdefault("answers", []).append((ts, cap["answers"]))
    for path in sorted((DIR / "files").glob("*_cyclops*.puz")):
        n = int(re.search(r"cyclops(\d+)\.puz", path.name).group(1))
        got.setdefault(n, {})["puz"] = str(path)
    if numbers is not None:  # what was not looked at stays kept
        read = {**kept, **read}
    if read.keys() != kept.keys():
        save_readings(read)
    return got


def readings_path():
    """index()'s parsed captures, kept on the SSD: {(name, size, mtime): capture}."""
    import media_manifest
    return media_manifest.DIR / "privateeye-readings.pickle"


def readings_version():
    import media_manifest
    return media_manifest.source_version("privateeye_wayback.py", "clue_repair.py", "clue_text.py")


def load_readings():
    """The kept readings, or {} when there are none or the parser changed."""
    try:
        version, kept = pickle.loads(readings_path().read_bytes())
    except (OSError, ValueError, TypeError, EOFError, pickle.UnpicklingError):
        return {}
    return kept if version == readings_version() else {}


def save_readings(read):
    p = readings_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_bytes(pickle.dumps((readings_version(), read)))
    tmp.replace(p)


def fetch_ia(numbers=None):
    """Download the OCR text of the archive.org scan of each Cyclops number's
    issue (item private-eye-magazine-<issue>, file <issue>_djvu.txt), for the
    numbers not filed (or `numbers`). Issues 846 on are there (531 items in all,
    2026-10-13): No 1 is issue 846."""
    import puzzle_paths
    (DIR / "ia").mkdir(parents=True, exist_ok=True)
    nums = numbers or [n for n in range(LOST_FIRST, LOST_LAST + 1)
                       if not puzzle_paths.find(f"cyclops-{n}")]
    got = 0
    for n in nums:
        issue = n + ISSUE_OFFSET
        path = DIR / "ia" / f"{issue}_djvu.txt"
        if path.exists():
            continue
        try:
            path.write_bytes(get(IA_TEXT.format(issue=issue)))
            got += 1
        except Exception as e:
            print(f"cyclops-{n} (issue {issue}): {e}", file=sys.stderr)
    print(f"{got} scan texts downloaded to {DIR / 'ia'}")
    save_summary()


IA_TEXT = "https://archive.org/download/private-eye-magazine-{issue}/{issue}_djvu.txt"


def read_scans(numbers):
    """Read each number's clues off its archive.org scan's page image
    (privateeye_scans.read) into ia/<issue>_page.txt, for `file` to file.
    The number runs a step off issue - ISSUE_OFFSET in the early years
    (No 13 is in issue 857), so the issues either side are read too when
    the first holds another number. Returns {number: why not}."""
    import privateeye_scans
    why, done = {}, {}  # done: issue -> (number it prints, why not)
    for n in numbers:
        last = None
        for issue in (n + ISSUE_OFFSET, n + ISSUE_OFFSET - 1, n + ISSUE_OFFSET + 1):
            path = DIR / "ia" / f"{issue}_page.txt"
            if not (DIR / "ia" / f"{issue}_djvu.txt").exists():
                continue
            if issue in done:  # read for the number before: its outcome stands
                got, reason = done[issue]
                if got == n:
                    if reason:
                        why[n] = reason
                    break
                continue
            try:
                got, text, reason = privateeye_scans.read(issue, get)
            except Exception as e:  # one bad scan is a reason, not the end of the run
                got, text, reason = None, None, f"{type(e).__name__}: {e}"
            done[issue] = (got, reason)
            print(f"  issue {issue}: No {got}: {reason or 'read'}", flush=True)
            last = last or (got is None and reason)
            if text:
                path.write_text(text + "\n")
            else:  # an earlier reading this one refuses is no capture
                path.unlink(missing_ok=True)
            if got == n:
                if reason:
                    why[n] = reason
                break
        else:
            why.setdefault(n, last or "no scan of the issue or those either side prints it")
    return why


def capture_url(ts):
    """The Wayback (or archive.org) URL a capture was read from."""
    if ts.endswith(("_djvu", "_page")):
        return f"https://archive.org/details/private-eye-magazine-{ts[:-5]}"
    for line in (DIR / "cdx.txt").read_text().splitlines():
        t, orig, _ = line.split()
        if t == ts:
            return f"https://web.archive.org/web/{ts}/{orig}"
    return f"https://web.archive.org/web/{ts}/http://www.private-eye.co.uk/xword.htm"


# ---------- building a puzzle ----------

def build(num, held):
    """(puzzle, None) or (None, why not) for Cyclops `num` from its captures."""
    import fetch_privateeye as fp
    clues = held.get("clues") or []
    if held.get("puz") and clues:
        try:  # a truncated capture of the .puz (184) leaves the page's clues
            fp.parse_puz(Path(held["puz"]).read_bytes())
        except ValueError as e:
            print(f"  cyclops-{num}: the .puz does not read ({e}); using the page")
            held = {**held, "puz": None}
    if held.get("puz"):
        puz = fp.parse_puz(Path(held["puz"]).read_bytes())
        puzzle = fp.convert(num, puz)
        url = capture_url(Path(held["puz"]).name.split("_")[0])
        how = "the Eye's own .puz, from the Wayback Machine"
    elif clues:
        ts, rows = clues[-1]
        # Two issues' pages read as one number (a heading lost and the
        # solution's number misread) with different clues: neither is sure.
        pages = {json.dumps(r, sort_keys=True) for t, r in clues if t.endswith("_page")}
        if len(pages) > 1:
            return None, "two scans' page images print different clues under this number"
        import cyclops_jumbos
        jumbo = cyclops_jumbos.config(num)
        solved = (jumbo or {}).get("grid")
        puzzle, why = from_rows(num, rows, held.get("answers"),
                                solved or hand_grid(num) or page_grid(ts), jumbo=jumbo)
        if puzzle is not None and solved:
            # Solved from the clues and a blog's answers, not read off a page.
            puzzle.pop("gridFromScan", None)
        if puzzle is not None and jumbo:
            puzzle, why = cyclops_jumbos.apply(puzzle, jumbo)
        if puzzle is None:
            return None, why
        url = capture_url(ts)
        how = {"_djvu": "the issue's archive.org scan, its OCR text",
               "_page": "the issue's archive.org scan, its page image read by OCR"}.get(
                   ts[-5:], "the Eye's crossword page, from the Wayback Machine")
    else:
        return None, "no capture prints its clues"
    puzzle["source"] = {"publisher": "Private Eye", "url": url,
                        "retrievedFrom": "archive.org" if "/details/" in url else "web.archive.org",
                        "acquiredBy": TOOL, "acquiredOn": datetime.date.today().isoformat(),
                        **({} if held.get("puz") else
                           {"gridOrigin": "published" if puzzle.pop("gridFromScan", False)
                            else "reconstructed"})}
    if not puzzle.get("date"):
        day = fp.fetch_cover_date(num + ISSUE_OFFSET)
        puzzle["date"] = day.isoformat() if day else None
    for ts, rows in held.get("answers") or []:
        solutions, problem = fp.solve_from_rows(puzzle, grid_rows(puzzle, rows))
        if solutions:
            for e in puzzle["entries"]:
                e["solution"] = solutions[f"{e['number']}-{e['direction']}"]
            # The Eye's own printed solution: the published origin, no detail.
            puzzle = provenance.drop_solution_detail(puzzle)
            print(f"  cyclops-{num}: answers from the solution printed in capture {ts}")
            break
        print(f"  cyclops-{num}: the answers in capture {ts} do not fit: {problem}")
    print(f"  cyclops-{num}: {how}")
    return puzzle, None


#: The sizes a Cyclops grid prints: 15x15, and the yearly jumbo's 27x27.
GRID_SIZES = (15, 27)


#: Grids read off a page image where trove_grid reads none or misreads it,
#: keyed by number: rows of "#" and ".". Held to the clue list like any grid.
HAND_GRIDS = Path(__file__).parent / "data" / "cyclops_grids.json"


def hand_grid(num):
    return json.loads(HAND_GRIDS.read_text()).get(str(num))


def page_grid(ts):
    """The grid trove_grid reads off capture `ts`'s scanned page
    (ia/pages/<issue>_<leaf>.jpg, an "<issue>_page" or "<issue>_djvu"
    capture), or None: no page image, or none reads as one 15x15 or 27x27 grid."""
    issue, _, kind = str(ts).partition("_")
    if kind not in ("page", "djvu") or not issue.isdigit():
        return None
    import trove_grid
    grids = []
    for path in sorted((DIR / "ia" / "pages").glob(f"{issue}_*.jpg")):
        try:
            grid, _why = trove_grid.read_grid(path)
        except Exception:  # an unreadable leaf is no evidence either way
            grid = None
        if grid and len(grid) in GRID_SIZES and len(grid[0]) == len(grid):
            grids.append(grid)
    return grids[0] if len(grids) == 1 else None


def grid_misfits(grid, spec, groups=None):
    """What of the clue list `spec` ((number, direction, length) in printed
    order, None where unread) and its linked `groups` ([(direction, index),
    ...], total) the grid does not print: [] when it prints exactly these
    lights, the same count each way, numbered and as long as the list says."""
    import reconstruct_grid as rg
    lights = rg.lights_from_grid(grid)
    off, cells = [], {}
    for d in ("across", "down"):
        have = [(n, size) for n, dd, size in lights if dd == d]
        want = [(n, size) for n, dd, size in spec if dd == d]
        if len(have) != len(want):
            off.append(f"{len(want)} {d} clues, {len(have)} {d} lights")
            continue
        for i, ((gn, gsize), (n, size)) in enumerate(zip(have, want)):
            if n is not None and n != gn:
                off.append(f"{n} {d} is numbered {gn}")
            elif size is not None and size != gsize:
                off.append(f"{n} {d} counts {size}, {gsize} cells")
            cells[(d, i)] = gsize
    for members, total in groups or []:
        got = [cells.get(tuple(m)) for m in members]
        if None not in got and sum(got) != total:
            off.append(f"a linked answer counts {total}, its lights {sum(got)} cells")
    return off


def repair_grid(grid, spec, groups=None, max_misfits=3):
    """(grid, cells) where the scan's `grid` misreads a cell or two -- a
    black square read white or the reverse (No 44's 20ac read eight cells
    where the page shows seven) -- and exactly one way of flipping one cell,
    one cell and its 180-degree partner, or two such pairs makes it print
    the clue list exactly (grid_misfits empty); else (None, None). The clue
    list, which the printed counts and answers confirm, is the evidence;
    two repairs that fit settle nothing."""
    if len(grid_misfits(grid, spec, groups)) > max_misfits:
        return None, None
    size = len(grid)
    flips = []
    for y in range(size):
        for x in range(size):
            p = (size - 1 - y, size - 1 - x)
            flips.append(((y, x),))
            if p > (y, x):
                flips.append(((y, x), p))
    def flipped(cells):
        rows = [list(r) for r in grid]
        for y, x in cells:
            rows[y][x] = "." if rows[y][x] == "#" else "#"
        return ["".join(r) for r in rows]
    pairs = [f for f in flips if len(f) == 2]
    for tries in (flips, [a + b for i, a in enumerate(pairs) for b in pairs[i + 1:]]):
        fits = {}
        for cells in tries:
            g = flipped(cells)
            if not grid_misfits(g, spec, groups):
                fits.setdefault(tuple(g), cells)
        if len(fits) == 1:
            (g, cells), = fits.items()
            return list(g), cells
        if fits:
            return None, None
    return None, None


def correct_counts(num, rows, table=None):
    """`rows` with each count the OCR misread put right, by the rows of
    source_rows.SOURCE_LIGHT_WRONG (or `table`) keyed cyclops-`num`: served
    {"enumeration": <as read>} -> corrected {"enumeration": <as printed>}.
    The row holds the evidence (the page seen, the next issue's answer), so
    no count changes silently; a row whose count the reading no longer
    serves is warned about and left alone. A linked head ("11,24") is keyed
    by its first number."""
    import source_rows
    pid = f"cyclops-{num}"
    table = source_rows.SOURCE_LIGHT_WRONG if table is None else table
    rows = {d: [dict(r) for r in rows.get(d) or []] for d in ("across", "down")}
    for (row_pid, eid), (served, corrected, _why) in table.items():
        if row_pid != pid:
            continue
        n, _, d = eid.partition("-")
        hit = [r for r in rows.get(d, []) if re.split(r"\D+", str(r.get("number") or ""))[0] == n]
        if len(hit) != 1 or hit[0].get("enumeration") != served.get("enumeration"):
            print(f"WARNING: SOURCE_LIGHT_WRONG {pid} {eid} is STALE: the reading serves "
                  f"{[r.get('enumeration') for r in hit]}, not {served} -- left as read",
                  file=sys.stderr)
            continue
        hit[0]["enumeration"] = corrected["enumeration"]
        print(f"  {pid}: {eid} counts ({corrected['enumeration']}), the OCR read "
              f"({served['enumeration']}) (SOURCE_LIGHT_WRONG)")
    return rows


def paper_printed_counts(num, rows):
    """(`rows` with each count the paper printed wrong read by the count its
    answer has, {light: the count as printed}): source_rows.PRINTED_COUNT_WRONG
    keyed cyclops-`num`. The grid is laid by the answer's count; the filed
    clue keeps the printed one, and the write lays its separators
    (mend_printed_counts). No 13's "(5,4)" for PENIS, five cells: the next
    issue owns the cock-up."""
    import source_rows
    pid = f"cyclops-{num}"
    rows = {d: [dict(r) for r in rows.get(d) or []] for d in ("across", "down")}
    kept = {}
    for (row_pid, eid), (printed, read, _why) in source_rows.PRINTED_COUNT_WRONG.items():
        if row_pid != pid:
            continue
        n, _, d = eid.partition("-")
        hit = [r for r in rows.get(d, []) if re.split(r"\D+", str(r.get("number") or ""))[0] == n]
        if len(hit) == 1 and hit[0].get("enumeration") == printed:
            hit[0]["enumeration"] = read
            kept[eid] = printed
    return rows, kept


def count_hint(num, misfits):
    """The refusal's pointer when the scan's grid disagrees with the list only
    in single lights' counts: each may be a misread count, which a
    SOURCE_LIGHT_WRONG row puts right once the page or the printed answer
    confirms the scan's length -- never on the scan's word alone."""
    if not misfits or not all(re.fullmatch(r"\d+ (across|down) counts \d+, \d+ cells", m)
                              for m in misfits):
        return ""
    m = re.match(r"(\d+) (across|down) counts (\d+), (\d+) cells", misfits[0])
    return (f"; if the page prints the scan's length, add source_rows.SOURCE_LIGHT_WRONG"
            f"[('cyclops-{num}', '{m[1]}-{m[2]}')] = ({{'enumeration': <as read>}}, "
            f"{{'enumeration': <as printed, {m[4]} letters>}}, why)")


def named_tails(rows, entries):
    """{entry id: printed clue} of each "See N" tail a head's linkSides names
    (clue_rows), its clue made "See N <head's direction>" in `entries` so
    resolve_groups takes that head, not the same number in the tail's own
    direction."""
    from groups import entry_id
    by = {(str(e["number"]), e["direction"]): e for e in entries}
    printed = {}
    for side in ("across", "down"):
        for row in rows.get(side) or []:
            head = str(row.get("number") or "").split(",")[0]
            for n, d in (row.get("linkSides") or {}).items():
                e = by.get((n, d))
                if e and re.fullmatch(r"See " + head + r"\.?", e["clue"] or "", re.I):
                    printed[entry_id(e)] = e["clue"]
                    e["clue"] = f"See {head} {side}"
    return printed


def shared_runs(rows, entries):
    """{leader id: ids} of the linked heads ("15,52") that share a light with another head's answer
    (Nos 18, 147), for groups.share_lights: one "See N" per pointer cannot say both. {} where no light
    is shared, or a head's tail number names two lights with no direction printed."""
    from groups import entry_id
    ids_of = {}
    for e in entries:
        ids_of.setdefault(str(e["number"]), {})[e["direction"]] = entry_id(e)
    runs = {}
    for side in ("across", "down"):
        for row in rows.get(side) or []:
            head, *tails = str(row.get("number") or "").split(",")
            if not tails or not row.get("enumeration") or side not in ids_of.get(head, {}):
                continue
            run = [ids_of[head][side]]
            for n in tails:
                here = ids_of.get(n, {})
                named = (row.get("linkSides") or {}).get(n)
                run.append(here.get(named) if named else next(iter(here.values())) if len(here) == 1 else None)
            if None not in run:
                runs[run[0]] = run
    held = collections.Counter(i for run in runs.values() for i in set(run))
    return {lead: run for lead, run in runs.items() if any(held[i] > 1 for i in run)}


def pin_word_lengths(groups, across, down):
    """Give a linked group's lights their lengths when its enumeration has one
    number per light ("6,7" over 11 across and 1 down): the words are the
    lights, so nothing is left to search. Mutates the lights, returns the
    groups still open. Cyclops 63 and 73 ran out of budget with the split
    free and prove empty in seconds with it pinned."""
    lights = {"across": across, "down": down}
    left = []
    for members, total in groups:
        lead = lights[members[0][0]][members[0][1]]
        sizes = [int(t) for t in re.findall(r"\d+", (lead[3] or {}).get("enumeration") or "")]
        if len(sizes) == len(members) and sum(sizes) == total and min(sizes) > 0:
            for (d, i), size in zip(members, sizes):
                lights[d][i][1] = size
        else:
            left.append((members, total))
    return left


def sides_by_grid(rows, grid):
    """`rows` with each linked tail that prints no direction and has no entry of its own (No 328's
    "/22") given, in the head's `linkSides`, the one direction the scan's grid numbers a light so."""
    import reconstruct_grid as rg
    lit = {}
    for n, d, _size in rg.lights_from_grid(grid):
        lit.setdefault(str(n), set()).add(d)
    listed = {str(r.get("number") or "") for d in ("across", "down") for r in rows.get(d) or []}
    out = {}
    for d in ("across", "down"):
        out[d] = []
        for r in rows.get(d) or []:
            tails = str(r.get("number") or "").split(",")[1:]
            found = {n: next(iter(lit[n])) for n in tails if n not in listed and len(lit.get(n, ())) == 1}
            out[d].append({**r, "linkSides": {**found, **(r.get("linkSides") or {})}} if found else r)
    return out


def only_pairing(options):
    """[n per row] when exactly one way gives each row a different one of its
    `options` (sets, as many rows as numbers), else None. A sole pairing
    always leaves some row or number with one choice, so peeling those finds
    it: no walk of every permutation (a jumbo off by hundreds never ended)."""
    left = {i: set(o) for i, o in enumerate(options)}
    out = [None] * len(options)
    while left:
        forced = next(((i, next(iter(o))) for i, o in left.items() if len(o) == 1), None)
        if forced is None:
            takers = {}
            for i, o in left.items():
                for n in o:
                    takers.setdefault(n, []).append(i)
            forced = next(((t[0], n) for n, t in takers.items() if len(t) == 1), None)
        if forced is None:
            return None
        i, n = forced
        out[i] = n
        del left[i]
        for o in left.values():
            o.discard(n)
        if not all(left.values()):
            return None
    return out


def renumbered_by_grid(rows, grid):
    """`rows` with each clue number the scan's grid shows no light for put
    right (No 26's "3 (8)" for 8 across, the 8 misread), when the grid's
    unnumbered-by-the-list lights of that direction pair with those clues
    one way only by length. The caller keeps the result only if the grid
    then prints the list exactly, so a wrong pairing files nothing."""
    import reconstruct_grid as rg
    lights = rg.lights_from_grid(grid)
    out = {d: [dict(r) for r in rows.get(d) or []] for d in ("across", "down")}
    for d in out:
        have = {n: size for n, dd, size in lights if dd == d}
        head = lambda r: re.split(r"\D+", str(r.get("number") or ""))[0]
        bad = [r for r in out[d] if head(r).isdigit() and int(head(r)) not in have]
        free = sorted(set(have) - {int(head(r)) for r in out[d] if head(r).isdigit()})
        if not bad or len(bad) != len(free):
            continue

        def size(r):
            nums = re.findall(r"\d+", r.get("enumeration") or "")
            return sum(map(int, nums)) if nums and "," not in str(r.get("number")) else None
        fit = only_pairing([{n for n in free if size(r) in (None, have[n])} for r in bad])
        if fit is None:
            continue
        for r, n in zip(bad, fit):
            tail = str(r["number"])[len(head(r)):]
            r["number"] = f"{n}{tail}"
        out[d].sort(key=lambda r: int(head(r)) if head(r).isdigit() else 0)
    return out


def from_rows(num, rows, answers=None, image=None, fixes=None, jumbo=None):
    """A puzzle with no answers from light_spec rows, its grid rebuilt from
    the clue numbers and enumerations (as tools/fetch_nation.py does).
    `answers`, [(ts, answer_rows)] from the solution the next issue printed:
    each single light's answer goes into the search, so the one grid they
    agree in is found where the clue list alone fits two (Nos 56, 59).
    `image`, the grid read off the issue's scanned page (page_grid): when it
    prints exactly the clue list's lights it is the grid, with no search --
    the evidence that settles a list two grids fit (No 269), or one the
    search runs out of budget on. One that disagrees is no evidence, and
    the refusal says where it disagrees (No 30's 22dn reads "(6)" over five
    cells)."""
    import cyclops_jumbos
    import light_spec
    from clues_only import entries_from_grid, worded_entries
    import reconstruct_grid as rg
    from fetch_nation import linked_groups
    from file_penguin_puzzle import separators
    from groups import entry_id, share_lights
    from normalise_linked_enumerations import normalise_record, resolve_groups
    rows = correct_counts(num, rows, fixes)
    rows, paper_counts = paper_printed_counts(num, rows)
    # "See Preamble" prints no count; the caption's list is the head's count.
    if jumbo and "unclued" in jumbo:
        for r in rows["across"] + rows["down"]:
            if r.get("clue") == "See Preamble" and not r.get("enumeration"):
                r["enumeration"] = jumbo["unclued"]["enumeration"]
    # Unclued shaded words are neither numbered nor listed: masked before
    # anything holds the scan's grid to the clue list.
    if image and jumbo and "shaded" in jumbo:
        image, why = cyclops_jumbos.shaded_masked(image, jumbo["shaded"])
        if image is None:
            return None, why
    if image:
        rows = sides_by_grid(rows, image)
        fixed_rows = renumbered_by_grid(rows, image)
        if fixed_rows != rows:
            f_across, f_down, _n, f_damage = light_spec.build_spec(fixed_rows)
            f_spec = [(lg[0], d, None if lg[2].startswith("linked") else lg[1])
                      for d, lights in (("across", f_across), ("down", f_down)) for lg in lights]
            if not f_damage and not grid_misfits(image, f_spec):
                print(f"  cyclops-{num}: clue numbers the scan's grid shows no light for "
                      f"renumbered by its lengths")
                rows = fixed_rows
    across, down, _notes, damage = light_spec.build_spec(rows)
    if damage:
        return None, "clue list damaged: " + "; ".join(damage)
    for lg in across + down:
        if lg[2].startswith("linked"):
            lg[1] = None
    groups = pin_word_lengths(linked_groups(rows, across, down), across, down)
    given = {}
    for _ts, arows in answers or []:
        given = {(k, d): w for k, d, w in arows if "/" not in k}
        if any(given.get((str(lg[0]), d)) for d, lights in (("across", across), ("down", down))
               for lg in lights):
            break
        given = {}
    from clue_repair import fill_missing_sizes
    fill_missing_sizes(across, down, given)
    spec = [(lg[0], d, lg[1]) for d, lights in (("across", across), ("down", down)) for lg in lights]
    words = [given.get((str(n), d)) if n and size and len(given.get((str(n), d)) or "") == size
             else None for n, d, size in spec]
    if not any(words):
        words = None
    # Every Cyclops is 15x15; the linked lights' free lengths need more search
    # than the Nation's budget.
    # A jumbo with a perimeter ring: the ring's own edges are no clued lights.
    if jumbo and "ring" in jumbo:
        if not image:
            return None, "a perimeter puzzle's grid is read off the scan, and none reads"
        image = cyclops_jumbos.ring_masked(image, jumbo["ring"].get("keep", ()))
    elif jumbo and not image:
        return None, "a jumbo's grid is read off the scan, and none reads"
    misfits = grid_misfits(image, spec, groups) if image else None
    if misfits:
        fixed, cells = repair_grid(image, spec, groups)
        if fixed:
            print(f"  cyclops-{num}: the scan's grid misread cell(s) {list(cells)} "
                  f"(row, col): flipped, it prints the clue list exactly ({', '.join(misfits)})")
            image, misfits = fixed, []
    if image and not misfits:
        grid = list(image)
    else:
        grid, why = rg.unique_grid(spec, cols=15, rows=15, max_nodes=MAX_NODES, groups=groups,
                                   words=words, min_light=3, no_square=True,
                                   min_row_white=3, max_black_run=MAX_BLACK_RUN)
        if grid is None:
            seen = f"; the scan's grid: {', '.join(misfits[:4])}" if misfits else ""
            return None, f"grid did not rebuild: {why}{seen}{count_hint(num, misfits)}"
    entries, problems = entries_from_grid(grid, across, down)
    if problems:
        return None, "; ".join(problems)
    for e in entries:
        e["clue"] = (e["clue"] or "").strip()
    # A tail the head names the direction of ("23/4dn", where 4 across has
    # its own clue and 23 down too) points at the head by number alone,
    # "See 23": named for the grouping, "See 23 across", then put back.
    printed = named_tails(rows, entries)
    # Answers sharing a light are laid by their heads' numbers (shared_runs): no
    # pointer can say which of two runs it is, so those lights are left out here.
    shared = shared_runs(rows, entries)
    held = {i for run in shared.values() for i in run}
    others = [e for e in entries if entry_id(e) not in held]
    normalise_record({"puzzle": {"entries": others}, "fill": {}})
    grouped = resolve_groups(others)
    # The preamble's order of the unclued lights (1/29/40/78/58/60) is the order
    # the caption's counts run in, not the numbers' order.
    if jumbo and "unclued" in jumbo:
        order = jumbo["unclued"]["lights"]
        for lead, ids in list(grouped.items()):
            if sorted(ids) == sorted(order):
                grouped[lead] = list(order)
                for i in order:
                    grouped[i] = list(order)
    for e in entries:
        e["clue"] = printed.get(entry_id(e), e["clue"])
    by_id = {entry_id(e): e for e in entries}
    share_lights(grouped, shared, by_id)
    seps = {}
    for e in entries:
        if not e.get("enumeration"):
            continue
        ids = grouped.get(entry_id(e), [entry_id(e)])
        if ids[0] != entry_id(e):
            return None, f"{entry_id(e)} carries an enumeration but is a continuation"
        try:
            seps.update(separators(ids, by_id, e["enumeration"]))
        except SystemExit as err:
            return None, str(err)
    out = worded_entries(entries, seps, grouped, paper_counts)
    # A printed asterisk ("13 * Who is...", No 329) is the preamble's mark, kept as the clue's first character.
    starred = {(int(r["number"].split(",")[0]), d) for d in ("across", "down") for r in rows[d]
               if (r.get("clue") or "").startswith("*")}
    for e in out:
        if (e["number"], e["direction"]) in starred and not e["clue"]["text"].startswith("*"):
            e["clue"]["text"] = "*" + e["clue"]["text"]
    return {"id": f"cyclops-{num}", "number": num, "series": "cyclops",
            "name": f"Private Eye Cyclops crossword No {num}", "setter": "Cyclops",
            "date": None, "dimensions": {"cols": len(grid[0]), "rows": len(grid)},
            "entries": out, **({"gridFromScan": True} if image and not misfits else {})}, None


def file(numbers=None, dry_run=False, daily=False):
    """File what the captures print. `daily` (the daily job): only numbers
    nothing has tried yet (not in refused.json), newest first, stopping at the
    unit's soft deadline (tools/budget.py) with the rest due next run; a
    parser fix is carried in by a by-hand run over refused.json's numbers."""
    from fetch_puzzle import puzzle_path
    from puzzle_write import write_puzzle_file
    import budget
    import puzzle_paths
    got = index(numbers)
    filed, why = [], {}
    tried = set(json.loads(REFUSED.read_text())) if daily and REFUSED.exists() else set()
    todo = sorted(numbers or got, reverse=daily)
    for i, num in enumerate(todo):
        if daily and str(num) in tried:
            continue
        if daily and budget.spent(300):
            print(f"  out of time: {len(todo) - i} numbers left for the next run")
            break
        if num not in got or (not numbers and puzzle_paths.find(f"cyclops-{num}")):
            continue
        try:
            puzzle, reason = build(num, got[num])
        # SystemExit too: the shared enumeration code exits on a linked count
        # that overruns its light ("the book counts (7,7,4) = 18 letters, the
        # light is 7 cells"), and one puzzle must never end the batch.
        except (Exception, SystemExit) as e:
            puzzle, reason = None, f"{type(e).__name__}: {e}"
        if puzzle is None:
            why[num] = reason
            print(f"  cyclops-{num}: refused: {reason}")
            continue
        if dry_run:
            print(json.dumps(puzzle)[:400])
        else:
            try:
                write_puzzle_file(puzzle_path("cyclops", num), puzzle, generator=TOOL)
            except Exception as e:
                why[num] = f"write refused: {type(e).__name__}: {e}"
                print(f"  cyclops-{num}: {why[num]}")
                continue
        filed.append(num)
    print(f"filed {len(filed)}: {filed}")
    if not dry_run:
        refused = json.loads(REFUSED.read_text()) if REFUSED.exists() else {}
        for n in filed:
            refused.pop(str(n), None)
        refused.update({str(n): r for n, r in why.items()})
        REFUSED.write_text(json.dumps(refused, indent=1, sort_keys=True) + "\n")
        if not numbers:  # a by-number run read only its own captures
            save_summary(got)
    return filed, why


# ---------- coverage (tools/coverage.py) ----------

REFUSED = DIR / "refused.json"
# The numbers below the Eye's own .puz downloads (No 300) and the gaps after it,
# checked 2026-10-13 against every Wayback capture of xword.htm, noframe/ and
# frames/xword.htm, sections.php?section_link=crossword[&issue=N], download/*.puz
# and images/grid*.gif up to 2013, and against fifteensquared (Dec 2006 on).
LOST_CAUSES = {
    "no-capture": "the Wayback Machine holds no capture of the Eye's crossword page "
                  "or .puz while it was current, and no blog posted it: only a print "
                  "copy (or the Eye's paid archive) files it",
    "answers-only": "a capture holds only the solution printed in the next issue, "
                    "not the clues: only a print copy files it",
    "scan-not-read": "archive.org holds the issue's scan (private-eye-magazine-<issue>) "
                     "and its OCR text is not fetched or filed yet: "
                     "privateeye_wayback.py fetch-ia, then file",
    "scan-unparsed": "the issue's archive.org OCR text is fetched and read_capture finds "
                     "no whole clue list in it (2026-10-14, 133 of 276 scans: the early "
                     "issues' two clue columns run together, the first clues set above the "
                     "ACROSS heading, clues or headings lost in the grid's OCR junk): "
                     "the page through the shared OCR pipeline, with its layout, files it",
    "not-read": "a capture prints its clues and no filing run has tried it: "
                "privateeye_wayback.py file N",
    "refused": "a capture prints its clues and the filer refused it "
               "(privateeye_wayback/refused.json says why; for a scan, mostly a grid "
               "that does not rebuild from clues the OCR lost or merged: the page "
               "through the shared OCR pipeline files it)",
}
LOST_FIRST, LOST_LAST = 1, 459
# Numbers 1-459 unfiled on 2026-10-13 whose issue archive.org has no
# private-eye-magazine-<issue> item for (it has 846-1252 bar these, then 1258).
IA_ABSENT = {69, 108, 155, 187, 189, 195, 433, 459}


def summary_path():
    """What index() found, kept on the SSD (tools/media_manifest.py) so the
    daily coverage run (lost) neither lists DIR nor re-parses its captures:
    {"version", "numbers": {n: ["answers", "clues", "puz"] held}, "ia": [n],
    "refused": [n in refused.json]}."""
    import media_manifest
    return media_manifest.DIR / "privateeye-index.json"


def summary_version():
    import media_manifest
    return media_manifest.source_version("privateeye_wayback.py")


def save_summary(got=None):
    """Write summary_path() from index() (or `got`, its result) and the ia
    scans held. fetch, fetch-ia and file write it; lost reads it."""
    got = index() if got is None else got
    ia = sorted(int(p.name.split("_")[0]) - ISSUE_OFFSET for p in (DIR / "ia").glob("*_djvu.txt"))
    try:
        refused = sorted(json.loads(REFUSED.read_text()))
    except FileNotFoundError:
        refused = []
    s = {"version": summary_version(), "ia": ia, "refused": refused,
         "numbers": {str(n): sorted(k for k in ("answers", "clues", "puz") if h.get(k)) for n, h in got.items()}}
    p = summary_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps(s, sort_keys=True))
    tmp.replace(p)
    return s


def summary():
    """summary_path()'s summary; written afresh (index() once) only when it is
    missing or this file changed since (a parser change reads every capture
    again once, not each run)."""
    try:
        s = json.loads(summary_path().read_text())
    except (OSError, ValueError):
        s = None
    if not s or s.get("version") != summary_version():
        s = _summary_indexed()
    return s


def _summary_indexed():
    """summary() taken off the disk: index() and the ia listing, saved."""
    return save_summary() if DIR.exists() else {"numbers": {}, "ia": [], "refused": []}


def lost():
    """{number: LOST_CAUSES key} for every Cyclops 1-459 this source could speak to.
    Filed numbers are the ledger's to skip. Off summary(): no listing of DIR."""
    s = summary()
    got = {int(n): dict.fromkeys(held, True) for n, held in s["numbers"].items()}
    ia, refused = set(s["ia"]), set(s.get("refused", ()))
    out = {}
    for n in range(LOST_FIRST, LOST_LAST + 1):
        h = got.get(n, {})
        if h.get("clues") or h.get("puz"):
            out[n] = "refused" if str(n) in refused else "not-read"
        elif n not in IA_ABSENT and n not in ia:
            out[n] = "scan-not-read"
        elif n in ia:
            out[n] = "scan-unparsed"
        elif h.get("answers"):
            out[n] = "answers-only"
        else:
            out[n] = "no-capture"
    return out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["fetch", "fetch-ia", "index", "file", "read-scans"])
    ap.add_argument("numbers", nargs="*", type=int)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--daily", action="store_true", help="file: only numbers not yet tried, to the unit deadline")
    args = ap.parse_args(argv)
    if args.cmd == "fetch":
        fetch()
    elif args.cmd == "fetch-ia":
        fetch_ia(args.numbers)
    elif args.cmd == "read-scans":
        for n, reason in sorted(read_scans(args.numbers).items()):
            print(f"cyclops-{n}: not read: {reason}")
    elif args.cmd == "file":
        file(args.numbers, args.dry_run, args.daily)
    else:
        for n, h in sorted(index().items()):
            print(n, "clues" if h.get("clues") else "-", "answers" if h.get("answers") else "-",
                  "puz" if h.get("puz") else "-")


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    main(sys.argv[1:])
