"""The one way these tools reach the KV namespace.

Two copies of a wrangler call is two places to fix when wrangler changes, and
the retry below is exactly the kind of thing that gets added to one of them.

Lists keys, reads and deletes them, and bulk-writes values for the one-off
rebuilds that need it (tools/vote_tally_backfill.py).
"""
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMESPACE = "85f9de552ea64b229c113df624fb6ca0"
SECRET_PY = "/home/household/github/household/tools/secret.py"
# One scoped API token (Workers KV Storage: Edit) kept in the vault. It does
# not expire hourly like wrangler's OAuth login, so there is nothing to refresh.
VAULT_ITEM = "cloudflare-crosswords-kv"
VAULT_OP = "Run wrangler on the crossword KV namespace with its scoped Cloudflare token"


def _run(args, timeout):
    """A hang is a failed call, so the callers' one retry covers it too: a
    list that normally takes 16 s timed out at 180 s once under a load spike.

    wrangler runs under `secret.py run`, which hands it CLOUDFLARE_API_TOKEN
    and CLOUDFLARE_ACCOUNT_ID from the vault for this one call."""
    cmd = ["python3", SECRET_PY, "run", VAULT_ITEM,
           "--env", "CLOUDFLARE_API_TOKEN=api_token",
           "--env", "CLOUDFLARE_ACCOUNT_ID=account_id",
           "--op", VAULT_OP, "--", "npx", "wrangler"] + args
    try:
        return subprocess.run(cmd, cwd=ROOT / "sync",
                              capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "",
                                           f"wrangler timed out after {timeout} s")


READ_SCRIPT = ROOT / "tools" / "kv_reports_read.py"
READ_OP = "Read the bad-hint report queue from the crossword KV namespace with its scoped Cloudflare token"


def read_reports(timeout=180):
    """The bad-hint queue as {"keys": [...], "values": {key: text}}.

    Runs tools/kv_reports_read.py, one fixed argv, under `secret.py run`, so
    the vault's standing grant (pinned to that file's sha256 and this argv)
    needs no card per call. Same retry as list_keys."""
    cmd = ["python3", SECRET_PY, "run", VAULT_ITEM,
           "--env", "CLOUDFLARE_API_TOKEN=api_token",
           "--env", "CLOUDFLARE_ACCOUNT_ID=account_id",
           "--op", READ_OP, "--", "python3", str(READ_SCRIPT)]
    out = None
    for _ in range(2):
        try:
            out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                                 stdin=subprocess.DEVNULL, timeout=timeout)
        except subprocess.TimeoutExpired:
            out = subprocess.CompletedProcess(cmd, 124, "", f"timed out after {timeout} s")
        if out.returncode == 0:
            break
    if out.returncode != 0:
        raise SystemExit("KV report read failed: "
                         + ((out.stderr or out.stdout).strip()[-500:] or "no output"))
    try:
        return json.loads(out.stdout)
    except ValueError as e:
        raise SystemExit(f"KV report read did not parse ({e}): "
                         + (out.stdout.strip()[-500:] or "no output"))


def list_keys(prefix=None, timeout=180):
    """Every key name in the namespace, as wrangler's own list of dicts.

    The API token does not expire, so a failed call is retried once as it is.

    Success is the exit status, never a bracket in the output: a failed call
    prints an account table and a log path, and a bracket found in those is a
    bracket that skips the retry above and reaches json.loads as garbage.

    wrangler prints a banner before the JSON, so the output is sliced from the
    first bracket rather than parsed whole.
    """
    args = ["kv", "key", "list", "--namespace-id", NAMESPACE, "--remote"]
    if prefix:
        args += ["--prefix", prefix]
    out = _run(args, timeout)
    if out.returncode != 0:
        out = _run(args, timeout)
    if out.returncode != 0:
        raise SystemExit("wrangler gave no key list: "
                         + ((out.stderr or out.stdout).strip()[-500:] or "no output"))
    try:
        return json.loads(out.stdout[out.stdout.index("["):out.stdout.rindex("]") + 1])
    except ValueError as e:
        raise SystemExit(f"wrangler's key list did not parse ({e}): "
                         + (out.stdout.strip()[-500:] or "no output"))


def get_key(name, timeout=120):
    """One key's value, as text. Same retry as list_keys."""
    out = _run(["kv", "key", "get", name, "--namespace-id", NAMESPACE, "--remote"], timeout)
    if out.returncode != 0:
        out = _run(["kv", "key", "get", name, "--namespace-id", NAMESPACE, "--remote"], timeout)
    if out.returncode != 0:
        raise SystemExit(f"wrangler could not read {name}: "
                         + ((out.stderr or out.stdout).strip()[-500:] or "no output"))
    return out.stdout


def delete_key(name, timeout=120):
    """True if the key is gone, else the reason it is not."""
    out = _run(["kv", "key", "delete", name, "--namespace-id", NAMESPACE, "--remote"],
               timeout)
    return True if out.returncode == 0 else (out.stderr or out.stdout)[-400:]


def put_many(pairs, timeout=300):
    """Write every {"key", "value", optional "expiration_ttl"} dict in one
    wrangler call. Same retry as list_keys."""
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
