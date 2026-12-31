"""make_og.sh --pages draws a bounded number of page cards a deploy, and leaves every linked card there.

On 2026-12-31 the cache of cards was gone and one deploy drew all 1,619, one at a time, for 17 minutes. Run here is the
script itself with the real tools/page_card.py, in a scratch tree; Chrome is a stub that writes what it was handed.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import page_card

SLUGS = ["a", "b", "c", "d", "e"]
CHROME = """#!/bin/sh
for a; do case "$a" in --screenshot=*) out="${a#--screenshot=}" ;; file://*) page="${a#file://}" ;; esac; done
[ -z "$CHROME_FAILS" ] || exit 1
cat "$page" > "$out"
"""


class Tree:
    """A checkout holding only what --pages runs, whose pages are SLUGS."""

    def __init__(self, tmp):
        self.root, self.chrome = tmp / "tree", tmp / "chrome"
        (self.root / "tools").mkdir(parents=True)
        for name in ("make_og.sh", "page_card.py", "og_page_card.html"):
            shutil.copy(ROOT / "tools" / name, self.root / "tools")
        (self.root / "tools" / "og_palette.py").write_text("")
        (self.root / "og.png").write_text("the site card")
        self.chrome.write_text(CHROME)
        self.chrome.chmod(0o755)
        self.link({k: k for k in SLUGS})

    def link(self, titles):
        """What build_seo_pages.py leaves: the card of each page, by slug."""
        cards = {k: page_card.spec(f"{page_card.BASE}/{k}/", title, "What it is.") for k, title in titles.items()}
        folder = self.root / "og" / "page"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "cards.json").write_text(json.dumps(cards))

    def deploy(self, limit, **env):
        """One run of --pages; how many cards it says it drew."""
        out = self.root / "output"
        out.write_text("")
        self.last = subprocess.run(["bash", str(self.root / "tools" / "make_og.sh"), "--pages"], capture_output=True, text=True,
                                   timeout=60, env={**os.environ, "CHROME": str(self.chrome), "PAGE_OG_LIMIT": str(limit),
                                                    "GITHUB_OUTPUT": str(out), **env})
        return dict(line.split("=", 1) for line in out.read_text().splitlines()).get("drawn")

    def cards(self):
        """slug -> its picture."""
        return {p.stem: p.read_text() for p in sorted((self.root / "og" / "page").glob("*.png"))}

    def drawn(self):
        """The slugs whose picture is a card of their own."""
        return [k for k, picture in self.cards().items() if picture != "the site card"]


def test_with_no_card_at_all_a_deploy_draws_its_limit_and_the_rest_show_the_site_card(tmp_path):
    t = Tree(tmp_path)
    assert t.deploy(2) == "2" and t.last.returncode == 0, t.last.stderr
    assert t.drawn() == ["a", "b"] and sorted(t.cards()) == SLUGS
    assert "3 page card(s) left" in t.last.stdout


def test_later_deploys_draw_the_stand_ins_and_then_nothing(tmp_path):
    t = Tree(tmp_path)
    assert [t.deploy(2) for _ in range(4)] == ["2", "2", "1", "0"]
    assert t.drawn() == SLUGS


def test_an_outdated_card_is_kept_until_its_turn_which_is_after_the_missing_ones(tmp_path):
    t = Tree(tmp_path)
    t.deploy(9)
    before = t.cards()
    t.link({**{k: "new " + k for k in SLUGS}, "z": "z"})
    assert t.deploy(2) == "2"
    now = t.cards()
    assert "z" in t.drawn() and "new a" in now["a"]
    assert {k: now[k] for k in "bcde"} == {k: before[k] for k in "bcde"}


def test_a_card_that_could_not_be_drawn_stops_the_run_and_is_not_on_record(tmp_path):
    t = Tree(tmp_path)
    t.deploy(2, CHROME_FAILS="1")
    assert t.last.returncode != 0
    assert t.deploy(2) == "2" and t.drawn() == ["a", "b"]


def test_a_card_no_page_links_is_deleted(tmp_path):
    t = Tree(tmp_path)
    t.deploy(9)
    t.link({"a": "a"})
    assert t.deploy(9) == "0" and sorted(t.cards()) == ["a"]


def test_the_version_is_of_the_picture_and_not_of_the_tools_own_code():
    s = page_card.spec(f"{page_card.BASE}/a/", "A", "What it is.")
    assert s["v"] == page_card.spec(f"{page_card.BASE}/a/", "A", "What it is.")["v"]
    assert s["v"] != page_card.spec(f"{page_card.BASE}/a/", "B", "What it is.")["v"]
    import hashlib
    assert s["v"] == hashlib.sha256(page_card.render(s).encode()).hexdigest()[:8]


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
