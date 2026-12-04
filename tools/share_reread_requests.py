#!/usr/bin/env python3
"""Send this machine's scan re-read requests to the shared drive, where the OCR machine reads them.

scan_queue.REQUESTS is kept per machine, so the queue that does the re-reading never saw the ones
made here. Run from prereset_backfill.sh's checkpoint; does nothing within an hour of the last update.

The shared file is updated in place and never created or replaced: a new file would belong to this
machine's share account, which the OCR machine cannot read. It only ever grows (its reader keeps the
last list it had when the file is shorter), so a shorter local list is refused.

  share_reread_requests.py [--force]
"""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

MIN_INTERVAL_S = 3600


def share(local, shared):
    """Make `shared` hold `local`'s complete lines; returns the bytes added."""
    data = local.read_bytes()
    data = data[:data.rfind(b"\n") + 1]
    with open(shared, "r+b") as f:
        have = f.read()
        if len(data) < len(have):
            raise ValueError(f"{local} is shorter than {shared}: {len(data)} < {len(have)} bytes")
        if data == have:
            return 0
        if data.startswith(have):
            f.write(data[len(have):])
        else:
            f.seek(0)
            f.write(data)
    return len(data) - len(have)


def main(argv):
    import downloads
    import scan_queue
    shared = downloads.ARCHIVE_ORG / scan_queue.REQUESTS.name
    try:
        if "--force" not in argv and time.time() - shared.stat().st_mtime < MIN_INTERVAL_S:
            return 0
        added = share(scan_queue.REQUESTS, shared)
    except (OSError, ValueError) as e:
        print(f"share_reread_requests: {e}", file=sys.stderr)
        return 1
    print(f"share_reread_requests: {added} bytes added")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
