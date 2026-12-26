#!/usr/bin/env python3
"""Print how much of a Claude quota window is spent, as a percent.

The annotation step is the only expensive thing this repo does: three headless
`claude -p` runs a night, each 10-25 minutes of inference. That is fine when the
week is young and a waste of the account when it isn't — a crossword backlog is
never worth being rate-limited for real work. daily_update.sh gates on this.

The one window that matters is the account's seven-day quota. Checked before
the run: if the week is already half gone, tonight's puzzles can wait for the
reset.

Where the numbers come from: the same place the CLI's /usage screen gets them,
`GET /api/oauth/usage` with the subscription's OAuth access token. The token
lives in the *login* keychain on a Mac, which is why the timed jobs cannot be
scheduled with cron there — cron runs outside the GUI login session and cannot
unlock it. In the bridge container there is no keychain and the credential is a
file under CLAUDE_CONFIG_DIR, which is why they are cron lines here.

The keychain item is keyed by CLAUDE_CONFIG_DIR, exactly as the CLI keys it:
"Claude Code-credentials-<first 8 of sha256(configdir)>". The legacy
un-suffixed name is tried second: a file-based /login can blank an entry to an
empty accessToken. An empty token is a hard error here rather than a request
nobody authorised, and the gate fails closed; see gate() and daily_update.sh.

Nothing here refreshes that token — only the CLI does, when it runs. The access
token lives about eight hours, so on a quiet machine every read after it lapses
gets HTTP 401. 401 is not an
account problem and not throttling; it means "nobody has run claude lately". The
job that matters most, the pre-reset backfill, would hit that at 3am on reset
night and skip the one hour it exists for, so every successful read is cached to
.usage_cache.json and a failed read falls back to it. `resets_at` is an absolute
timestamp, which is exactly what makes it safe to cache: a stamp still in the
future is as true today as it was this morning. A percentage isn't, so a cached
one is only honoured for six hours as a *number* and says so on stderr — but it
never stops being a lower bound, because usage inside a window only goes up, and
gate() spends that fact where usage_pct() has to give up.

There is a second, free source of the same number: the bridge samples it every
five minutes into /data/usage-history.csv, stamped with the window it belongs
to, needing no credential and making no request. Every fallback here reads the
newer of that and the cache, per field. It is a container path — where it is
absent this works from the cache alone.

We report the worst window in the requested group, not just the headline one.
The API returns an all-models weekly limit alongside per-model scoped ones
(Fable has its own), and hitting a scoped limit stops annotation just as dead as
hitting the overall one, so the max is the honest answer to "how close are we?".

Usage:
  python3 tools/weekly_usage.py                    # weekly, prints e.g. "68"
  python3 tools/weekly_usage.py --resets-in        # hours left, e.g. "116.9"
  python3 tools/weekly_usage.py --gate 50          # "spend" / "skip" / "unknown"
                                       # exits 2, printing why, if it can't tell
"""

import datetime
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
# The old shape's field name, per group, for when `limits` isn't in the payload.
LEGACY_FIELD = {"weekly": "seven_day"}
# How long the window lasts. Not a fitted constant standing in for a queryable
# fact — it is the window's definition, and the API's own field name says it
# ("seven_day"). Used only to roll a reset stamp forward when the
# API has turned the window over without re-stamping it, and only ever to
# conclude "not now"; see resets_in_hours().
WINDOW_LENGTH_HOURS = {"weekly": 7 * 24.0}
CACHE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ".usage_cache.json")
# How stale a cached percentage may be before it is a guess rather than a fact.
PCT_MAX_AGE_HOURS = 6
# The bridge samples this same number every five minutes and appends it here as
# `ts,kind,pct,resets_at`, whether or not anything in this repo runs. It needs
# no credential and makes no request, which is exactly why the gate reads it: a
# throttled or lapsed HTTP read is when a reading is wanted most. The kind
# column carries the API's own window names, so LEGACY_FIELD maps to it too.
SAMPLE_CSV_PATH = os.environ.get("USAGE_HISTORY_CSV", "/data/usage-history.csv")

READ_ERRORS = (OSError, urllib.error.URLError, ValueError, KeyError, IndexError,
               RuntimeError, subprocess.SubprocessError)

