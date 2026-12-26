#!/usr/bin/env python3
"""The weekly quota gate (tools/weekly_usage.py), with no network or keychain. tools/daily_update.sh runs it at night
through `weekly_usage.py --self-test`, before it trusts a verdict.
"""
import datetime
import io
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request

import _path  # puts tools/ on sys.path
from _check import report, wrong
import weekly_usage as wu


def self_test():
    """Prove the four gate verdicts without touching the network or the keychain.

    A gate is worth exactly what its wrong answers cost, and this one's wrong
    answers are "spend someone's whole week on crosswords". The logic can look
    obviously right in a diff, so the four cases are pinned here and
    daily_update.sh runs them before it trusts a verdict. No fixtures on disk: the point is that the reasoning
    holds, not that a file parses.
    """
    live, read, err = wu._live_usage_pct, wu._cache_read, sys.stderr
    sample = wu._sampled_reading
    now = wu._now()
    hours = datetime.timedelta(hours=1)
    cases = [
        # label, cached %, reading age, reset in, expected verdict
        ("stale reading over the limit is a floor, so it decides",
         75.0, 10 * hours, 96 * hours, "skip"),
        ("stale reading under the limit bounds nothing upward",
         20.0, 10 * hours, 96 * hours, "unknown"),
        ("a reading from a window that has since reset is not a floor",
         75.0, 200 * hours, -1 * hours, "unknown"),
        ("a fresh reading is just a reading",
         75.0, 2 * hours, 96 * hours, "skip"),
    ]
    failures = []
    try:
        def unreachable(_group):
            raise RuntimeError("HTTP Error 429: Too Many Requests")
        wu._live_usage_pct = unreachable
        # These cases are about the cache, so the machine's real sampler file —
        # which outranks it whenever it is fresher — is taken off the table.
        wu._sampled_reading = lambda _group: None
        # The cases deliberately simulate an unreadable quota, and gate()
        # narrates that on stderr; a real alert tells a human to look for the
        # same sentence in .update.log, so swallow it.
        sys.stderr = io.StringIO()
        for label, pct, age, until, want in cases:
            def _mock_cache(p=pct, a=age, u=until):
                return {
                    "weekly.percent": {"value": p, "at": (now - a).isoformat()},
                    "weekly.resets_at": {"value": (now + u).isoformat(),
                                         "at": (now - a).isoformat()}}
            wu._cache_read = _mock_cache
            got = wu.gate(50)
            if wrong(got != want):
                failures.append(f"{label}: got {got!r}, want {want!r}")
    finally:
        wu._live_usage_pct, wu._cache_read, sys.stderr = live, read, err
        wu._sampled_reading = sample
    for f in failures:
        print(f"SELF-TEST FAILED — {f}", file=sys.stderr)


def reset_self_test():
    """Prove what resets_in_hours() does when the API stops naming the reset.

    The three cases below are the three shapes that exist, and the third
    is the one that must raise rather than guess.
    """
    live, read, err = wu._live_resets_at, wu._cache_read, sys.stderr
    sample = wu._sampled_reading
    now = wu._now()
    h = datetime.timedelta(hours=1)
    week = wu.WINDOW_LENGTH_HOURS["weekly"]
    cases = [
        # label, cached stamp relative to now, expected (hours, derived)
        ("a cached stamp still ahead of us is a fact", 96 * h, (96.0, False)),
        ("a stamp that just passed means the window turned over then, and the "
         "next one is a window later", -1 * h, (week - 1, True)),
        ("a stamp more than a window old implies nothing", -(week + 1) * h,
         None),
    ]
    failures = []
    try:
        def unreachable(_group):
            raise RuntimeError("no weekly resets_at in response: ['limits']")
        wu._live_resets_at = unreachable
        wu._sampled_reading = lambda _group: None
        sys.stderr = io.StringIO()
        for label, offset, want in cases:
            def _mock_cache(o=offset):
                return {
                    "weekly.resets_at": {"value": (now + o).isoformat(),
                                         "at": now.isoformat()}}
            wu._cache_read = _mock_cache
            try:
                hours, derived = wu.resets_in_hours()
                got = (round(hours), derived)
            except wu.READ_ERRORS:
                got = None
            if want is not None:
                want = (round(want[0]), want[1])
            if wrong(got != want):
                failures.append(f"{label}: got {got!r}, want {want!r}")
    finally:
        wu._live_resets_at, wu._cache_read, sys.stderr = live, read, err
        wu._sampled_reading = sample
    for f in failures:
        print(f"SELF-TEST FAILED — {f}", file=sys.stderr)


