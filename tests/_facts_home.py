"""A scratch HOME that shares what tools/code_reach.py and tools/code_facts.py keep of the tools/ files.

Each answer there is kept by the bytes of the files it was made from, so it can only save time: a scratch HOME without
them parses ~200 modules again in every process that asks for a code identity, and one with a copy of them makes the
same missing ones again in each of a sliced script's eight processes. So the folder itself is shared, not copied.
"""
import os

UNDER = os.path.join(".cache", "cryptic-teacher", "code_reach")


def seed(home):
    """Make the scratch HOME at `home` keep its code facts where this HOME does."""
    held, link = os.path.join(os.path.expanduser("~"), UNDER), os.path.join(home, UNDER)
    os.makedirs(held, exist_ok=True)
    os.makedirs(os.path.dirname(link), exist_ok=True)
    os.symlink(held, link)