class QuotaUnreadable(RuntimeError):
    """The only credential available cannot be read for quota.

    Raised — via _payload(), _live_usage_pct() or _live_resets_at() — only
    when every keychain entry was unusable AND the fallback setup token that
    stood in for them carries no percentage or reset timestamp to read. That
    is not the same fact as "logged out": the CLI itself authenticates fine
    with that token, so a caller that treats "cannot read the quota" as
    "logged out, skip the work" is wrong twice over — once about the account,
    and once about what happens next, since the CLI enforces the real limit
    on its own regardless of what this script can see. gate() is the only
    place this is caught for anything other than a bound made from a stale
    cache; see there for what "cannot see it" is allowed to mean.
    """


def _fallback_token():
    """A setup token from CLAUDE_CODE_OAUTH_TOKEN, or "".

    An exported variable is the only place a setup token is read from; there
    is no file to fall back to, because household deletes one appearing in its
    state dir (it would outrank the CLI's own store at the next boot).
    A token carries no whitespace, so stripping it is also the emptiness test.
    """
    return os.environ.get("CLAUDE_CODE_OAUTH_TOKEN", "").strip()


def _now():
    return datetime.datetime.now(datetime.timezone.utc)


def _cache_read():
    try:
        with open(CACHE_PATH) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _cache_write(key, value):
    """Remember one reading. Never fatal: a read-only checkout still works."""
    data = _cache_read()
    data[key] = {"value": value, "at": _now().isoformat()}
    try:
        tmp = CACHE_PATH + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
        os.replace(tmp, CACHE_PATH)
    except OSError as exc:
        print(f"note: cannot write {CACHE_PATH}: {exc}", file=sys.stderr)


def _sampled_reading(group):
    """The newest sampled reading for `group`, or None if there is no sampler.

    Read from the end: the file holds a week of five-minute rows and only the
    last one is a reading of now.
    """
    kind = LEGACY_FIELD.get(group)
    try:
        with open(SAMPLE_CSV_PATH) as fh:
            rows = fh.readlines()
    except OSError:
        return None
    for line in reversed(rows):
        parts = line.strip().split(",")
        if len(parts) != 4 or parts[1] != kind:
            continue
        try:
            at, pct, resets = int(parts[0]), float(parts[2]), float(parts[3])
        except ValueError:
            continue
        stamp = lambda t: datetime.datetime.fromtimestamp(
            t, datetime.timezone.utc).isoformat()
        return {"value": pct, "at": stamp(at), "resets_at": stamp(resets),
                "stamped_at": stamp(at)}
    return None


def _fallback_reading(group):
    """The best reading available without a request, or None.

    Two places say where the window last stood: this script's own cache, written
    whenever a live read succeeds here, and the sampler's file, written every
    five minutes regardless. They are the same number from the same API, so the
    only question is which is newer, and it is almost always the sampler's.

    Every row is stamped with the window it belongs to, which is what lets a
    reading be used as a floor: see gate().
    """
    cache = _cache_read()
    pct, resets = cache.get(f"{group}.percent"), cache.get(f"{group}.resets_at")
    cached = (pct or resets) and {
        "value": float(pct["value"]) if pct else None,
        "at": pct["at"] if pct else None,
        "resets_at": resets["value"] if resets else None,
        "stamped_at": resets["at"] if resets else None}
    readings = [r for r in (cached, _sampled_reading(group)) if r]
    if not readings:
        return None
    # Per field, with each field judged by when THAT field was read. The cache
    # writes the percentage and the reset stamp at different moments, so a cache
    # holding a minute-old percentage next to a week-old reset stamp would
    # otherwise carry the dead stamp in on the live number's timestamp.
    def newest(field, when):
        return max((r for r in readings if r[field] is not None), default=None,
                   key=lambda r: datetime.datetime.fromisoformat(r[when]))
    valued, stamped = newest("value", "at"), newest("resets_at", "stamped_at")
    if not valued and not stamped:
        return None
    return {"value": valued["value"] if valued else None,
            "at": valued["at"] if valued else stamped["stamped_at"],
            "resets_at": stamped["resets_at"] if stamped else None}


