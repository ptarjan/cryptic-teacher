"""pages.yml saves the 1.5GB social-card cache only after a run that drew enough cards.

The upload holds the build slot (~80s) and a store missing a few cards costs
the next run a few seconds of drawing, so the bar is the number of cards the
run drew, which is exactly what the restored store lacked.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
MAKE_OG = (ROOT / "tools" / "make_og.sh").read_text(encoding="utf-8")


def test_the_draw_step_reports_how_many_cards_it_drew():
    assert re.search(r"- name: Draw the social cards\n\s+id: cards_drawn\n", PAGES)
    assert 'echo "drawn=$to_draw" >> "$GITHUB_OUTPUT"' in MAKE_OG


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
                    " || fromJSON(steps.cards_drawn.outputs.pruned || '0') >= 500")
    assert 'echo "pruned=$pruned" >> "$GITHUB_OUTPUT"' in MAKE_OG


def test_the_bar_is_small_enough_that_a_skipped_save_costs_little():
    bar = int(re.search(r"drawn \|\| '0'\) >= (\d+)", PAGES).group(1))
    assert 1 <= bar <= 40   # ~1s a card


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
