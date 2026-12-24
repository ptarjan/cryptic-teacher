#!/usr/bin/env python3
"""Cut the clue columns of the held unfiled 1950s Telegraph pages into pictures a reader types by eye, in lists.

A page is cut by where the filer's own cached line boxes (CROPS/rapid/<date>_<number>.*.json) place the lines the held copy
(CROPS/unfiled/<id>.json) holds: two columns, from the ACROSS heading to the rule of the grid under them. The pictures
carry no OCR text. tools/file_held_copies.py --typed files what comes back.

    CT_DOWNLOADS=<the local copy of the scans> python3 tools/eye_clues.py --work DIR [--per-list 15] [--lists N]     # DIR/lists/cN.txt, DIR/lists/cN/<id>.png

Lists are written as they fill, in order of how likely a page is to file whole (fewest blank lights of the held copy), so
readers can start on c0 while the rest are cut. A page whose last column runs into the scan's edge, or with no usable
boxes, goes to DIR/apart.tsv instead. A rerun keeps the lists written and goes on. No filer, no OCR reader is loaded.
"""
import argparse
import fcntl
import json
import os
import re
import sys
import types
from pathlib import Path

import downloads
import file_held_copies as held_copies

CROPS = Path(os.path.expanduser("~/.cache/archive_org_crops"))
ROOT = Path(__file__).resolve().parent.parent
EDITIONS = re.compile(r"GaleTelegraph195\dUKEnglish/")


def squeeze(text):
    return re.sub(r"[\W_]+", "", str(text).lower())


def cached_lines(date, number):
    """[(x0, y0, x1, y1, text)] of every cached reading of the page, in page pixels."""
    out = []
    for path in sorted((CROPS / "rapid").glob(f"{date}_{number}.*.json")):
        try:
            cached = json.loads(path.read_text())
            windows = [cached, *(cached.get("more") or ())]
        except (OSError, ValueError, AttributeError):
            continue
        for window in windows:
            out += [(*w[:4], str(w[4])) for w in window.get("words") or () if len(w) >= 5]
    return out


def anchors_of(lines, texts):
    """The cached lines that are a held clue's words."""
    held = [s for s in map(squeeze, texts) if len(s) >= 8]
    whole = "|".join(held)
    out = []
    for line in lines:
        s = squeeze(line[4])
        if line[2] - line[0] > 700:  # a row joined across the columns places neither
            continue
        if len(s) >= 12 and s[2:14] in whole or 8 <= len(s) < 12 and s in whole:
            out.append(line)
    return out


def largest_block(boxes, dx=300, dy=220):
    """The largest set of boxes each within dx, dy of another: a stray match elsewhere on the page is left out."""
    left, best = sorted(boxes, key=lambda b: b[1]), []
    while left:
        group, edge = [left.pop()], 0
        while edge < len(group):
            a = group[edge]
            near = [b for b in left if b[0] - a[2] < dx and a[0] - b[2] < dx and b[1] - a[3] < dy and a[1] - b[3] < dy]
            for b in near:
                left.remove(b)
            group += near
            edge += 1
        if len(group) > len(best):
            best = group
    return best


def column_left(xs, low, share):
    """The leftmost x from `low` that `share` of all line starts stand within 60 px right of."""
    xs = sorted(xs)
    for x in xs:
        if x >= low and sum(x <= y <= x + 60 for y in xs) >= max(3, share * len(xs)):
            return x
    return None


def windows_of(date, number):
    """The boxes of the page's cached reading windows."""
    out = []
    for path in sorted((CROPS / "rapid").glob(f"{date}_{number}.*.json")):
        try:
            cached = json.loads(path.read_text())
            out += [w["box"] for w in (cached, *(cached.get("more") or ())) if w.get("box")]
        except (OSError, ValueError, AttributeError, KeyError):
            continue
    return out


def rule_above(gray, first, top_line):
    """The y of the first printed rule over `top_line`, within 1,100 px: a row holding 350 dark px in a run (gaps of a
    few px bridged, a scanned rule is broken); None when there is none."""
    import numpy as np
    high = max(0, top_line - 1100)
    left = max(0, first - 20)
    dark = np.asarray(gray.crop((left, high, min(gray.width, left + 950), top_line - 30))) < 140
    for y in range(len(dark) - 1, -1, -1):
        xs = np.flatnonzero(dark[y])
        if len(xs) < 250:
            continue
        runs = np.split(xs, np.flatnonzero(np.diff(xs) > 4) + 1)
        if max(r[-1] - r[0] for r in runs) >= 350:
            return high + y
    return None


def grid_top(windows, first, foot_line):
    """The grid's top as the filer found it: the foot of its narrowest cached window over the grid, which starts at the
    clues' left edge and ends where the grid begins; None when no window ends under the clues' last line."""
    over = [w for w in windows if 550 <= w[2] - w[0] <= 950 and abs(w[0] - first) < 320
            and foot_line - 40 <= w[3] <= foot_line + 450]
    return int(min(over, key=lambda w: (w[2] - w[0], w[3]))[3]) if over else None