def keychain_services():
    """The credential item names to try, best first.

    The CLI suffixes the service with a hash of its config directory, so a
    machine that has logged in under an explicit CLAUDE_CONFIG_DIR has BOTH
    names present and only one of them holds a live token.
    """
    config_dir = os.environ.get("CLAUDE_CONFIG_DIR") or \
        os.path.expanduser("~/.claude")
    suffix = hashlib.sha256(config_dir.encode()).hexdigest()[:8]
    return [f"Claude Code-credentials-{suffix}", "Claude Code-credentials"]


def _keychain_lookup(service):
    """One keychain entry's token and expiry, or (None, None, why-not).

    Split out of access_token() so a blank-keychain scenario — the exact
    failure this file exists to survive — can be simulated in a test without
    shelling out to `security` or touching a real login.
    """
    try:
        raw = subprocess.run(
            ["security", "find-generic-password", "-s", service, "-w"],
            capture_output=True, text=True, timeout=20,
        )
    except FileNotFoundError:
        # No `security` binary means no keychain to read, which is a reason
        # this lookup failed and not a reason the whole chain should stop.
        # Raising here would skip every remaining credential source.
        return None, None, f"{service}: no keychain on this platform"
    if raw.returncode != 0:
        return None, None, f"{service}: {raw.stderr.strip() or 'not found'}"
    blob = json.loads(raw.stdout)["claudeAiOauth"]
    if not blob.get("accessToken"):
        return None, None, f"{service}: empty accessToken (stale /login)"
    expires = blob.get("expiresAt")
    expires_dt = (datetime.datetime.fromtimestamp(expires / 1000,
                                                   datetime.timezone.utc)
                  if expires else None)
    return blob["accessToken"], expires_dt, None


def _credentials_file_lookup():
    """The CLI's own credential store, or (None, None, why-not).

    Same shape and same contents as a keychain entry — this is where the CLI
    writes an OAuth login on a platform with no keychain — so it yields a real
    expiry and a real usage percentage, unlike the setup token below it.
    """
    config_dir = os.environ.get("CLAUDE_CONFIG_DIR") or \
        os.path.expanduser("~/.claude")
    path = os.path.join(config_dir, ".credentials.json")
    try:
        with open(path) as fh:
            blob = json.load(fh)["claudeAiOauth"]
    except (OSError, ValueError, KeyError) as exc:
        return None, None, f"{path}: {exc}"
    if not blob.get("accessToken"):
        return None, None, f"{path}: empty accessToken (stale /login)"
    expires = blob.get("expiresAt")
    expires_dt = (datetime.datetime.fromtimestamp(expires / 1000,
                                                   datetime.timezone.utc)
                  if expires else None)
    return blob["accessToken"], expires_dt, None


def access_token():
    """The live token, when it lapses (None if unknown), and whether it came
    from the keychain rather than the fallback setup token — the third value
    callers need to decide what an unreadable quota should mean; see
    QuotaUnreadable and gate().
    """
    problems = []
    for service in keychain_services():
        token, expires, problem = _keychain_lookup(service)
        if problem:
            problems.append(problem)
            continue
        return token, expires, False
    token, expires, problem = _credentials_file_lookup()
    if problem:
        problems.append(problem)
    else:
        return token, expires, False
    fallback = _fallback_token()
    if fallback:
        # A working CLI credential, just not one a keychain reader can see a
        # percentage in. Handed back rather than treated as another kind of
        # failure — see QuotaUnreadable, which is what the caller raises
        # instead of dying here.
        return fallback, None, True
    raise RuntimeError("no usable OAuth token — " + "; ".join(problems))


# A quota read that is merely throttled has not learned anything about the
# quota, and the gate fails closed on an unreadable one — so a 429 is retried,
# honouring Retry-After; the sleeps are
# short and bounded because a handful of these run between puzzles.
RETRY_STATUSES = (429, 500, 502, 503, 504)
RETRY_BACKOFF_SECONDS = (5, 20)
RETRY_AFTER_CAP_SECONDS = 45


def _retry_after(exc, default):
    """How long the server asked us to wait, clamped to something a nightly job
    can afford. Absent or unparseable means the default backoff."""
    try:
        wait = float(exc.headers.get("Retry-After", ""))
    except (AttributeError, TypeError, ValueError):
        return default
    return max(0.0, min(wait, RETRY_AFTER_CAP_SECONDS))