def fallback_self_test():
    """Prove a blank keychain plus a present fallback token decides "proceed".

    Both keychain entries blank, the env var holding a real setup token.
    access_token() must hand that token
    back rather than raise "no usable OAuth token", and gate() must answer
    "spend" for it rather than "unknown" — "cannot see the quota" is not
    "logged out", and a caller that skips real work on that confusion is
    exactly the failure this file exists to prevent. See QuotaUnreadable.
    """
    orig = (wu._keychain_lookup, wu._credentials_file_lookup, wu._fallback_token,
            wu._live_usage_pct, wu._cache_read, wu._sampled_reading)
    err = sys.stderr
    failures = []
    try:
        def _mock_lookup(service):
            return None, None, f"{service}: empty accessToken (stale /login)"
        def _mock_credentials():
            return None, None, "no credentials file"
        def _mock_fallback():
            return "sk-ant-oat01-test-token-not-a-real-secret"
        wu._keychain_lookup = _mock_lookup
        wu._credentials_file_lookup = _mock_credentials
        wu._fallback_token = _mock_fallback
        sys.stderr = io.StringIO()

        token, expires, fallback = wu.access_token()
        if wrong(not (token and fallback and expires is None)):
            failures.append(
                "access_token() with both keychain entries blank and a "
                f"fallback token present: got {(bool(token), expires, fallback)!r}"
                ", want (True, None, True)")

        def unreadable(_group):
            raise wu.QuotaUnreadable("no usage fields on a setup token")
        wu._live_usage_pct = unreadable
        def _mock_cache():
            return {}
        wu._cache_read = _mock_cache
        wu._sampled_reading = lambda _group: None
        got = wu.gate(50)
        if wrong(got != "spend"):
            failures.append(
                "gate() with blank keychain + fallback token + no cache: "
                f"got {got!r}, want 'spend'")
    finally:
        (wu._keychain_lookup, wu._credentials_file_lookup, wu._fallback_token,
         wu._live_usage_pct, wu._cache_read, wu._sampled_reading) = orig
        sys.stderr = err
    for f in failures:
        print(f"SELF-TEST FAILED — {f}", file=sys.stderr)


def credentials_file_self_test():
    """Prove a host with no keychain still reaches its own credential store.

    `security` does not exist off macOS, and its absence must not stop the
    credential chain. The token here must come back
    with its real expiry and fallback=False: it is a full credential, not a
    setup token, and the caller is entitled to a percentage from it.
    """
    orig = wu._keychain_lookup
    tmp = tempfile.mkdtemp()
    prev = os.environ.get("CLAUDE_CONFIG_DIR")
    failures = []
    try:
        def _no_security(service):
            return None, None, f"{service}: no keychain on this platform"
        wu._keychain_lookup = _no_security
        os.environ["CLAUDE_CONFIG_DIR"] = tmp
        expires_ms = int((wu._now().timestamp() + 3600) * 1000)
        with open(os.path.join(tmp, ".credentials.json"), "w") as fh:
            json.dump({"claudeAiOauth": {
                "accessToken": "sk-ant-oat01-test-token-not-a-real-secret",
                "expiresAt": expires_ms}}, fh)

        token, expires, fallback = wu.access_token()
        if wrong(not (token and expires is not None and not fallback)):
            failures.append(
                "access_token() with no keychain and a credentials file: got "
                f"{(bool(token), expires, fallback)!r}, want (True, <a date>, False)")
    finally:
        wu._keychain_lookup = orig
        if prev is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = prev
        shutil.rmtree(tmp, ignore_errors=True)
    for f in failures:
        print(f"SELF-TEST FAILED — {f}", file=sys.stderr)


def retry_self_test():
    """Prove a throttled quota read is retried rather than treated as a verdict.

    A 429 says nothing about the quota, but the gate fails closed on a read it
    cannot make. Both directions are pinned: a 429 that clears is invisible to
    the caller, and a 401 is still fatal on the first try — retrying an
    authentication failure would only spend the same wrong token again.
    """
    real_token, real_sampled, err = wu.access_token, wu._sampled_payload, sys.stderr
    wu.access_token = lambda: ("t", None, False)
    # The cases are about the endpoint, so a fresh sampler row, which
    # answers before it is asked, is taken off the table.
    wu._sampled_payload = lambda: None
    slept, calls = [], []

    def _http(code):
        return urllib.error.HTTPError(wu.USAGE_URL, code, "no", {}, None)

    def run(codes):
        """Answer each request with the next code, or the payload when spent."""
        del calls[:], slept[:]

        def _urlopen(_req, timeout=None):
            calls.append(1)
            if len(calls) <= len(codes):
                raise _http(codes[len(calls) - 1])
            return io.BytesIO(b'{"limits": [{"group": "weekly", '
                              b'"percent": 3}]}')
        real_open, real_sleep = urllib.request.urlopen, time.sleep
        urllib.request.urlopen = _urlopen
        time.sleep = slept.append
        try:
            return wu._payload()[0], None
        except urllib.error.HTTPError as exc:
            return None, exc
        finally:
            urllib.request.urlopen, time.sleep = real_open, real_sleep

    failures = []
    try:
        sys.stderr = io.StringIO()
        data, exc = run([429])
        if wrong(exc or not data or len(calls) != 2 or not slept):
            failures.append("a 429 that clears should be retried and the "
                            f"answer returned, got {exc or data} in "
                            f"{len(calls)} call(s)")
        data, exc = run([429] * 9)
        if wrong(not exc or exc.code != 429):
            failures.append(f"a 429 that never clears should surface, got {data}")
        if wrong(len(calls) != len(wu.RETRY_BACKOFF_SECONDS) + 1):
            failures.append(f"retries should be bounded, made {len(calls)} calls")
        data, exc = run([401])
        if wrong(not exc or exc.code != 401 or len(calls) != 1):
            failures.append("a 401 is a verdict, not a throttle; it should be "
                            f"raised on the first call, made {len(calls)}")
    finally:
        wu.access_token, wu._sampled_payload, sys.stderr = real_token, real_sampled, err
    for f in failures:
        print(f"SELF-TEST FAILED — {f}", file=sys.stderr)


