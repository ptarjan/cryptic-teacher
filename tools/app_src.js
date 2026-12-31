// The app's source is the ES modules of web/app/, joined into one classic script for the site and for everything
// that searches or runs the app's code. This is the one place that lists them; tools/web_build.js strips the joined
// source's comments into app.js, and holds the modules to tools/app_rules.js.
//
//   - No browser loads a module: read() drops each `import` and the word `export`, and wraps the rest in one function.
//   - The order is the order the code runs in: a module stands after those whose constants it reads while loading.
//   - HEAD and TAIL are the function's opening and closing lines.
//   - The names are full quoted paths: the smoke test's cache follows them (tools/ci_cache.js).
// Python reads both through tools/app_src.py.
const fs = require("fs");
const path = require("path");

const FILES = ["web/app/state.js", "web/app/dom.js", "web/app/values.js", "web/app/turned.js", "web/app/text.js", "web/app/count.js", "web/app/store.js",
               "web/app/hints.js", "web/app/clock.js", "web/app/blocks.js", "web/app/cube.js", "web/app/entry.js",
               "web/app/pieces.js", "web/app/marks.js", "web/app/walkthrough.js", "web/app/formula.js",
               "web/app/ids.js", "web/app/index.js", "web/app/progress.js", "web/app/newcomer.js",
               "web/app/votes.js", "web/app/paper.js", "web/app/sync.js", "web/app/notify.js",
               "web/app/model.js", "web/app/nets.js", "web/app/curves.js", "web/app/tiles.js", "web/app/board.js", "web/app/signs.js", "web/app/art.js", "web/app/grid.js", "web/app/figures.js",
               "web/app/parts.js", "web/app/clues.js",
               "web/app/select.js",
               "web/app/typing.js", "web/app/check.js", "web/app/steps.js", "web/app/ladder.js",
               "web/app/ledger.js", "web/app/wheel.js", "web/app/ask.js", "web/app/guess.js",
               "web/app/redraw.js", "web/app/help.js", "web/app/report.js", "web/app/panelview.js",
               "web/app/panel.js", "web/app/score.js", "web/app/stats.js", "web/app/fireworks.js", "web/app/badges.js",
               "web/app/picker.js", "web/app/open.js", "web/app/finish.js", "web/app/celebrate.js", "web/app/offline.js",
               "web/app/update.js", "web/app/syncpanel.js", "web/app/menu.js", "web/app/reset.js",
               "web/app/keys.js", "web/app/boot.js"];
const HEAD = '/* Cryptic Teacher: vanilla JS. */\n' +
             '(function () {\n  "use strict";\n';
const TAIL = "})();\n";

/* The modules as they are written, in order: [{ file, text }]. */
const modules = (root) => FILES.map((file) => ({ file, text: fs.readFileSync(path.join(root, file), "utf8") }));

// One module's code as it stands in the joined script. A form these do not know is left, and the script does not parse.
const plain = (text) => text.replace(/^import \{[^{}]*\} from "[^"\n]*";\n/gm, "")
  .replace(/^( *)export (?=(?:const|let|class|function|async function)\b)/gm, "$1");

function read(root) {
  return HEAD + modules(root).map((m) => plain(m.text)).join("") + TAIL;
}

module.exports = { FILES, modules, read };
