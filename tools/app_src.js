// The app's source is the files of web/app/: classic scripts sharing one scope (no modules yet). This is the one
// place that lists them, and read() joins them into the single function the site ships (tools/web_build.js strips
// its comments into app.js), for everything that builds, searches or runs the app's code.
//
//   - Each file's first line is a `"use strict";` wrapper, dropped here.
//   - HEAD and TAIL are the function's opening and closing lines.
//   - The names are full quoted paths: the smoke test's cache follows them (tools/ci_cache.js).
// Python reads both through tools/app_src.py.
const fs = require("fs");
const path = require("path");

const FILES = ["web/app/app-core.js", "web/app/app-view.js", "web/app/app-play.js", "web/app/app-teach.js",
               "web/app/app-paint.js", "web/app/app-picker.js", "web/app/app-boot.js"];
const HEAD = '/* Cryptic Teacher: vanilla JS. */\n' +
             '(function () {\n  "use strict";\n';
const TAIL = "})();\n";

function read(root) {
  return HEAD + FILES.map((f) =>
    fs.readFileSync(path.join(root, f), "utf8").replace(/^[^\n]*\n/, "")).join("") + TAIL;
}

module.exports = { FILES, read };
