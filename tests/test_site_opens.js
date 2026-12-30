// The deploy's gate (tools/site_opens.js) lets a site through whose puzzles open, and stops the one of 29 Dec 2026,
// whose page lacked an element the app hides: each on a small copy of the site, in a real Chrome.
//
//     node tests/test_site_opens.js
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const zlib = require("zlib");
const { spawnSync } = require("child_process");
const { plain: check, fails } = require("./_check.js");
const { reindex } = require("../tools/reindex.js");
const { outputs } = require("../tools/web_build.js");
const { PUZZLES } = require("../tools/site_opens.js");

const ROOT = path.join(__dirname, ".."), GATE = path.join(ROOT, "tools/site_opens.js");
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ct-site-"));
process.on("exit", () => fs.rmSync(dir, { recursive: true, force: true }));
const files = [];
const put = (rel, bytes) => {
  fs.mkdirSync(path.dirname(path.join(dir, rel)), { recursive: true });
  fs.writeFileSync(path.join(dir, rel), bytes);
  if (!files.includes(rel)) files.push(rel);
};
const copy = (rel) => put(rel, fs.readFileSync(path.join(ROOT, rel)));

reindex();
Object.entries(outputs(ROOT)).forEach(([rel, text]) => put(rel, text));
["index.html", "sw.js", "idx.js", "quotes.js", "abbreviations.js", "sync/merge.js", "sync/events.js"].forEach(copy);
fs.readdirSync(path.join(ROOT, "puzzles/idx")).forEach((name) => copy("puzzles/idx/" + name));
// The gate's own puzzles, and the newest, one of which heads the list.
const { puzzles } = JSON.parse(fs.readFileSync(path.join(ROOT, "puzzles/index.json"), "utf8"));
new Set([...Object.keys(PUZZLES), ...puzzles.slice(0, 100).map((p) => p.id)]).forEach((id) =>
  put(`puzzles/${id}.js.gz`, zlib.gzipSync(fs.readFileSync(path.join(ROOT, `puzzles/${id}.js`)))));

const gate = () => {
  fs.writeFileSync(path.join(dir, "site.list"), "./\n" + files.map((rel) => `./${rel}\n`).join(""));
  const r = spawnSync(process.execPath, [GATE, path.join(dir, "site.list"), dir], { encoding: "utf8" });
  return { rc: r.status, said: r.stdout + r.stderr };
};
const good = gate();
check(good.rc === 0 && good.said.includes("every puzzle opens"), `a site whose puzzles open goes up:\n${good.said}`);

const page = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const then = page.replace('<section id="clues-across-section" ', "<section ");
check(then !== page, "index.html has the section whose id was missing");
put("index.html", then);
const bad = gate();
check(bad.rc === 1, `without that id the site does not go up: exit ${bad.rc}`);
// Said without its markers: a run would take the planted fault for its own, and so would the alarm that quotes a red one.
check(/::error title=[^\n]*cryptic-30066[^\n]*renderClues[^\n]*no clues shown/.test(bad.said),
  `and the reason is an error on the run:\n${bad.said.replace(/::error/g, "(planted) error")}`);
process.exit(fails.length ? 1 : 0);
