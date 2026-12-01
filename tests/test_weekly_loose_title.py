"""WEEKLY_LOOSE_TITLE: the Sunday Telegraph's run bounds (weekly_fits) and the registered reason, which leaves Telegraph rows to tele_loose_title."""
import datetime
import os, sys
os.environ.setdefault("HOME", "/tmp")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa

day = datetime.date(1990, 6, 10)
held = {100: datetime.date(1990, 6, 3), 102: datetime.date(1990, 6, 17)}
assert fa.weekly_fits(fa.GALE_SUNDAY_TELEGRAPH, 101, day, held)
assert not fa.weekly_fits(fa.GALE_SUNDAY_TELEGRAPH, 105, day, held)
assert fa.weekly_fits(fa.GALE_SUNDAY_TELEGRAPH, 105, day, {})
assert fa.weekly_loose_stale({"scan": {"item": "GaleTelegraph1970UKEnglish"}}) is False
import fix_reasons
reason = fix_reasons.registered()["20261209_2359_weekly_loose_title"]
tele = {"edition": "GaleTelegraph1970UKEnglish/1970-01-07", "inputs": "x",
        "scan": {"item": "GaleTelegraph1970UKEnglish", "wholeUntitled": True}}
assert not reason.due(tele)
print("ok")
