/* tools/reindex.js staleReason(), on a made-up tree: an index that serves a book's copy at its newspaper's id is
   current (each script rebuilt it otherwise, one over the other, under the browser tests), and one that lacks a
   puzzle or a shim is not. */
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { plain: check, fails } = require("./_check.js");

const root = fs.mkdtempSync(path.join(os.tmpdir(), "index-current-"));
const put = (name, text) => {
  const file = path.join(root, name);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text);
  return file;
};
for (const name of ["reindex.js", "puzzle_paths.js"])
  put(`tools/${name}`, fs.readFileSync(path.join(__dirname, "..", "tools", name)));
for (const name of ["puzzles/telegraph/1989/telegraph-1.json", "puzzles/book/2007/book-2.json", "tools/a.py", "tools/data/b.json"])
  fs.utimesSync(put(name, "{}"), 1000, 1000);
put("puzzles/idx/head-live.json", "{}");
put("puzzles/telegraph-1.js", "");
const index = (more) =>
  put("puzzles/index.json", JSON.stringify({ puzzles: [{ id: "telegraph-1" }], unlisted: [], reprints: [], ...more }));

delete process.env.CT_INDEX_CHECKED;   // the runner's answer is about the real index
const { checked } = require(path.join(root, "tools", "reindex.js"));
const why = () => {
  try { checked({ must: true }); return ""; } catch (e) { return e.message; }
};

index({ reprints: [{ id: "book-2", reprintOf: "telegraph-1" }] });
check(why() === "", `a book's copy served at the newspaper's id needs no row and no shim: ${why()}`);
// The same rule picks what a sweep of shim forms reads (tools/smoke/chrome.js's runs only in the nightly, CT_FULL).
const pp = require(path.join(root, "tools", "puzzle_paths.js"));
const swept = pp.served(pp.puzzleFiles(path.join(root, "puzzles")),
  JSON.parse(fs.readFileSync(path.join(root, "puzzles", "index.json"), "utf8")), (f) => path.basename(f, ".json"));
check(swept.map((f) => path.basename(f)).join() === "telegraph-1.json", `a held book copy is not swept: ${swept}`);
index();
check(why().endsWith("the manifest holds 1 puzzles and 2 sources exist"), `a puzzle the index does not know is missing: ${why()}`);
check(Object.keys(checked()).length === 0, "a caller that did not just build it gets no answer and no error");
index({ unlisted: [{ id: "book-2" }] });
check(why().endsWith("a puzzle has no shim: book-2"), `a row with no shim: ${why()}`);
fs.rmSync(root, { recursive: true });
process.exit(fails.length ? 1 : 0);
