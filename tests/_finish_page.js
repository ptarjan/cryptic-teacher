/* The page tests/test_finish.js looks at: index.html's own markup and styles with the app's modules, a small made-up
   puzzle for each kind of finished picture (`finish`) and what a test does to it. `serve()` lays them in a folder. */
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { read } = require("../tools/css_src.js");
const { dropElements } = require("../tools/strip_html.js");
const ROOT = path.join(__dirname, "..");

const N = 6;
const LETTERS = ["ORCHID", "PELICA", "SATURN", "MARBLE", "TINDER", "WALNUT"];
const across = (rows) => rows.map((solution, y) => ({ number: y + 1, direction: "across", position: { x: 0, y }, length: solution.length,
  solution, clue: { text: `Clue ${y + 1}`, enumeration: String(solution.length) } }));
const barred = (id, finish, more = {}) => ({ id, number: 1, name: "Test", series: "listener", date: "2026-01-01", preamble: "Solvers must finish the grid.",
  dimensions: { cols: N, rows: N }, bars: Array(N).fill("......"), entries: across(LETTERS), ...more, finish });

const PUZZLES = {
  shade: barred("test-1", { cells: [".ssss.", "s....s", "s.ss.s", "s.ss.s", "s....s", ".ssss."], caption: "A round tower" },
    { unclued: [{ cells: [0, 1, 2, 3, 4, 5].map((x) => ({ x, y: 1 })), solution: "PELICA" }] }),
  colours: barred("test-2", { cells: ["srxoys", "gbpkns", "rrrrrr", "......", "bbbbbb", "yyyggg"], caption: "Every colour\nSECOND LINE" }),
  lines: barred("test-3", { lines: [{ points: [[0.5, 0.5], [5.5, 0.5], [3, 5.5], [0.5, 0.5]] }, { points: [[0, 3], [7, 3]], dashed: true, arrow: true }],
    caption: "A kite and its string" }),
  signs: barred("test-4", { signs: [{ x: 1, y: 1, circle: true }, { x: 3, y: 2, text: "*" }, { x: 4, y: 4, stroke: "/" }, { x: 0, y: 5 }],
    letters: [{ x: 2, y: 3, letter: "Z" }], caption: "Stars" }),
  bars: barred("test-5", { bars: ["..r...", "..r...", "bb+bbb", "..r...", "..r...", "..r..."], caption: "A cross" }),
  // Three rings of eight, a radius a light.
  board: { ...barred("test-6", { cells: ["r.r.r.r.", ".b.b.b.b", "ssssssss"], signs: [{ x: 1, y: 0, circle: true }, { x: 5, y: 0 }],
    lines: [{ points: [[0.5, 0.5], [4.5, 2.5]] }], caption: "A wheel" }),
    dimensions: { cols: 8, rows: 3 }, bars: undefined, lightPaths: "line", board: { shape: "round" },
    squareLabels: [["1", "2", "3", "4", "5", "6", "7", "8"], Array(8).fill(""), Array(8).fill("")],
    entries: [..."ABCDEFGH"].map((c, x) => ({ number: x + 1, direction: "down", position: { x, y: 0 }, length: 3, solution: c + "OT",
      clue: { text: `Spoke ${x + 1}`, enumeration: "3" } })) },
  under: barred("test-8", { caption: "The last word", under: ["LEFT", "RIGHT"] }),
  // As a puzzle with no picture is.
  none: barred("test-7", undefined),
};

const page = () => {
  const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
  const body = dropElements(html.slice(html.indexOf("<body"), html.indexOf("</body>")), "script");
  return `<!doctype html><html class="ct-solve" lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">` +
    `<style>${read(ROOT, ["web/shared.css", "web/app.css"])}</style><script>${fs.readFileSync(path.join(ROOT, "quotes.js"), "utf8")}</script>${body}</body></html>`;
};

/* A folder with the page and the app's modules, and the files of it: { root, files }. */
function serve() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ct-finish-"));
  fs.writeFileSync(path.join(root, "page.html"), page());
  fs.cpSync(path.join(ROOT, "web", "app"), path.join(root, "web", "app"), { recursive: true });
  return { root, files: new Set(["page.html", ...fs.readdirSync(path.join(ROOT, "web", "app")).map((f) => `web/app/${f}`)]) };
}

/* Opens puzzle `name` as the app does, with what an earlier visit saved. On the page: `fill(n)` types its first n
   answers right, `type(x, y, letter)` one square, `reveal()` asks for every answer, `look()` says what is to be seen. */
const opened = (name) => `(async () => {
  window.CRYPTIC_INDEX = ${JSON.stringify({ puzzles: Object.values(PUZZLES).map((p) => ({ id: p.id, number: 1, series: "listener", name: "Test", date: p.date, annotated: false })),
    papers: {}, clueTypes: require("../tools/data/clue_types.json"), words: require("../tools/data/site_words.json") })};
  window.CRYPTIC_PUZZLES = ${JSON.stringify(Object.fromEntries(Object.values(PUZZLES).map((p) => [p.id, p])))};
  const [{ S }, open, { fillAnswer, checkSolvedEntries }, { saveState, writeState }, { bindMenu }, { bindReset }] =
    await Promise.all(["state", "open", "check", "progress", "menu", "reset"].map((m) => import("/web/app/" + m + ".js")));
  bindMenu(); bindReset();
  open.openPuzzle(${JSON.stringify(PUZZLES[name].id)}, false);
  const put = (x, y, letter) => { S.cells[y][x].letter = letter; };
  window.type = (x, y, letter) => { put(x, y, letter); checkSolvedEntries(true); open.refreshAll(); saveState(); };
  window.fill = (n) => {
    S.entries.slice(0, n).forEach((e) => [...e.solution].forEach((l, i) => put(e.position.x + (e.direction === "across" ? i : 0), e.position.y + (e.direction === "down" ? i : 0), l)));
    checkSolvedEntries(true); open.refreshAll(); saveState();
  };
  window.reveal = () => S.entries.forEach((e) => { S.cur = { ...e.position, dir: e.direction }; fillAnswer(); });
  window.flush = () => writeState();
  window.letters = () => S.cells.flat().filter(Boolean).map((c) => c.letter).join("");
  window.cell = (x, y) => S.cells[y][x].el;
  window.button = () => document.querySelector("#finish-box button");
  window.look = () => ({ button: button() && button().textContent, box: !!document.getElementById("finish-box"), caption: (document.querySelector(".finish-caption") || {}).textContent || "",
    laid: document.getElementById("grid").classList.contains("finished"), painted: document.querySelectorAll("#grid .fin-paint").length,
    parts: document.querySelectorAll("#grid .fin-part").length, label: document.getElementById("grid").getAttribute("aria-label"),
    said: (document.querySelector("#finish-box [role=status]") || {}).textContent || "" });
  return true;
})()`;

module.exports = { PUZZLES, opened, serve };
