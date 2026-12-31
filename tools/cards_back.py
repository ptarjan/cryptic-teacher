#!/usr/bin/env python3
"""Take the social cards back from the last site that shipped, when the cache that holds them is gone.

    python3 tools/cards_back.py OWNER/REPO      # in the pages build, before the cards are drawn

The cards live in one Actions cache (pages.yml's og-all-<sha>), and GitHub evicts caches once the repository holds more
than 10 GB. On 2026-12-31 it evicted that one between two deploys: the next drew 120 of 13,432 puzzle cards, every
other puzzle's page fell back to the site card, and the addresses of their own cards were 404s. At OG_LIMIT cards a
deploy that lasts a hundred deploys.

Each build also uploads the whole site as the artifact `github-pages`, kept a day. So when og/ holds fewer than ENOUGH
puzzle cards, the og/ pictures of the largest one kept (one built after the loss is smaller) are written where none is on
disk. They are not put on record as current: nothing says what each was drawn from, so make_og_card.stale() has them
drawn again a few a deploy, after the cards that are missing, and they are served until then.

The archive is read as it downloads and no further than og/, whose files sort before puzzles/: ~0.4 of its 7 GB.
Prints what it did; `restored=N` goes to GITHUB_OUTPUT, so that the build saves them. Exits 1 when the cards are
gone and could not be had, which the workflow shows as a warning: the site is right without them. Needs GH_TOKEN.
"""
import json
import os
import re
import struct
import sys
import tarfile
import urllib.request
from pathlib import Path

from card_heads import HEAD, SIZE

REPO = Path(__file__).resolve().parent.parent
#: Fewer puzzle cards on disk than this is a lost cache. There were 13,432 on 2026-12-31, and none is dropped but
#: with its puzzle.
ENOUGH = 10_000
CARD = re.compile(r"\./(og/(?:page/)?[A-Za-z0-9][A-Za-z0-9._-]*\.png)")
#: The tar lists its files in order: one that sorts after this is past the last card.
PAST = "./og0"
API = "https://api.github.com/repos/"


def ask(path):
    """An open response. The token is not sent on to the storage the archive's address redirects to."""
    req = urllib.request.Request(API + path, headers={"Accept": "application/vnd.github+json"})
    req.add_unredirected_header("Authorization", "Bearer " + os.environ["GH_TOKEN"])
    return urllib.request.urlopen(req, timeout=60)


def fullest(artifacts):
    """The largest site kept that a run on this repository's own master built, or None. A pull request's run can
    upload an artifact of any name."""
    ours = [a for a in artifacts if not a["expired"] and a["workflow_run"]["head_branch"] == "master"
            and a["workflow_run"]["head_repository_id"] == a["workflow_run"]["repository_id"]]
    return max(ours, key=lambda a: a["size_in_bytes"], default=None)


def open_tar(zipped):
    """The one file of an artifact's zip, a tar stored as it is, as a tarfile read front to back."""
    sig, _, _, method, *_, name, extra = struct.unpack("<4s5H3I2H", zipped.read(30))
    if sig != b"PK\3\4" or method:
        raise ValueError(f"not a zip of one stored file (signature {sig!r}, method {method})")
    zipped.read(name + extra)
    return tarfile.open(fileobj=zipped, mode="r|")


def take(tar, root):
    """Write every card of `tar` that `root` has no file for; how many."""
    n = 0
    for m in tar:
        if not m.isfile():
            continue
        if m.name > PAST:
            break
        named = CARD.fullmatch(m.name)
        if not named or (root / named[1]).exists():
            continue
        png = tar.extractfile(m).read()
        if png[:8] != b"\x89PNG\r\n\x1a\n" or len(png) < HEAD or struct.unpack(">II", png[16:HEAD]) != SIZE:
            print(f"cards_back: {named[1]} is no card, left out")
            continue
        (root / named[1]).parent.mkdir(parents=True, exist_ok=True)
        part = root / (named[1] + ".part")     # the step has a time limit: no half-written card
        part.write_bytes(png)
        part.replace(root / named[1])
        n += 1
    return n


def main(argv, root=REPO, ask=ask):
    held = sum(1 for _ in (root / "og").glob("*.png"))
    if held >= ENOUGH:
        print(f"cards_back: {held} puzzle cards here")
        return 0
    print(f"::warning title=The social cards were lost::the cache gave {held} puzzle cards; taking them from the last site built")
    with ask(f"{argv[0]}/actions/artifacts?name=github-pages&per_page=100") as r:
        site = fullest(json.load(r)["artifacts"])
    if site is None:
        print("cards_back: no built site is kept")
        return 1
    with ask(f"{argv[0]}/actions/artifacts/{site['id']}/zip") as zipped:
        n = take(open_tar(zipped), root)
    print(f"cards_back: {n} card(s) from the site of {site['workflow_run']['head_sha'][:9]} ({site['created_at']})")
    if n and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"restored={n}\n")
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