def black_band(gray, start, top, foot):
    """The x of the first black band 12 px or wider right of `start` (the scan's gutter or a neighbour's edge), else the
    page's right edge."""
    import numpy as np
    dark = np.asarray(gray.crop((start, top, gray.width, foot))) < 100
    solid = dark.mean(axis=0) > 0.8
    return start + next((x for x in range(len(solid) - 12) if solid[x:x + 12].all()), len(solid))


def share_of(values, share):
    values = sorted(values)
    return values[int(share * (len(values) - 1))]


def column_boxes(gray, lines, texts, windows):
    """({"cols": [box, box], "cut": px}, None) for a page, or (None, why it has no usable boxes). "cut" is how much
    narrower the last column's print stands than the first's: the scan's edge has taken that much of its line ends."""
    found = largest_block(anchors_of(lines, texts))
    if len(found) < 8:
        return None, f"only {len(found)} cached lines match the held clues"
    xs = [b[0] for b in found]
    first = column_left(xs, 0, 0.07)
    second = first is not None and column_left(xs, first + 350, 0.07)
    if not second or second - first > 650:
        return None, "two columns not found"
    width = second - first
    top_line, foot_line = min(b[1] for b in found), max(b[3] for b in found)
    heads = [l for l in lines if "ACRO" in l[4] and top_line - 900 <= l[1] <= top_line + 10
             and first - 80 <= l[0] <= second + width]  # capitals: "reveals 1 across" is a clue
    if heads:
        top = max(h[1] for h in heads) - 12
    else:  # no heading line cached (the readers' window started under it): the rule printed over the heading
        top = rule_above(gray, int(first), int(top_line))
        if top is None:
            return None, "no ACROSS heading cached and no rule over the clues"
    top = max(0, int(top))
    left = max(0, int(first) - 45)
    rule = grid_top(windows, first, foot_line)
    foot = rule + 12 if rule else int(foot_line) + 130
    foot = min(gray.height, max(foot, int(foot_line) + 8))
    one = [b[2] for b in found if b[0] < second - 100 and b[2] <= second + 40]
    two = [b[2] for b in found if b[0] >= second - 10]
    if not one or not two:
        return None, "a column with no matched lines"
    measure = share_of(one, 0.95) - first  # the first column's printed width
    band = black_band(gray, int(second) + 250, top, foot)
    cut = int(max(measure - (share_of(two, 0.95) - second), measure - (band - second) + 4, 0))
    right = min(max(int(share_of(two, 0.97)), int(second + width)) + 30, band + 14, gray.width)
    return {"cols": [[left, top, int(max(second + 14, share_of(one, 0.97) + 10)), foot],
                     [int(second) - 35, top, int(right), foot]], "cut": cut, "gridRule": bool(rule)}, None


#: A picture is at most this many pixels (a reader's image is scaled down past it) and this long a side.
MOST_PIXELS, MOST_SIDE = 1_150_000, 1560
#: How much narrower (px of the page scan) the last column may stand than the first before the page is left out as run
#: off the scan's edge; a letter is about 12 px.
RUN_OFF = 25


def pictures(gray, cols, stem):
    """Write the page's columns as <stem>.png (side by side), or <stem>_a.png and <stem>_b.png when that would be too
    small to read. Returns [(name, width, height)]."""
    from PIL import Image
    parts = [gray.crop(tuple(c)) for c in cols]
    wide, high = sum(p.width for p in parts) + 12, max(p.height for p in parts)
    scale = min(1.4, (MOST_PIXELS / (wide * high)) ** 0.5, MOST_SIDE / wide, MOST_SIDE / high)
    out = []
    if scale >= 1.15:
        sheet = Image.new("L", (wide, high), 255)
        sheet.paste(parts[0], (0, 0))
        sheet.paste(parts[1], (parts[0].width + 12, 0))
        jobs = [("", sheet, scale)]
    else:
        jobs = [(t, p, min(1.4, (MOST_PIXELS / (p.width * p.height)) ** 0.5, MOST_SIDE / p.height))
                for t, p in zip(("_a", "_b"), parts)]
    for tail, image, s in jobs:
        image = image.resize((int(image.width * s), int(image.height * s)), Image.LANCZOS)
        path = stem.with_name(stem.name + tail + ".png")
        image.save(path)
        out.append((path.name, *image.size))
    return out


def texts_of(copy_):
    return [str((e.get("clue") or {}).get("text") or "") for e in copy_.get("entries") or ()]


