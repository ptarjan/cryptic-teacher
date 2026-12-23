"""The one way these tools reach the KV namespace.

Two copies of a wrangler call is two places to fix when wrangler changes, and
the retry below is exactly the kind of thing that gets added to one of them.

Lists keys, reads and deletes them, and bulk-writes values for the one-off
rebuilds that need it (tools/vote_tally_backfill.py).
"""
import functools
import json
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote, urlencode

import local_config

API = "https://api.cloudflare.com/client/v4/accounts"
ROOT = Path(__file__).resolve().parent.parent
NAMESPACE = "85f9de552ea64b229c113df624fb6ca0"
SECRET_PY = local_config.path("household_dir") + "/tools/secret.py"
# One scoped API token (Workers KV Storage: Edit) kept in the vault. It does
# not expire hourly like wrangler's OAuth login, so there is nothing to refresh.
VAULT_ITEM = "cloudflare-crosswords-kv"
VAULT_OP = "Run wrangler on the crossword KV namespace with its scoped Cloudflare token"


def _run(args, timeout, op=VAULT_OP):
    """Writes and deletes. A hang is a failed call, so a caller's retry covers it.

    wrangler runs under `secret.py run`, which hands it CLOUDFLARE_API_TOKEN
    and CLOUDFLARE_ACCOUNT_ID from the vault for this one call."""
    cmd = ["python3", SECRET_PY, "run", VAULT_ITEM,
           "--env", "CLOUDFLARE_API_TOKEN=api_token",
           "--env", "CLOUDFLARE_ACCOUNT_ID=account_id",
           "--op", op, "--", "npx", "wrangler"] + args
    try:
        return subprocess.run(cmd, cwd=ROOT / "sync",
                              capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "",
                                           f"wrangler timed out after {timeout} s")


def _fetch(path, op, timeout):
    """The body of one read of the Cloudflare API. The vault makes the request,
    so no command is handed the token and no read waits for an approval."""
    cmd = ["python3", SECRET_PY, "fetch", VAULT_ITEM, "--field", "api_token",
           "--url", API + path, "--header", "Authorization: Bearer {{value}}", "--op", op]
    why = ""
    for _ in range(2):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                 timeout=timeout, env={**os.environ, "VAULT_STACK": "new"})
            reply = json.loads(out.stdout)
            if reply.get("status") == 200 and not reply.get("cut"):
                return reply["body"]
            why = out.stdout
        except subprocess.TimeoutExpired:
            why = f"timed out after {timeout} s"
        except ValueError:
            why = out.stderr or out.stdout
    raise SystemExit(f"{op}: " + (why.strip()[-500:] or "no output"))


@functools.lru_cache(maxsize=None)
def _namespace():
    account = json.loads(_fetch("", "Look up the Cloudflare account id, read only", 120))["result"][0]["id"]
    return f"/{account}/storage/kv/namespaces/{NAMESPACE}"


def list_keys(prefix=None, timeout=180):
    """Every key in the namespace, as a list of dicts with a "name"."""
    keys, query = [], {"prefix": prefix} if prefix else {}
    while True:
        page = json.loads(_fetch(f"{_namespace()}/keys?{urlencode(query)}",
                                 "List the keys in the crossword KV namespace, read only", timeout))
        keys += page["result"]
        query["cursor"] = page["result_info"].get("cursor")
        if not query["cursor"]:
            return keys


def get_key(name, timeout=120):
    """One key's value, as text."""
    return _fetch(f"{_namespace()}/values/{quote(name, safe='')}", "Read one key", timeout)


def delete_key(name, timeout=120, what="one entry that is no longer needed"):
    """True if the key is gone, else the reason it is not. The vault refuses a
    delete whose op does not say, in plain words, what is deleted and why."""
    out = _run(["kv", "key", "delete", name, "--namespace-id", NAMESPACE, "--remote"],
               timeout, f"Permanently delete {what} from the crossword site storage")
    return True if out.returncode == 0 else (out.stderr or out.stdout)[-400:]


def put_many(pairs, timeout=300):
    """Write every {"key", "value", optional "expiration_ttl"} dict in one
    wrangler call. A failed call is retried once."""
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        json.dump(pairs, f)
        f.flush()
        args = ["kv", "bulk", "put", f.name, "--namespace-id", NAMESPACE, "--remote"]
        out = _run(args, timeout)
        if out.returncode != 0:
                out = _run(args, timeout)
    if out.returncode != 0:
        raise SystemExit("wrangler bulk put failed: "
                         + ((out.stderr or out.stdout).strip()[-500:] or "no output"))