def _fetch(req, attempt):
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp), None
    except urllib.error.HTTPError as exc:
        if exc.code not in RETRY_STATUSES or attempt >= len(RETRY_BACKOFF_SECONDS):
            raise
        return None, _retry_after(exc, RETRY_BACKOFF_SECONDS[attempt])


# A sampled row younger than this IS the live reading: the bridge takes it every
# five minutes from the same endpoint. The endpoint's rate limit is per login,
# so every request made here is one the sampler loses.
SAMPLE_FRESH_SECONDS = 420


def _sampled_payload():
    """The endpoint's answer rebuilt from fresh sampler rows, or None."""
    try:
        with open(SAMPLE_CSV_PATH) as fh:
            rows = fh.readlines()[-20:]
    except OSError:
        return None
    data = {}
    for line in rows:
        parts = line.strip().split(",")
        if len(parts) != 4 or parts[1] not in LEGACY_FIELD.values():
            continue
        try:
            at, pct = int(parts[0]), float(parts[2])
        except ValueError:
            continue
        if time.time() - at > SAMPLE_FRESH_SECONDS:
            continue
        window = {"utilization": pct}
        try:
            window["resets_at"] = datetime.datetime.fromtimestamp(
                float(parts[3]), datetime.timezone.utc).isoformat()
        except ValueError:
            pass
        data[parts[1]] = window
    # The sampler writes only seven_day rows: a fresh weekly row IS the live
    # reading.
    return data if "seven_day" in data else None


def _payload():
    sampled = _sampled_payload()
    if sampled:
        return sampled, False
    token, expires, fallback = access_token()
    req = urllib.request.Request(USAGE_URL, headers={
        "Authorization": f"Bearer {token}",
        "anthropic-beta": "oauth-2025-04-20",
        "Content-Type": "application/json",
    })
    try:
        for attempt in range(len(RETRY_BACKOFF_SECONDS) + 1):
            data, wait = _fetch(req, attempt)
            if wait is None:
                return data, fallback
            print(f"note: quota read throttled, retrying in {wait:.0f}s",
                  file=sys.stderr)
            time.sleep(wait)
    except urllib.error.HTTPError as exc:
        if fallback:
            # A setup token has no expiresAt to blame a 401 on, and there is
            # no /login to suggest — the CLI itself is authenticated fine
            # with this same token. See QuotaUnreadable.
            raise QuotaUnreadable(
                f"quota unreadable with the fallback OAuth token ({exc}); "
                "proceeding — the CLI enforces the real limit on its own"
            ) from exc
        # Say which kind of 401 this is. Nothing here can fix an expired token —
        # the CLI refreshes it as a side effect of running — so "log in again"
        # would be wrong advice, and "you are rate limited" wronger still.
        if exc.code == 401 and expires and expires <= _now():
            raise RuntimeError(
                f"access token expired {expires.astimezone():%H:%M} and only "
                "the claude CLI refreshes it; this reads it. Any claude run "
                "renews it for ~8h") from exc
        raise
    except (urllib.error.URLError, ValueError) as exc:
        if fallback:
            raise QuotaUnreadable(
                f"quota unreadable with the fallback OAuth token ({exc}); "
                "proceeding — the CLI enforces the real limit on its own"
            ) from exc
        raise


def usage_pct(group="weekly"):
    """The live percentage, or a recent cached one if the read fails."""
    try:
        pct = _live_usage_pct(group)
    except READ_ERRORS as exc:
        cached = _fallback_reading(group)
        if not cached or cached["value"] is None:
            raise
        age = (_now() - datetime.datetime.fromisoformat(cached["at"]))
        age_h = age.total_seconds() / 3600.0
        if age_h > PCT_MAX_AGE_HOURS:
            raise RuntimeError(
                f"{exc}; the cached {group} reading is {age_h:.0f}h old, too "
                "stale to gate on") from exc
        print(f"note: {exc}; using the {group} reading from {age_h:.1f}h ago",
              file=sys.stderr)
        return float(cached["value"])
    _cache_write(f"{group}.percent", pct)
    return pct


