"""The app's source as one string, the modules of web/app/ joined into one function. tools/app_src.js holds the
list and does the joining; this asks it, so there is one copy of both."""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_JS = Path(__file__).resolve().with_name("app_src.js")


def _ask(expression, *args):
    return subprocess.run(["node", "-e", f"const app = require(process.argv[1]); process.stdout.write({expression})",
                           str(_JS), *args], capture_output=True, check=True, encoding="utf-8").stdout


FILES = json.loads(_ask("JSON.stringify(app.FILES)"))


def read(root=ROOT):
    return _ask("app.read(process.argv[2])", str(root))