def candidates():
    """([(score, id, edition, verdict, hit, copy)] unfiled 1950s Telegraph pages with a held copy and a picture, likeliest
    first; [(id, why)] the rest)."""
    fa = types.SimpleNamespace(CACHE=downloads.ARCHIVE_ORG, LEDGER_NAMES={"gale": downloads.GALE_LEDGER.name})
    found, filed = held_copies.verdicts(fa), held_copies.filed_ids(ROOT)
    dated = {}
    for path in (ROOT / "puzzles" / "telegraph").glob("195*/*.json"):
        try:
            puzzle = json.loads(path.read_text())
            dated[str(puzzle.get("date"))[:10]] = str(puzzle.get("number"))
        except (OSError, ValueError, AttributeError):
            continue
    todo, apart = [], []
    for pid, (edition, verdict, _, hit) in sorted(found.items()):
        if not pid.startswith("telegraph-") or not EDITIONS.match(edition) or pid in filed:
            continue
        leaf = verdict.get("leaf", (hit or {}).get("leaf"))
        picture = downloads.ARCHIVE_ORG / edition / f"leaf_{leaf or 0:04d}.jpg"
        try:
            with open(picture, "rb") as f:
                if leaf is None or os.path.realpath(picture).startswith("/Volumes") or not f.read(16):
                    continue
        except OSError:
            continue  # no picture on this machine (yet)
        try:
            copy_ = json.loads((CROPS / "unfiled" / f"{pid}.json").read_text())
            assert copy_["entries"]
        except (OSError, ValueError, KeyError, AssertionError):
            apart.append((pid, "no held copy"))
            continue
        date = str(copy_.get("date") or "")[:10]
        if date and dated.get(date, str(copy_.get("number"))) != str(copy_.get("number")):
            apart.append((pid, f"its date {date} is filed as telegraph-{dated[date]}"))
            continue
        blank = sum(not t.strip() for t in texts_of(copy_))
        todo.append(((blank, -(verdict.get("agreed") or 0), pid), pid, edition, verdict, picture, copy_))
    todo.sort(key=lambda t: t[0])
    return todo, apart


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--per-list", type=int, default=15)
    ap.add_argument("--lists", type=int, help="stop once this many lists are written")
    args = ap.parse_args(argv)
    if not os.environ.get("CT_DOWNLOADS"):
        ap.error("set CT_DOWNLOADS to this machine's copy of the scans: cutting reads whole pages, too much for the share")
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    out = args.work / "lists"
    out.mkdir(parents=True, exist_ok=True)
    one = open(args.work / "crops.lock", "w")  # one cutter per work folder: two would write the same lists
    try:
        fcntl.flock(one, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print(f"another run is cutting into {args.work}: nothing to do")
        return 0
    record = args.work / "boxes_auto.jsonl"
    done = {r["id"]: r for r in map(json.loads, record.read_text().splitlines())} if record.exists() else {}
    listed = {i for p in out.glob("c*.txt") for i in p.read_text().split()}
    count = len(list(out.glob("c*.txt")))
    todo, apart = candidates()
    print(f"{len(todo)} pages with a held copy and a picture, {len(apart)} apart", flush=True)
    batch = []

    def write_list():
        nonlocal count, batch
        if not batch:
            return
        folder = out / f"c{count}"
        folder.mkdir(exist_ok=True)
        for pid, names in batch:
            for name in names:
                os.replace(args.work / "pic_auto" / name, folder / name)
        (out / f"c{count}.txt").write_text("".join(f"{pid}\n" for pid, _ in batch))
        print(f"list c{count} ready", flush=True)
        count, batch = count + 1, []

    (args.work / "pic_auto").mkdir(exist_ok=True)
    with open(record, "a") as log:
        for _, pid, edition, verdict, picture, copy_ in todo:
            if args.lists is not None and count >= args.lists:
                break
            if pid in listed or done.get(pid, {}).get("why"):
                continue
            row = {"id": pid, "edition": edition, "picture": str(picture)}
            try:
                gray = Image.open(picture).convert("L")
                date = edition.split("/")[-1]
                boxes, why = column_boxes(gray, cached_lines(date, verdict["number"]), texts_of(copy_),
                                          windows_of(date, verdict["number"]))
                if boxes and boxes["cut"] >= RUN_OFF:
                    row.update(boxes)
                    why = f"the last column runs off the scan's edge ({boxes['cut']} px of its lines)"
                if why:
                    row["why"] = why
                else:
                    files = pictures(gray, boxes["cols"], args.work / "pic_auto" / pid)
                    row.update(boxes, files=files)
                    batch.append((pid, [f[0] for f in files]))
            except Exception as e:  # one bad page is a row, not the end of the run
                row["why"] = f"error: {type(e).__name__}: {e}"[:200]
            log.write(json.dumps(row) + "\n")
            log.flush()
            if len(batch) >= args.per_list:
                write_list()
        else:
            write_list()
    rows = {r["id"]: r for r in map(json.loads, record.read_text().splitlines())}
    (args.work / "apart.tsv").write_text("".join(f"{i}\t{w}\n" for i, w in sorted(
        [*apart, *((r["id"], r["why"]) for r in rows.values() if r.get("why"))])))
    print(f"{count} lists; {sum(not r.get('why') for r in rows.values())} usable, "
          f"{sum(bool(r.get('why')) for r in rows.values()) + len(apart)} apart")


if __name__ == "__main__":
    sys.exit(main())