def _live_usage_pct(group):
    data, fallback = _payload()
    pcts = [lim["percent"] for lim in data.get("limits") or []
            if lim.get("group") == group and lim.get("percent") is not None]
    # Older shape, kept as a fallback so a schema change degrades to the
    # headline number rather than to "no idea".
    legacy = (data.get(LEGACY_FIELD.get(group, "")) or {}).get("utilization")
    if not pcts and legacy is not None:
        pcts = [legacy]
    if not pcts:
        if fallback:
            # The exact shape a setup token's own /usage read takes: it
            # authenticates fine and the response has nothing this script
            # can turn into a percentage. See QuotaUnreadable.
            raise QuotaUnreadable(
                f"no {group} window in a response read with the fallback "
                "OAuth token; proceeding — the CLI enforces the real limit "
                "on its own")
        raise RuntimeError(f"no {group} window in response: {sorted(data)}")
    return max(float(p) for p in pcts)


def gate(limit, group="weekly"):
    """Decide whether a spend is allowed: "spend", "skip", or "unknown".

    The caller's real question is not "what is the percentage" but "am I over the
    line", and those are not equally hard. Usage inside a window only ever goes
    up, so ANY reading taken inside the current window is a lower bound on where
    the window stands now, however old it is. A stale reading is therefore
    decisive in exactly one direction: a cached 75% from ten hours ago proves the
    week is at least 75% today, and if the limit is 50% that is a "skip" with no
    guesswork in it. It proves nothing the other way — a stale 20% may since have
    become 90% — so a low stale reading is "unknown", not "spend".

    That asymmetry is the whole point. usage_pct() refuses a cache older than six
    hours because a percentage rots as a *number*; it does not rot as a *floor*.
    A 10-hour-old 75% already fails a 50% limit, so it must not be thrown away.

    What makes the reading a bound rather than a coincidence is that it belongs
    to the window we are still in, which is why the cached reset stamp is checked
    first. Once the window turns over the counter goes back to zero and yesterday
    says nothing about today.
    """
    try:
        return "skip" if usage_pct(group) > limit else "spend"
    except READ_ERRORS as exc:
        live_error = exc
    # A QuotaUnreadable means a working credential that this script simply
    # cannot read a percentage from — not a logged-out account. Skipping real
    # work over that is the exact bug this file exists to fix, so absent
    # concrete evidence of being over the limit (the cached-floor branches
    # below), the answer is "proceed", never "unknown".
    unreadable_by_design = isinstance(live_error, QuotaUnreadable)
    cached = _fallback_reading(group)
    if not cached or cached["value"] is None or not cached["resets_at"]:
        if unreadable_by_design:
            print(f"{live_error}, and no recent reading to bound it",
                  file=sys.stderr)
            return "spend"
        print(f"cannot read {group} usage and no recent reading to bound it: "
              f"{live_error}", file=sys.stderr)
        return "unknown"
    if datetime.datetime.fromisoformat(cached["resets_at"]) <= _now():
        if unreadable_by_design:
            print(f"{live_error}; the cached reading is from a window that "
                  "has since reset, so it bounds nothing", file=sys.stderr)
            return "spend"
        print(f"cannot read {group} usage; the cached reading is from a window "
              f"that has since reset, so it bounds nothing: {live_error}",
              file=sys.stderr)
        return "unknown"
    age_h = (_now() - datetime.datetime.fromisoformat(cached["at"])
             ).total_seconds() / 3600.0
    floor = float(cached["value"])
    if floor > limit:
        print(f"cannot read {group} usage, but the reading from {age_h:.1f}h ago "
              f"was {floor:.0f}% and usage only rises within a window, so it is "
              f"at least that now — over the {limit}% limit", file=sys.stderr)
        return "skip"
    if unreadable_by_design:
        print(f"{live_error}; the reading from {age_h:.1f}h ago was "
              f"{floor:.0f}%, under the {limit}% limit", file=sys.stderr)
        return "spend"
    print(f"cannot read {group} usage; the reading from {age_h:.1f}h ago was "
          f"{floor:.0f}%, under the {limit}% limit, and a floor cannot show it "
          f"has stayed there: {live_error}", file=sys.stderr)
    return "unknown"


