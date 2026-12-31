#!/usr/bin/env python3
"""Look for the setter's printed instructions of the puzzles held for them.

    python3 tools/find_preambles.py --index puzzles/index.json   # every puzzle the planner holds for one
    python3 tools/find_preambles.py ID [ID ...]                  # these puzzles
    python3 tools/find_preambles.py --file ID N                  # file candidate N of ID, as it is printed

A puzzle marked `awaitsPreamble` gets no hints until its preamble is filed. This reads what is free: the
blog posts that write the puzzle up (fifteensquared, bigdave44) and their readers' comments, off the blog
caches, asking the site only for comments not cached yet (fetch_fifteensquared.fetch_comments, paced and
stored). For a puzzle read from a newspaper at archive.org it saves the page's picture to PAGES: the note
stands between the grid and ACROSS, and is copied into tools/data/preambles.json by hand.

It lists candidates and files none by itself. A blogger's paraphrase reads much like the setter's words
("we were told that six pairs of clues had no definition"), so a person picks: `quoted` is a passage in
quotation marks straight after a word naming the instructions, `labelled` one the writer sets out as them
("The instructions are: ..."). What follows a label can run on into the writer's own words: check the end.
--file copies the candidate's own text into preambles.json with its source, and file_preambles.py puts it
on the puzzle. tools/await_preamble.py runs this on each puzzle as it marks it.

Looked for and not there (2026-12-25): the Guardian's article pages for Genius 1-138 print no instructions,
in text or in the grid's picture; solvers say several FT PDFs since 2018 left out what only its app showed.
"""
import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path

import blog_post
import blog_store
import fetch_fifteensquared as fsq
import fetch_wp_blog
import file_preambles
import guardian_notes
import http_fetch
import post_index
import puzzle_paths
from blog_facts import rendered
from puzzle_io import read_puzzle_file

PAGES = Path("~/.cryptic-teacher/preamble-pages").expanduser()
#: archive.org is asked with no name of ours in the request.
PLAIN_UA = "Mozilla/5.0"

#: The word a post's title uses for a series, beside the puzzle's number.
TITLE_WORD = {"ftcryptic": "financial time", "genius": "genius", "independent": "independent",
              "cryptic": "guardian", "azed": "azed"}
NAMED = r"(?:pre-?amble|(?:special )?instructions?|rubric)"
#: Between the name and the wording: "The preamble to this puzzle states", "rubric was,", "The instructions are :".
SAYS = r"[^.“”\"‘\n]{0,60}?(?:\b(?:states?|stated|says?|said|reads?(?: as follows)?|was|were|is|are|told us(?: that)?|tells us(?: that)?|it said)|:)\s*[,:–-]*\s*"
QUOTED = re.compile(rf"(?i)\b{NAMED}\b(?:{SAYS}|\s*[:,–-]*\s*)(?:“([^”]+)”|\"([^\"]+)\"|‘((?:[^’]|’(?=\w))+)’)")
LABELLED = re.compile(rf"(?im)\b{NAMED}\b(?:[^.“”\"\n]{{0,60}}?\b(?:read as follows|is|are|says?))?(?: \([^)\n]*\))?(?: (?:is|are))?\s*:\s*([^“\"‘\s][^\n]+|\n[^\n]+)")
#: A wording short of this says nothing an instruction says ("the preamble: see below").
WORDS = 5


def candidates_in(text):
    """[(kind, wording)] of the passages of `text` its writer gives as the printed instructions."""
    out = []
    for kind, pattern in (("quoted", QUOTED), ("labelled", LABELLED)):
        for m in pattern.finditer(text):
            words = " ".join(next(g for g in m.groups() if g).split())
            if (len(words.split()) >= WORDS and guardian_notes.TELLS.search(words)
                    and all(words not in w for _, w in out)):
                out.append((kind, words))
    return out


def post_links(pid, titles=None):
    """The fifteensquared posts whose title names this puzzle: {post id: link}."""
    series, number = pid.rsplit("-", 1)
    word = TITLE_WORD.get(series)
    if not word or not number.isdigit():
        return {}
    grouped = f"{int(number):,}".replace(",", "[,.]?")
    want = re.compile(rf"(?<![\d,.]){grouped}(?![\d])")
    titles = post_index.entries(fsq.POSTS) if titles is None else titles
    return {i: link for i, (title, link, _slug) in titles.items()
            if word in title.lower() and "quiptic" not in title.lower() and want.search(title)}


