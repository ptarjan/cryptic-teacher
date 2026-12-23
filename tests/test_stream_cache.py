#!/usr/bin/env python3
"""The step of tests.yml that streams the git store (Stream the git store), run as actions/github-script runs
it, against a cache service and blob store of its own: what it unpacks is what was packed, and on anything
wrong it says nothing is restored and leaves no .git, so the step after it restores the store the plain way."""
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
STEPS = yaml.safe_load((REPO / ".github/workflows/tests.yml").read_text())["jobs"]["test"]["steps"]
STEP = next(s for s in STEPS if s.get("name") == "Stream the git store")
HARNESS = """
const script = require('fs').readFileSync(process.argv[2], 'utf8')
const core = { setOutput: (k, v) => console.log(`OUTPUT ${k}=${v}`), info: console.log, warning: m => console.log(`WARNING ${m}`) }
new (Object.getPrototypeOf(async () => {}).constructor)('core', 'require', script)(core, require)
"""


class Service(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body, headers=()):
        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.server.asked.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        url = f"http://127.0.0.1:{self.server.server_port}/blob"
        ok = self.server.blob is not None
        self.reply(200, json.dumps({"ok": ok, "signed_download_url": url, "matched_key": "git-store-abc"}).encode())

    def do_GET(self):
        first, last = map(int, self.headers["Range"].split("=")[1].split("-"))
        blob = self.server.blob
        body = blob[first:last + 1]
        if self.server.cut and first:
            body = body[:-1]
        self.reply(206, body, [("Content-Range", f"bytes {first}-{first + len(body) - 1}/{len(blob)}")])


class StreamStore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        src = Path(cls.tmp.name) / "src"
        (src / ".git/objects").mkdir(parents=True)
        # random, so the archive stays longer than the script's ranges (8 MB)
        (src / ".git/objects/pack").write_bytes(os.urandom(20 << 20))
        (src / ".git/shallow").write_text("abc\n")
        cls.src = src
        cls.blob = subprocess.run(["bash", "-c", 'tar -cPf - -C "$0" .git/objects .git/shallow | zstd -q', str(src)],
                                  check=True, capture_output=True).stdout

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_step(self, blob, cut=False):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
        server.blob, server.cut, server.asked = blob, cut, []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        work = Path(tempfile.mkdtemp(dir=self.tmp.name))
        (work / "script.js").write_text(STEP["with"]["script"])
        (work / "harness.js").write_text(HARNESS)
        (work / "ws").mkdir()
        env = {**os.environ, **STEP["env"], "GITHUB_WORKSPACE": str(work / "ws"), "GITHUB_SHA": "abc",
               "ACTIONS_RESULTS_URL": f"http://127.0.0.1:{server.server_port}/", "ACTIONS_RUNTIME_TOKEN": "t"}
        done = subprocess.run(["node", str(work / "harness.js"), str(work / "script.js")], env=env,
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout, work / "ws", server.asked

    def test_unpacks_what_was_packed(self):
        out, ws, asked = self.run_step(self.blob)
        self.assertIn("OUTPUT ok=true", out)
        for name in (".git/objects/pack", ".git/shallow"):
            self.assertEqual((ws / name).read_bytes(), (self.src / name).read_bytes(), name)
        self.assertEqual((asked[0]["key"], asked[0]["restore_keys"]), ("git-store-abc", ["git-store-"]))

    def test_anything_wrong_leaves_nothing(self):
        spoiled = bytearray(self.blob)
        spoiled[len(spoiled) // 2] ^= 0xFF
        for what, blob, cut in (("no entry", None, False), ("a short range", self.blob, True),
                                ("a spoiled archive", bytes(spoiled), False),
                                ("an archive that ends early", self.blob[:len(self.blob) // 2], False)):
            with self.subTest(what):
                out, ws, _ = self.run_step(blob, cut)
                self.assertNotIn("OUTPUT", out)
                self.assertIn("WARNING the git store was not streamed", out)
                self.assertFalse((ws / ".git").exists())


if __name__ == "__main__":
    sys.exit(unittest.main())
