#!/usr/bin/env python3
"""Print the bad-hint report queue (KV keys "r:*" and their values) as JSON.

Run only by tools/kv.py under `secret.py run`, which hands it
CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID. Read-only, no arguments: the
vault's standing grant pins this file's sha256 and its exact argv, so the
namespace and prefix are fixed here and the script is self-contained (standard
library only). Filtering by date happens afterwards in tools/reports.py.

Output: {"keys": ["r:...", ...], "values": {"r:...": "<raw text>"}}
"""
import json
import os
import sys
import urllib.parse
import urllib.request

NAMESPACE = "85f9de552ea64b229c113df624fb6ca0"
PREFIX = "r:"
API = "https://api.cloudflare.com/client/v4/accounts/{acct}/storage/kv/namespaces/{ns}"


def _get(url, token):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def read_all(token, acct):
    base = API.format(acct=acct, ns=NAMESPACE)
    keys, cursor = [], ""
    while True:
        url = f"{base}/keys?limit=1000&prefix={urllib.parse.quote(PREFIX, safe='')}"
        if cursor:
            url += "&cursor=" + urllib.parse.quote(cursor, safe="")
        body = json.loads(_get(url, token))
        if not body.get("success", False):
            raise RuntimeError("key list refused: " + json.dumps(body.get("errors"))[:300])
        keys += [k["name"] for k in body.get("result", [])]
        cursor = (body.get("result_info") or {}).get("cursor") or ""
        if not cursor:
            break
    values = {k: _get(f"{base}/values/{urllib.parse.quote(k, safe='')}", token)
              for k in keys}
    return {"keys": keys, "values": values}


def main():
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "")
    acct = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    if not token or not acct:
        print("CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID are not set", file=sys.stderr)
        return 2
    try:
        out = read_all(token, acct)
    except Exception as e:  # never echo a request: the token is in its headers
        print(f"KV read failed: {type(e).__name__}: {str(e)[:300]}", file=sys.stderr)
        return 1
    json.dump(out, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
