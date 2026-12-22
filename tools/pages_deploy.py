#!/usr/bin/env python3
"""Deploy an uploaded github-pages artifact to GitHub Pages, starting over when it stalls.

    pages_deploy.py ARTIFACT_ID TRIES

What actions/deploy-pages does, up to TRIES times, with the clock on the sync.
GitHub unpacks the site (50-100s), then syncs it, and it is the sync
(syncing_files) that stalls. So an attempt is given SYNC_LIMIT in the sync and
then cancelled, where the action's one timeout for both phases waits it all out.

SYNC_LIMIT must stay well above a slow sync that works, which grows with the
site: at 4.95 GB 90% took 67s or less (2026-11-29); at 7.7 GB most take 62-113s,
but on 2026-12-22 three deploys running took 146, 156 and 207s. A limit of 110s
cut all eight attempts of each, and they took 40-57 minutes to go live.

Exit 0 only when GitHub says a deployment succeeded, else 1. Run in a workflow
step of a job with pages: write, id-token: write and the github-pages
environment; needs GH_TOKEN. Every attempt is named after the commit: GitHub
refuses another name.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

SYNC_LIMIT = 240    # seconds in syncing_files
LIMIT = 420         # seconds in all
POLL = 6
SUCCEEDED = "succeed"
FAILED = {"deployment_failed", "deployment_perms_error", "deployment_content_failed",
          "deployment_cancelled", "deployment_lost"}


def call(url, token, body=None, method=None):
    req = urllib.request.Request(
        url, data=None if body is None else json.dumps(body).encode(), method=method,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": "cryptic-teacher-deploy"})
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read()
    return json.loads(text) if text.strip() else {}


def follow(status, clock=time.monotonic, sleep=time.sleep, say=print):
    """Poll status() until the deployment ends: True when it succeeded, False
    when it failed or ran out of time. A status that cannot be read is asked
    for again."""
    started, syncing, last = clock(), None, None
    while True:
        try:
            now = status()
        except (OSError, ValueError) as err:
            now = f"unreadable ({err})"
        at = clock()
        if now != last:
            say(f"{at - started:.0f}s: {now}", flush=True)
            last = now
        if now == SUCCEEDED:
            return True
        if now in FAILED:
            return False
        if now == "syncing_files" and syncing is None:
            syncing = at
        if at - started > LIMIT or (syncing is not None and at - syncing > SYNC_LIMIT):
            say(f"{at - started:.0f}s: giving up", flush=True)
            return False
        sleep(POLL)


def attempt(base, token, artifact):
    """One deployment, followed to its end and cancelled if that was not success."""
    env = os.environ
    oidc = call(env["ACTIONS_ID_TOKEN_REQUEST_URL"], env["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])["value"]
    made = call(base, token, {"artifact_id": int(artifact), "pages_build_version": env["GITHUB_SHA"],
                              "oidc_token": oidc})
    one = f"{base}/{made.get('id') or env['GITHUB_SHA']}"
    if follow(lambda: call(one, token).get("status")):
        return True
    call(f"{one}/cancel", token, {}, "POST")
    return False


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    env = os.environ
    base = f"{env.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{env['GITHUB_REPOSITORY']}/pages/deployments"
    for n in range(1, int(argv[2]) + 1):
        print(f"attempt {n} of {argv[2]}", flush=True)
        try:
            if attempt(base, env["GH_TOKEN"], argv[1]):
                return 0
        except urllib.error.HTTPError as err:
            print(f"GitHub refused: HTTP {err.code} {err.read()[:500].decode(errors='replace')}", flush=True)
        except OSError as err:
            print(f"GitHub could not be reached: {err}", flush=True)
        time.sleep(POLL)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
