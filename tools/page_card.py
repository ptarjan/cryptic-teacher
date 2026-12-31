#!/usr/bin/env python3
"""The social card of every generated page that is not a puzzle.

A puzzle page unfurls as a clue out of that puzzle (make_og_card.py). Every
other page gets a card of its own title and description, drawn from
tools/og_page_card.html, so what a share previews is the page being shared.
build_seo_pages.head() gives one to any page that does not pass an image, so a
new page has a card without anyone remembering to make one.

The pages are generated before their cards can be drawn, since the cards are
drawn from what the pages say. So the ?v= stamp on a card's URL is a hash of
the HTML it is a screenshot of (as make_og_card.card_key is), rather than of the
PNG, and head() can write it before the PNG exists. build_seo_pages.py records
every card it linked in og/page/cards.json; make_og.sh --pages then draws the
ones missing or out of date, and stage_site.py fails the deploy if a page still
links a card that is not there.

One run draws at most LIMIT of them. The rest keep the picture they have, and a
page with none yet gets a copy of the site card (og.png), which is on record as
a stand-in and so is drawn first by the next run. Without the limit the deploy
of 2026-12-31 14:17 drew all 1,619, one at a time, for 17 minutes: GitHub had
evicted the cache that holds them.

  python3 tools/page_card.py --stale [LIMIT]       # slugs whose card needs drawing, those with no picture first
  python3 tools/page_card.py --out-dir D <slug>... # each card's HTML as D/<slug>.html, to screenshot
  python3 tools/page_card.py --record <slug>...    # note those cards as drawn
  python3 tools/page_card.py --stand-in            # the site card for every page that still has none
  python3 tools/page_card.py --prune               # delete cards no page links
"""
import hashlib
import functools
import html
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BASE = "https://cryptic.paultarjan.com"
TEMPLATE = REPO / "tools" / "og_page_card.html"
DIR = REPO / "og" / "page"
SPEC = DIR / "cards.json"
MANIFEST = DIR / ".manifest.json"
SITE_CARD = REPO / "og.png"
#: What the manifest says of a page whose picture is a copy of the site card. No version is spelled so.
STAND_IN = "stand-in"
WIDTH, HEIGHT = 1200, 630


def slug(canonical):
    """og/page/<slug>.png for a page's canonical URL: its path, dashed."""
    path = canonical.removeprefix(BASE).strip("/")
    return path.replace("/", "-") or "home"


def spec(canonical, title, description):
    """Everything a card is drawn from, plus the version that names it."""
    s = {"url": canonical, "title": title, "description": description}
    return {**s, "v": hashlib.sha256(render(s).encode("utf-8")).hexdigest()[:8]}


@functools.cache
def _template():
    return TEMPLATE.read_text(encoding="utf-8")


def rel(canonical):
    return f"og/page/{slug(canonical)}.png"


def alt(title, description):
    return f'A Cryptic Teacher card reading "{title}", above the line "{description}"'


def render(s):
    """The card's HTML. The title's size steps down with its length, so a long
    one takes a smaller face rather than a clamped fourth line."""
    n = len(s["title"])
    size = "" if n <= 40 else "long" if n <= 70 else "small"
    text = _template()
    for slot, value in (("SIZE", size), ("TITLE", html.escape(s["title"])),
                        ("DESCRIPTION", html.escape(s["description"])),
                        ("URL", html.escape(s["url"].removeprefix("https://")))):
        marker = f"<!--{slot}-->"
        if marker not in text:
            raise SystemExit(f"og_page_card.html is missing its {marker} slot")
        text = text.replace(marker, value)
    return text


def write_spec(cards):
    """cards: {slug: spec}, every page card the build just linked."""
    DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(cards, indent=1, sort_keys=True, ensure_ascii=False)
    if not SPEC.exists() or SPEC.read_text(encoding="utf-8") != text:
        SPEC.write_text(text, encoding="utf-8")


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _cards():
    cards = _load(SPEC)
    if not cards:
        raise SystemExit(f"{SPEC.relative_to(REPO)} is missing or empty: run "
                         "python3 tools/build_seo_pages.py first, which writes it")
    return cards


def _note(have):
    MANIFEST.write_text(json.dumps(have, indent=1, sort_keys=True), encoding="utf-8")


def stale(limit=None):
    """The first `limit` slugs to draw: the pages with no picture of their own, then those whose picture is out of date."""
    have = _load(MANIFEST)
    bare, old = [], []
    for k, s in sorted(_cards().items()):
        if not (DIR / f"{k}.png").exists() or have.get(k) == STAND_IN:
            bare.append(k)
        elif have.get(k) != s["v"]:
            old.append(k)
    return (bare + old)[:limit]


def record(slugs):
    cards, have = _cards(), _load(MANIFEST)
    have.update((k, cards[k]["v"]) for k in slugs)
    _note(have)


def stand_in():
    """Give every linked card that has no picture the site card, and put it on record as one still to draw."""
    have = _load(MANIFEST)
    bare = [k for k in sorted(_cards()) if not (DIR / f"{k}.png").exists()]
    for k in bare:
        shutil.copyfile(SITE_CARD, DIR / f"{k}.png")
        have[k] = STAND_IN
    if bare:
        _note(have)
    return len(bare)


def prune():
    cards, have = _cards(), _load(MANIFEST)
    for png in DIR.glob("*.png"):
        if png.stem not in cards:
            png.unlink()
            have.pop(png.stem, None)
            print(f"removed og/page/{png.name}")
    if MANIFEST.exists():
        _note(have)


def main():
    args = sys.argv[1:]
    if args[:1] == ["--stale"] and len(args) <= 2:
        print("\n".join(stale(int(args[1]) if args[1:] else None)))
    elif args == ["--prune"]:
        prune()
    elif args == ["--stand-in"]:
        n, left = stand_in(), len(stale())
        print(f"page_card: {left} page card(s) left for later deploys; {n} page(s) given the site card meanwhile")
    elif len(args) > 1 and args[0] == "--record":
        record(args[1:])
    elif len(args) > 2 and args[0] == "--out-dir":
        cards = _cards()
        for k in args[2:]:
            if k not in cards:
                raise SystemExit(f"no page links og/page/{k}.png")
            Path(args[1], f"{k}.html").write_text(render(cards[k]), encoding="utf-8")
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
