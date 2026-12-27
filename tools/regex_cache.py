"""Compiled regular expressions of module start-up, kept between processes.

Importing annotate_check.py compiles ~590 patterns, apply_annotations.py ~480: a quarter of a CPU second, 45% of
their start-up, the same work in every process (12-24). Python keeps a module's bytecode between runs and not its
patterns. This keeps them: the compiled form of each pattern a module compiles as it loads, by pattern and flags.

    import regex_cache   # before the heavy imports of an entry point the burn starts often

Only a pattern compiled while a module loads is stored (by its own top-level code, or a function that calls), so a
pattern built from a clue never is, and the file stops growing. The key is the whole question (pattern, flags) and the file is named by the Python build and its
regex engine, so an entry is never stale. An entry is stored only when, compiled again from what is stored, it equals
the pattern Python made (re.Pattern's == compares flags and code) and Python gave no warning over it. Anything wrong
(no cache folder, a torn file, a Python that compiles otherwise) means Python compiles, as without this module.
"""
import atexit
import marshal
import os
import re
import sys
from array import array

try:
    import _sre
    from re import _compiler, _parser
    _BUILD = f"{sys.implementation.cache_tag}-{_sre.MAGIC}-{_sre.CODESIZE}-{array('I').itemsize}"
except (ImportError, AttributeError):  # another regex engine: nothing is cached
    _sre = None

#: Past this many patterns (old revisions' among them) the file is written anew with this process's own.
MOST = 4000

_held = {}      # {(pattern, flags): (flags, code, groups, group index, group names)} as the file has it
_used = set()   # the keys this process asked for
_new = {}       # {(pattern, flags): the Pattern Python compiled} not in the file
_plain = None   # re._compiler.compile as Python has it


def path():
    """The file: beside lean_tables' (whose cache_dir() this is, without loading that module and pickle first)."""
    folder = os.environ.get("CT_LEAN_CACHE") or os.path.join(os.path.expanduser("~"), ".cache", "cryptic-lean")
    return os.path.join(folder, f"regex-{_BUILD}.marshal")


def _parts(pattern, flags):
    """What _sre.compile takes for `pattern` past the pattern itself, the code as bytes (re._compiler.compile's own steps)."""
    p = _parser.parse(pattern, flags)
    code = _compiler._code(p, flags)
    names = [None] * p.state.groups
    for k, i in p.state.groupdict.items():
        names[i] = k
    return flags | p.state.flags, array("I", code).tobytes(), p.state.groups - 1, dict(p.state.groupdict), tuple(names)


def _build(pattern, parts):
    flags, code, groups, index, names = parts
    words = array("I")
    words.frombytes(code)
    return _sre.compile(pattern, flags, words.tolist(), groups, index, names)


def _compile(pattern, flags=0):
    """re._compiler.compile, answered from the file when it holds the pattern."""
    key = (pattern, flags) if isinstance(pattern, (str, bytes)) and type(flags) is int else None
    parts = _held.get(key) if key else None
    if parts is not None:
        try:
            out = _build(pattern, parts)
            _used.add(key)
            return out
        except Exception:  # a damaged entry
            del _held[key]
    out = _plain(pattern, flags)
    if key and not flags & re.DEBUG and _loading(sys._getframe(3)):  # past re._compile and re.compile
        _new[key] = out
    return out


def _loading(frame):
    """Whether the code at `frame` runs because a module is loading: the nearest top-level code up the stack is the
    asker itself or an imported module's. The program's own top-level code is what called main(), so a pattern some
    function under it compiles is that run's."""
    if frame.f_code.co_name == "<module>":
        return True
    while frame is not None and frame.f_code.co_name != "<module>":
        frame = frame.f_back
    return frame is not None and frame.f_globals.get("__name__") != "__main__"


def _entry(key, made):
    """The parts to store for `key`, None unless they make `made` again and without a warning."""
    import warnings
    try:
        with warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always")
            parts = _parts(*key)
        return parts if not said and _build(key[0], parts) == made else None
    except Exception:
        return None


def save():
    """Add this process's new patterns to the file (whole, by rename: a reader sees one file or the other)."""
    fresh = {k: e for k, made in _new.items() if (e := _entry(k, made)) is not None}
    _new.clear()
    if not fresh:
        return
    keep = _held if len(_held) + len(fresh) <= MOST else {k: v for k, v in _held.items() if k in _used}
    import json_merge   # here: only a process with something new to keep pays for it
    out = path()
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json_merge.write_atomic(out, marshal.dumps({**keep, **fresh}), sync=False)
    except OSError:
        pass


def install():
    """Answer re.compile from the file from here on, once a process."""
    global _plain
    if _sre is None or _plain is not None:
        return
    try:
        with open(path(), "rb") as f:
            _held.update(marshal.load(f))
    except (OSError, ValueError, EOFError, TypeError):
        _held.clear()
    _plain, _compiler.compile = _compiler.compile, _compile
    atexit.register(save)


install()