def resets_in_hours(group="weekly"):
    """Hours until the window turns over, and whether that is a fact or a floor.

    Returns `(hours, derived)`. `derived` False means an absolute `resets_at`
    said so, live or cached. True means nobody said so and the number is one
    window length past the last reset we saw — see below.

    The pre-reset backfill bounds its run by this: it stops five minutes short
    of the weekly reset rather than spend the next week's quota. The reset time
    is a fact the API will tell you; do not infer it.

    Cached, and honoured while it is still in the future — an absolute stamp
    does not rot. That is what keeps the backfill from going blind when
    nothing has run claude for hours and the access token has lapsed.

    For a while after a reset the API returns the window with `resets_at:
    null` — turned over, not yet re-stamped — while the cached stamp has just
    expired. So a passed cached stamp is rolled forward by one window length
    instead of thrown away, and flagged as derived. Rolling more than one window
    forward means we have been unable to read for a whole period, which is a
    real outage and still raises.
    """
    try:
        soonest = _live_resets_at(group)
    except READ_ERRORS as exc:
        cached = _fallback_reading(group)
        if not cached or not cached["resets_at"]:
            raise
        soonest = datetime.datetime.fromisoformat(cached["resets_at"])
        if soonest <= _now():
            period = datetime.timedelta(hours=WINDOW_LENGTH_HOURS[group])
            rolled = soonest + period
            if rolled <= _now():
                raise RuntimeError(
                    f"{exc}; the last known {group} reset "
                    f"({soonest.astimezone():%b %d %H:%M}) is more than one "
                    f"window old, so even the next one it implies has passed "
                    "and there is no telling where the window stands") from exc
            print(f"note: {exc}; the last known {group} reset "
                  f"({soonest.astimezone():%b %d %H:%M}) has passed, so the "
                  f"window turned over then and the next is no sooner than "
                  f"{rolled.astimezone():%b %d %H:%M}", file=sys.stderr)
            return (rolled - _now()).total_seconds() / 3600.0, True
        print(f"note: {exc}; using the last known {group} reset "
              f"{soonest.astimezone():%b %d %H:%M}", file=sys.stderr)
    else:
        _cache_write(f"{group}.resets_at", soonest.isoformat())
    return (soonest - _now()).total_seconds() / 3600.0, False


def _live_resets_at(group):
    data, fallback = _payload()
    stamps = [lim["resets_at"] for lim in data.get("limits") or []
              if lim.get("group") == group and lim.get("resets_at")]
    legacy = (data.get(LEGACY_FIELD.get(group, "")) or {}).get("resets_at")
    if not stamps and legacy:
        stamps = [legacy]
    if not stamps:
        if fallback:
            raise QuotaUnreadable(
                f"no {group} resets_at in a response read with the fallback "
                "OAuth token")
        raise RuntimeError(f"no {group} resets_at in response: {sorted(data)}")
    # The soonest one: whichever window turns over first ends the current week
    # for the purpose of "is it worth spending the remainder now".
    return min(datetime.datetime.fromisoformat(s) for s in stamps)


def main():
    group = "weekly"
    if "--group" in sys.argv:
        group = sys.argv[sys.argv.index("--group") + 1]
        if group not in LEGACY_FIELD:
            print(f"unknown group {group!r}; expected one of "
                  f"{', '.join(sorted(LEGACY_FIELD))}", file=sys.stderr)
            return 2
    if "--self-test" in sys.argv:
        test = Path(__file__).resolve().parent.parent / "tests" / "test_weekly_usage.py"
        return subprocess.run([sys.executable, str(test)]).returncode
    if "--gate" in sys.argv:
        # A verdict, not a number, and never an empty string: a caller that has
        # to decide something must be handed a decision or an explicit "I don't
        # know", because "" reads as false in shell and quietly means "go".
        verdict = gate(float(sys.argv[sys.argv.index("--gate") + 1]), group)
        print(verdict)
        return 2 if verdict == "unknown" else 0
    want = "resets" if "--resets-in" in sys.argv else "usage"
    try:
        if want == "resets":
            hours, derived = resets_in_hours(group)
            print(f"{hours:.1f}")
            # Exit 3, not 0: the number is a lower bound inferred from a window
            # that has demonstrably turned over, not a stamp anybody handed us.
            # A caller that spends real quota on the answer has to be able to
            # tell the difference, and stdout is a float either way.
            return 3 if derived else 0
        print(f"{usage_pct(group):.0f}")
    except READ_ERRORS as exc:
        print(f"cannot read {group} {want}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
