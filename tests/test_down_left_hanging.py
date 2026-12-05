"""gale_listener.down_left: a DOWN list whose lines hang left of their clue numbers (a Jumbo's) is cut at the column's
own left edge, not at the numbers, so the hanging lines are not dropped as titles over both columns."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import gale_listener as gl

ACROSS = (14, 64, 174, 105, "ACROSS")
DOWN = (909, 62, 1035, 101, "DOWN")


def page(hang):
    """ACROSS words down the left; DOWN rows, each a numbered line then a line starting `hang` left of the numbers."""
    words = [ACROSS, DOWN]
    for i in range(5):
        y = 114 + 100 * i
        words += [(65, y, 661, y + 40, "Chairman who works padding"), (14, y + 50, 227, y + 90, "around?")]
        words += [(928, y, 941, y + 30, str(i + 1)), (981, y, 1500, y + 35, "Member of community")]
        words += [(928 - hang, y + 50, 1217, y + 85, "upsetting auntie")]
    return words


def main():
    words = page(62)
    cut = gl.down_left(words, ACROSS, DOWN)
    assert cut is not None and cut < 928 - 62, cut  # left of the hanging lines, not at the numbers
    flat = page(0)
    assert gl.down_left(flat, ACROSS, DOWN) >= 900, gl.down_left(flat, ACROSS, DOWN)  # no hang: at the numbers as before
    print("ok")


if __name__ == "__main__":
    main()