def sampler_self_test():
    """Prove an unreadable API still gets an answer out of the sampler's file.

    The sampler's /data/usage-history.csv rows are stamped with the window
    they belong to. The four cases pin that the file is read, parsed, and subject to exactly
    the same rules as the cache: fresh enough is a number, too old is only a
    floor, a window that has turned over is neither, and whichever source is
    newer wins.
    """
    live, read, path, err = (wu._live_usage_pct, wu._cache_read, wu.SAMPLE_CSV_PATH,
                             sys.stderr)
    resets = wu._live_resets_at
    now, hours = wu._now(), datetime.timedelta(hours=1)
    tmp = tempfile.mkdtemp()
    cases = [
        # label, sampled (%, age, reset in), cached (%, age, reset in), verdict
        ("a fresh sample is read where the cache has gone stale",
         (70.0, 0.02 * hours, 96 * hours), (20.0, 22 * hours, -1 * hours),
         "skip"),
        ("a fresh sample under the limit is a reading, not a floor",
         (20.0, 0.02 * hours, 96 * hours), (75.0, 22 * hours, -1 * hours),
         "spend"),
        ("a sample from a window that has since reset is not a floor either",
         (70.0, 8 * hours, -1 * hours), None, "unknown"),
        ("the newer of the two sources decides",
         (20.0, 5 * hours, 96 * hours), (75.0, 1 * hours, 96 * hours), "skip"),
    ]
    failures = []
    try:
        def unreachable(_group):
            raise RuntimeError("HTTP Error 429: Too Many Requests")
        wu._live_usage_pct = unreachable
        sys.stderr = io.StringIO()
        for i, (label, sampled, cached, want) in enumerate(cases):
            pct, age, until = sampled
            wu.SAMPLE_CSV_PATH = os.path.join(tmp, f"usage-{i}.csv")
            with open(wu.SAMPLE_CSV_PATH, "w") as fh:
                fh.write(f"{int((now - age).timestamp())},seven_day,{pct},"
                         f"{int((now + until).timestamp())}\n")
            if cached:
                c_pct, c_age, c_until = cached
                wu._cache_read = lambda p=c_pct, a=c_age, u=c_until: {
                    "weekly.percent": {"value": p, "at": (now - a).isoformat()},
                    "weekly.resets_at": {"value": (now + u).isoformat(),
                                         "at": (now - a).isoformat()}}
            else:
                wu._cache_read = lambda: {}
            got = wu.gate(50)
            if wrong(got != want):
                failures.append(f"{label}: got {got!r}, want {want!r}")

        # And the reset stamp is chosen by when the STAMP was read, not by when
        # the percentage beside it was. The cache writes the two at different
        # moments, so a minute-old percentage next to a dead stamp from the
        # previous window must not drag that stamp in ahead of a fresh sampled
        # one.
        wu._live_resets_at = unreachable
        wu.SAMPLE_CSV_PATH = os.path.join(tmp, "stamp.csv")
        with open(wu.SAMPLE_CSV_PATH, "w") as fh:
            fh.write(f"{int((now - 5 * hours / 60).timestamp())},seven_day,20.0,"
                     f"{int((now + 96 * hours).timestamp())}\n")
        wu._cache_read = lambda: {
            "weekly.percent": {"value": 20.0, "at": now.isoformat()},
            "weekly.resets_at": {"value": (now - 1 * hours).isoformat(),
                                 "at": (now - 22 * hours).isoformat()}}
        try:
            hours_left, derived = wu.resets_in_hours()
            got = (round(hours_left), derived)
        except wu.READ_ERRORS:
            got = None
        if wrong(got != (96, False)):
            failures.append("a sampled reset stamp beats a stale cached one "
                            f"even under a fresher cached percentage: got {got!r}"
                            ", want (96, False)")
    finally:
        wu._live_usage_pct, wu._cache_read, wu.SAMPLE_CSV_PATH = live, read, path
        wu._live_resets_at = resets
        sys.stderr = err
        shutil.rmtree(tmp, ignore_errors=True)
    for f in failures:
        print(f"SELF-TEST FAILED — {f}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(report("gate", globals()))
