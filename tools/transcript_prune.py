#!/usr/bin/env python3
"""Delete the job trees' session transcripts older than KEEP_DAYS.

    python3 tools/transcript_prune.py [--days D] [--dry-run]

The burn and the daily units write one Claude Code transcript a session under
$CLAUDE_CONFIG_DIR/projects/<the job tree's path>/: 2-3 GB a day, 17 GB on a
full-width day, nearly all of it page-scan images the CLI stores three times.
Run daily by the checks unit (tools/daily_update.sh).

What reads them, and how far back:
  a resumed run (tools/claude_session.sh)                        1 day
  burn_review.py, burn_waste.py                                  1 day
  annotate_audit.py (48h against the 48h before), its ledger     4 days
  prereset_plan.py's bridge mean, household's usage meter        7 days
  puzzle_worker.sh's salvage records (a session id to look up)  14 days
  household's log-audit/tokenspend.py (this week against last)  14 days
  turn_cost.py                   35 days, from its own cache of each session
So KEEP_DAYS is 14.

Only the project folders of trees under the job worktree root
(tools/nightly_worktree.sh) are touched: never a person's or a room's
sessions, never a memory/ folder, and nothing written within KEEP_DAYS.
"""
import argparse
import os
import re
import sys
import time
from pathlib import Path

import tree_sweep
from turn_cost import CLAUDE_DIR

KEEP_DAYS = 14


def job_projects(projects, root):
    """The CLI's project folders of sessions run in a tree under `root`: the
    CLI names one for its cwd, every character but a letter or digit a dash."""
    prefix = re.sub(r"[^A-Za-z0-9]", "-", str(root)) + "-"
    try:
        return sorted(Path(e.path) for e in os.scandir(projects)
                      if e.name.startswith(prefix) and e.is_dir(follow_symlinks=False))
    except FileNotFoundError:
        return []


def prune(folder, cut, dry=False):
    """Delete the regular files under `folder` last written before `cut`, and the
    folders that leaves empty. memory/ and symlinks are left. (files, bytes)."""
    n = size = 0
    with os.scandir(folder) as entries:
        for e in list(entries):
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name == "memory":
                        continue
                    got = prune(e.path, cut, dry)
                    n, size = n + got[0], size + got[1]
                    if got[0] and not dry and not os.listdir(e.path):
                        os.rmdir(e.path)
                elif e.is_file(follow_symlinks=False):
                    st = e.stat(follow_symlinks=False)
                    if st.st_mtime >= cut:
                        continue
                    if not dry:
                        os.unlink(e.path)
                    n, size = n + 1, size + st.st_blocks * 512
            except FileNotFoundError:
                continue  # gone while we looked (the CLI's own cleanup)
    return n, size


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=float, default=KEEP_DAYS)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    cut = time.time() - a.days * 86400
    files = size = 0
    for folder in job_projects(CLAUDE_DIR / "projects", tree_sweep.worktree_root()):
        n, b = prune(folder, cut, a.dry_run)
        files, size = files + n, size + b
    print(f"transcript prune: {'would remove' if a.dry_run else 'removed'} {files} file(s), "
          f"{size / 1e9:.1f} GB, older than {a.days:g} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
