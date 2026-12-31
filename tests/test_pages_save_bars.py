"""pages.yml saves the 1.5GB social-card cache only after a run that drew enough cards.

The upload holds the build slot (~80s) and a store missing a few cards costs
the next run a few seconds of drawing, so the bar is the number of cards the
run drew, which is exactly what the restored store lacked.
"""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")


def make_og_outputs():
    """What `tools/make_og.sh --all` writes to GITHUB_OUTPUT when tools/og_list.py lists two cards to draw and drops three of the
    five held: the script itself in a scratch tree, its Python tools and Chrome stubbed."""
    with tempfile.TemporaryDirectory() as tmp:
        tree, bin_ = pathlib.Path(tmp, "tree"), pathlib.Path(tmp, "bin")
        for folder in (tree / "tools", tree / "og", bin_):
            folder.mkdir(parents=True)
        shutil.copy(ROOT / "tools" / "make_og.sh", tree / "tools")
        (tree / "tools" / "og_card.html").write_text("card")
        for n in range(5):
            (tree / "og" / f"held-{n}.png").write_text("png")
        (bin_ / "python3").write_text(f"""#!/bin/sh
case "$1" in */og_list.py) rm {tree}/og/held-0.png {tree}/og/held-1.png {tree}/og/held-2.png; echo a-1; echo a-2 ;; esac
""")
        (bin_ / "chrome").write_text("""#!/bin/sh
for a; do case "$a" in --screenshot=*) echo png > "${a#--screenshot=}" ;; esac; done
""")
        for f in bin_.iterdir():
            f.chmod(0o755)
        out = pathlib.Path(tmp, "output")
        subprocess.run(["bash", str(tree / "tools" / "make_og.sh"), "--all"], check=True, capture_output=True, timeout=60,
                       env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "CHROME": str(bin_ / "chrome"),
                            "GITHUB_OUTPUT": str(out)})
        assert (tree / "og" / "a-1.png").exists() and (tree / "og" / "a-2.png").exists()
        return dict(line.split("=", 1) for line in out.read_text().splitlines())


def test_the_draw_step_reports_how_many_cards_it_drew():
    assert re.search(r"- name: Draw the social cards\n\s+id: cards_drawn\n", PAGES)
    assert make_og_outputs() == {"drawn": "2", "pruned": "3"}


def test_one_deploy_draws_few_page_cards():
    step = re.search(r"- name: Draw the page cards\n\s+id: page_cards\n(.*?)- name:", PAGES, re.S).group(1)
    assert int(re.search(r'PAGE_OG_LIMIT: "(\d+)"', step).group(1)) <= 200   # ~0.5s a card, four at a time


def test_lost_cards_are_taken_back_before_any_is_drawn_and_never_stop_a_deploy():
    step = re.search(r"- name: Take lost cards back from the last site\n(.*?)- name:", PAGES, re.S).group(1)
    assert "id: cards_back\n" in step and "continue-on-error: true\n" in step
    assert int(re.search(r"timeout-minutes: (\d+)", step).group(1)) <= 10
    assert (PAGES.index("wait restore cards") < PAGES.index("tools/cards_back.py") < PAGES.index("make_og.sh --all"))


def test_no_cache_path_globs_the_puzzle_folder():
    # puzzles/ holds ~140k entries; a glob over it blew the cache action's stack (tools/cache_tar.sh)
    for line in re.findall(r"(?:CB_PATH:|path:)\s*(.*)", PAGES):
        assert not re.search(r"puzzles/.*\*", line), line


def test_the_heads_are_saved_with_the_cards_and_under_their_key():
    cut = lambda name: PAGES[PAGES.index(f"- name: {name}\n"):].split("- name:")[1]
    heads, cards = cut("Keep the heads of the social cards"), cut("Save the social cards")
    of = lambda what, step: re.search(what + r": (.+)\n", step).group(1)
    assert of("if", heads) == of("if", cards)
    assert of("CB_KEY", heads) == "og-heads-" + of("CB_KEY", cards)


def test_the_cards_save_is_gated_on_the_drawn_count():
    step = PAGES[PAGES.index("- name: Save the social cards"):]
    cond = re.search(r"if: \$\{\{ (.*?) \}\}", step).group(1)
    assert cond == ("fromJSON(steps.cards_drawn.outputs.drawn || '0') >= 25"
                    " || fromJSON(steps.cards_drawn.outputs.pruned || '0') >= 500"
                    " || fromJSON(steps.page_cards.outputs.drawn || '0') >= 25"
                    " || fromJSON(steps.cards_back.outputs.restored || '0') >= 25")


def test_the_bar_is_small_enough_that_a_skipped_save_costs_little():
    bar = int(re.search(r"drawn \|\| '0'\) >= (\d+)", PAGES).group(1))
    assert 1 <= bar <= 40   # ~1s a card


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
