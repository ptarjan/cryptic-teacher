#!/usr/bin/env python3
"""Deploy an uploaded github-pages artifact to GitHub Pages, as a retry.

    pages_deploy.py ARTIFACT_ID VERSION

What actions/deploy-pages does, with two differences it has no setting for:

  - VERSION names the deployment. The action names each after the commit, so a
    retry carries the name of the attempt it just cancelled, and did worse than
    a first attempt made soon after another run's stall (84 of 170 against 46 of
    77, 2026-12-07 to 12-10).
  - The clock that gives up is the sync's. GitHub unpacks the site first
    (60-190s); it is syncing_files that stalls, and one past SYNC_LIMIT is no
    likelier to finish than a fresh attempt.

Exit 0 only when GitHub says the deployment succeeded; otherwise it is
cancelled and the exit is 1. Run in a workflow step of a job with pages: write,
id-token: write and the github-pages environment; needs GH_TOKEN.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

SYNC_LIMIT = 200    # seconds in syncing_files
LIMIT = 480         # seconds in all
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


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    artifact, version = argv[1:]
    env = os.environ
    token = env["GH_TOKEN"]
    base = f"{env.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{env['GITHUB_REPOSITORY']}/pages/deployments"
    # A refused VERSION is asked for again under the commit, the name the action uses.
    made = None
    for version in (version, env["GITHUB_SHA"]):
        oidc = call(env["ACTIONS_ID_TOKEN_REQUEST_URL"], env["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])["value"]
        try:
            made = call(base, token, {"artifact_id": int(artifact), "pages_build_version": version,
                                      "oidc_token": oidc})
            break
        except urllib.error.HTTPError as err:
            print(f"GitHub refused {version}: HTTP {err.code} {err.read()[:500].decode(errors='replace')}")
    if made is None:
        return 1
    ident = made.get("id") or version
    print(f"deployment {ident}", flush=True)
    if follow(lambda: call(f"{base}/{ident}", token).get("status")):
        return 0
    try:
        call(f"{base}/{ident}/cancel", token, {}, "POST")
    except OSError as err:
        print(f"could not cancel it: {err}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
