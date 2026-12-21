"""A scratch HOME that starts with what tools/code_facts.py keeps of each tools/ file.

Those records are keyed by the file's own bytes, so they can only save time: a scratch HOME without them parses ~200
modules again in every process that asks for a code identity.
"""
import os
import shutil

UNDER = os.path.join(".cache", "cryptic-teacher", "code_reach", "files")


def seed(home):
    """Copy this HOME's kept facts, when it has any, into the scratch one at `home`."""
    held = os.path.join(os.path.expanduser("~"), UNDER)
    if os.path.isdir(held):
        shutil.copytree(held, os.path.join(home, UNDER), dirs_exist_ok=True, ignore_dangling_symlinks=True,
                        ignore=shutil.ignore_patterns("*.tmp"))
