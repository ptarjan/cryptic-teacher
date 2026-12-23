"""Run a tools/ program as its command line does, the grid searches it makes kept between CI runs (tests/_solved.py).

    python3 tests/_kept_search.py tools/file_trove_puzzles.py --cache ...

For a test that starts the program itself, where it cannot put _solved in the module. Only reconstruct_grid.reconstruct is
kept, by the code it reaches, Python, numpy, the machine and every argument: the program runs whole and what it makes of
the answer is judged as ever. Without CT_SOLVED every search is made.
"""
import runpy
import sys

import _path  # puts tools/ on sys.path
import _solved
import reconstruct_grid

if __name__ == "__main__":
    reconstruct_grid.reconstruct = _solved.keeping(reconstruct_grid, "reconstruct")
    del sys.argv[0]
    runpy.run_path(sys.argv[0], run_name="__main__")
