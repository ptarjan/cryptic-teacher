"""trove_solution_ocr.framings() kept by its picture: speed only, no reading changes.

A solution grid's read runs framings(gray, grid) (the largest ink straightened by 41 shears of the
picture, the rules and two lattices: 2-4 s of CPU) on the same picture again and again: crop_blocks
asks it to choose between the stretched and the raw crop, read_framed asks it of the chosen one, and
solved() reads the whole grid anew for every window's clue enumerations (the kept reading is named by
them), five times in a page's read (Sunday Times 1948-07-04: 20 calls on 4 pictures, ~75 of 213 s).
framings() is pure: its answer is made of the picture's pixels and the grid's size alone. So the last
few answers are kept by the picture's bytes and shape; a caller gets its own copy of each array and
the picture it passed itself where the answer holds that picture (aligned_framings tells the framing
that is the image from the ruled patch by `is`).

A sizing, like ocr_parallel: no module a scan or solution key reaches imports this one, it rebinds
trove_solution_ocr.framings in a queue unit's process (edition_queue), so no key moves."""
import collections
import copy
import hashlib
import json

#: Answers kept (a picture is ~1 MB: gray, its ruled patch).
KEEP = 6

_KEPT = collections.OrderedDict()


def memoised(framings, kept=None):
    """`framings` with its answers kept by (the picture's bytes, shape and dtype, the grid)."""
    kept = _KEPT if kept is None else kept

    def memoed(gray, grid):
        try:
            key = (gray.shape, str(gray.dtype), hashlib.sha1(gray.tobytes()).digest(), json.dumps(list(grid)))
        except (AttributeError, TypeError, ValueError):
            return framings(gray, grid)
        got = kept.get(key)
        if got is None:
            out = framings(gray, grid)
            got = kept[key] = ([x[0] is gray for x in out],
                               [(copy.deepcopy(g), copy.deepcopy(ys), copy.deepcopy(xs)) for g, ys, xs in out])
            while len(kept) > KEEP:
                try:
                    kept.popitem(last=False)
                except KeyError:  # another thread emptied it
                    break
            # What the first caller gets is the original answer itself, as unmemoised.
            return out
        try:
            kept.move_to_end(key)
        except KeyError:  # evicted by another thread: the answer in hand stands
            pass
        same, items = got
        return [(gray if s else copy.deepcopy(g), copy.deepcopy(ys), copy.deepcopy(xs)) for s, (g, ys, xs) in zip(same, items)]
    memoed.__doc__ = framings.__doc__
    memoed.memoed_framings = True
    return memoed


#: read_lattice answers kept (each a few KB of small dicts).
KEEP_LATTICES = 16

_LATTICES = collections.OrderedDict()


def memoised_lattice(read_lattice, kept=None):
    """`read_lattice` with its answers kept by every input it reads: the picture's bytes, shape and dtype, the rules' values,
    the grid and the block agreement given. read_lattice reads the cells' letters off those alone (the recogniser's words are
    kept by pixels already, the classifier and word lists are fixed), and takes no enumeration: solved() reads the same
    grid for each window's enumerations, and read_framed fits those only after the lattices are read. A caller gets a copy."""
    kept = _LATTICES if kept is None else kept

    def memoed(gray, ys, xs, grid, blocks=None):
        try:
            import numpy as np
            key = (gray.shape, str(gray.dtype), hashlib.sha1(gray.tobytes()).digest(), repr(np.asarray(ys).tolist()),
                   repr(np.asarray(xs).tolist()), json.dumps(list(grid)), repr(blocks))
        except (AttributeError, TypeError, ValueError):
            return read_lattice(gray, ys, xs, grid, blocks)
        got = kept.get(key)
        if got is None:
            out = read_lattice(gray, ys, xs, grid, blocks)
            kept[key] = copy.deepcopy(out)
            while len(kept) > KEEP_LATTICES:
                try:
                    kept.popitem(last=False)
                except KeyError:
                    break
            return out
        try:
            kept.move_to_end(key)
        except KeyError:
            pass
        return copy.deepcopy(got)
    memoed.__doc__ = read_lattice.__doc__
    memoed.memoed_lattice = True
    return memoed


#: opened() answers kept: each as large as the picture it opened (a solution crop's 0/1 plane, ~1-3 MB).
KEEP_OPENED = 8

_OPENED = collections.OrderedDict()


def memoised_opened(opened, kept=None):
    """`opened` (trove_solution_ocr's morphological opening: a function of the 0/1 plane and the square's side alone) with its
    answers kept by the plane's bytes, shape and dtype and the side. Every cell_paper call opens the whole crop and was most of what
    a grid's blocks cost (22 of 319 stack samples of live reads, all inside opened): block_agreement asks it of the same picture
    once per framing in crop_blocks, again in read_framed and blocks_sure, and again for each window's enumerations (solved), and
    the framings of one picture mostly share a side. A caller gets a copy, and the first caller's own array is not the kept one."""
    kept = _OPENED if kept is None else kept

    def memoed(a, k):
        try:
            import numpy as np
            key = (a.shape, str(a.dtype), hashlib.sha1(np.ascontiguousarray(a).tobytes()).digest(), int(k))
        except (AttributeError, TypeError, ValueError):
            return opened(a, k)
        got = kept.get(key)
        if got is None:
            out = opened(a, k)
            kept[key] = out.copy()
            while len(kept) > KEEP_OPENED:
                try:
                    kept.popitem(last=False)
                except KeyError:
                    break
            return out
        try:
            kept.move_to_end(key)
        except KeyError:
            pass
        return got.copy()
    memoed.__doc__ = opened.__doc__
    memoed.memoed_opened = True
    return memoed


def install():
    """Rebind trove_solution_ocr.framings, read_lattice and opened (every caller, solution_cells and the filers too, looks them up
    by those names)."""
    import trove_solution_ocr
    if not getattr(trove_solution_ocr.opened, "memoed_opened", False):
        trove_solution_ocr.opened = memoised_opened(trove_solution_ocr.opened)
    if not getattr(trove_solution_ocr.framings, "memoed_framings", False):
        trove_solution_ocr.framings = memoised(trove_solution_ocr.framings)
    if not getattr(trove_solution_ocr.read_lattice, "memoed_lattice", False):
        trove_solution_ocr.read_lattice = memoised_lattice(trove_solution_ocr.read_lattice)
