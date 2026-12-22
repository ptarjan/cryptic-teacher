#!/usr/bin/env python3
"""Every drawn social card cut to its PNG header, in one small tar for CI's built-pages job.

    python3 tools/card_heads.py .card-heads.tar     # from og/, which it cuts down in place
    python3 tools/card_heads.py --keep OUT.tar      # from og/, left as it is (the deploy's: cache_tar.sh pack heads)

The page build asks of a puzzle's card only whether it is there (build_seo_pages.page_key), and
tests/test_og_tags.js only its width and height, which are bytes 16-23. The cards themselves are
2.2 GB: unpacked beside the index they filled the runner's memory, the files the index was reading
fell out of it, and one lookup of the row store took 77 s, not 0.3 (run 50907419423).

The deploy makes the heads beside the cards it saves. The test run makes them itself, from the cards, only
when it finds a set without them: fetching the 2.2 GB took 15 to 216 s of a run's verdict.

Fails on a card that is no PNG of 1200x630, so the real files are held to it here as well.
Without --keep, only for a throwaway checkout: og/ is left holding headers, not pictures.
"""
import os
import struct
import subprocess
import sys
import tempfile

HEAD = 24  # the signature, IHDR's length and name, then the width and the height
SIZE = (1200, 630)


def cut(folder):
    """(cards cut, [what is wrong with one]) of every PNG under `folder`."""
    n, wrong = 0, []
    for where, _, names in os.walk(folder):
        for name in names:
            if not name.endswith(".png"):
                continue
            path = os.path.join(where, name)
            with open(path, "r+b") as f:
                head = f.read(HEAD)
                f.truncate(HEAD)
            n += 1
            if head[:8] != b"\x89PNG\r\n\x1a\n" or len(head) < HEAD:
                wrong.append(f"{path} is not a PNG")
            elif struct.unpack(">II", head[16:24]) != SIZE:
                wrong.append(f"{path} is {'x'.join(map(str, struct.unpack('>II', head[16:24])))}, not 1200x630")
    return n, wrong


def heads_of(folder, into):
    """A copy of `folder` under `into` holding each card's first HEAD bytes, and any other file whole."""
    for where, _, names in os.walk(folder):
        dest = os.path.join(into, where)
        os.makedirs(dest, exist_ok=True)
        for name in names:
            with open(os.path.join(where, name), "rb") as f, open(os.path.join(dest, name), "wb") as g:
                g.write(f.read(HEAD) if name.endswith(".png") else f.read())


def pack(out, root="."):
    n, wrong = cut(os.path.join(root, "og"))
    for line in wrong[:40]:
        print(f"FAIL: {line}")
    if wrong or not n:
        sys.exit(f"card_heads: {len(wrong)} bad card(s) of {n}")
    subprocess.run(["tar", "--zstd", "-cf", out, "-C", root, "og"], check=True)
    print(f"card_heads: {n} cards, {os.path.getsize(out) / 1e6:.1f} MB")


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--keep":
        with tempfile.TemporaryDirectory() as root:
            heads_of("og", root)
            pack(os.path.abspath(args[1]), root)
    elif len(args) == 1 and os.environ.get("CI"):
        pack(args[0])
    else:
        sys.exit("usage: card_heads.py --keep OUT.tar, or in CI only (it cuts og/ down in place) card_heads.py OUT.tar")


if __name__ == "__main__":
    main()
