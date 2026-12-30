"""grids_apart: a page's grids are sought by a child process, whose words reach the caller's stderr."""
import _path  # puts tools/ on sys.path

import contextlib
import io
import subprocess
import sys
from unittest import mock

import file_gale_listener as fgl
import grids_apart
from _check import detailed_got as check, fails


def searched(code):
    """(what page_grids gives or raises, its stderr) with a child running `code`, stderr no real file."""
    run, words = subprocess.run, io.StringIO()
    with (mock.patch.object(fgl, "cached_grids", side_effect=[None, ["grid"]]),
          mock.patch.object(grids_apart.subprocess, "run", lambda argv, **kw: run([sys.executable, "-c", code], **kw)),
          contextlib.redirect_stderr(words)):
        try:
            return grids_apart.page_grids("page.pdf", "sha", "cache"), words.getvalue()
        except subprocess.CalledProcessError as e:
            return e, words.getvalue()


got, words = searched("import sys; print('out'); print('err', file=sys.stderr)")
check("a captured stderr is no crash", got == ["grid"], got)
check("the child's words are passed on", "out" in words and "err" in words, words)
got, words = searched("raise SystemExit('no such page')")
check("a search that fails raises, its error passed on",
      isinstance(got, subprocess.CalledProcessError) and "no such page" in words, (got, words))

raise SystemExit(1 if fails else 0)