def texts(pid):
    """[(where, text)] of the posts about `pid` and the comments under them."""
    joined = blog_store.row_of_id(pid)
    out = []
    links = post_links(pid)
    if joined and joined["blog"] == "bigdave44":
        got = blog_post.cached(pid, joined["blog"], joined["url"])
        if got:
            out.append((joined["url"], blog_post.text(rendered(got[0]["content"]))))
    elif joined:
        links.update({i: joined["url"] for i in post_index.by_link(fsq.POSTS, joined["url"])})
    if links:
        fsq.fetch_comments([int(i) for i in links])
    for i, link in links.items():
        post = fsq.POSTS / f"{i}.json"
        if post.exists():
            out.append((link, blog_post.text(rendered(json.loads(post.read_text(encoding="utf-8"))["content"]))))
        said = fsq.COMMENTS / f"{i}.json"
        for c in json.loads(said.read_text(encoding="utf-8")) if said.exists() else []:
            out.append((f"{link} (a reader's comment)", blog_post.text(rendered(c["content"]))))
    return out


def page_picture(puzzle):
    """The archive.org page `puzzle` was read from, saved once under PAGES, or None."""
    url = (puzzle.get("source") or {}).get("url") or ""
    leaf = re.search(r"/page/(?:n|leaf)(\d+)", url)
    issue = guardian_notes.issue_of(url)
    if not leaf or not issue:
        return None
    path = PAGES / f"{puzzle['id']}.jpg"
    if path.exists():
        return path
    item, name = issue
    meta = http_fetch.polite_get(http_fetch.ARCHIVE_METADATA_URL.format(id=item), parse=json.loads, ua=PLAIN_UA)
    data = http_fetch.polite_bytes(f"https://{meta['server']}/BookReader/BookReaderImages.php?" + urllib.parse.urlencode(
        {"zip": f"{meta['dir']}/{name}_jp2.zip", "file": f"{name}_jp2/{name}_{int(leaf.group(1)):04d}.jp2",
         "id": item, "scale": 1, "rotate": 0}), ua=PLAIN_UA)
    if not data.startswith(b"\xff\xd8"):
        return None
    PAGES.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def look(pid):
    """[(kind, wording, where)] for one puzzle, the quoted ones first."""
    out = []
    for where, text in texts(pid):
        out += [(kind, words, where) for kind, words in candidates_in(text) if all(words != w for _, w, _ in out)]
    return sorted(out, key=lambda c: c[0] != "quoted")


def say(pid, found, out=None):
    for n, (kind, words, where) in enumerate(found, 1):
        print(f"{pid} {n} {kind}: {words}\n    {where}", file=out or sys.stdout)


def held_ids(index):
    """The unhinted puzzles the planner leaves out for a missing preamble (prereset_plan.backlog)."""
    import prereset_plan
    return [r["id"] for r in prereset_plan.index_rows(index) if r.get("awaitsPreamble") and not r["annotated"]]


def file_candidate(pid, n):
    kind, words, where = look(pid)[n - 1]
    rows = json.loads(file_preambles.DATA.read_text(encoding="utf-8"))
    rows[pid] = {"preamble": words, "source": f"{where} ({kind})"}
    file_preambles.DATA.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return file_preambles.main([pid])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--index", help="look for every puzzle this index holds for its preamble")
    ap.add_argument("--file", nargs=2, metavar=("ID", "N"), help="file this candidate")
    args = ap.parse_args(argv)
    if args.file:
        return file_candidate(args.file[0], int(args.file[1]))
    ids = args.ids or (held_ids(args.index) if args.index else [])
    if not ids:
        ap.error("name puzzles, or an --index")
    none = []
    for pid in ids:
        found = look(pid)
        say(pid, found)
        path = puzzle_paths.find(pid)
        try:
            picture = page_picture(read_puzzle_file(path)) if path and not found else None
        except (OSError, ValueError, http_fetch.http.client.HTTPException) as error:
            picture = None
            print(f"{pid}: its archive.org page was not read ({error})", file=sys.stderr)
        if picture:
            print(f"{pid}: read the note over ACROSS on {picture}")
        elif not found:
            none.append(pid)
    print(f"nothing found for {len(none)}: {' '.join(none)}")
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
