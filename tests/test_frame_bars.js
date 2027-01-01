// Lights that run on from row to row and from the last row round to the first, ended by bars some of which stand on the grid's right-hand
// frame (`frameBars`), and down lights that jump between rows (Listener 2266), as a real Chromium lays them out on a phone and on paper.
//
//     node tests/test_frame_bars.js
"use strict";
const { withPhone } = require("../tools/mobile_browser.js");
const { assert, shown } = require("./_shown_page.js");

const LISTS = [[3, 1], [6, 2], [5, 4]], COLUMNS = [["i", 0], ["ii", 2]];
const cells = (...at) => ({ cells: at.map(([x, y]) => ({ x, y })) });
const downs = COLUMNS.flatMap(([name, x], k) => LISTS.map((rows, n) => ({ number: 3 * k + n + 1, direction: "down", label: `${name} ${rows.join(", ")} (2)`,
  position: { x, y: rows[0] - 1 }, length: 2, ...cells(...rows.map((row) => [x, row - 1])), clue: { lines: [2 * k + 1] }, solution: null })));
const PAGE = { id: "test-1", dimensions: { cols: 3, rows: 6 }, bars: ["r..", "...", ".r.", "...", "...", "..."], frameBars: { right: [2, 5] },
  lightPaths: "listed", noNumbers: true, looseClues: true,
  edgeLabels: { left: { labels: ["1", "2", "3", "4", "5", "6"] }, bottom: { labels: ["i", "", "ii"] } },
  entries: downs, unclued: [cells([1, 0], [2, 0], [0, 1], [1, 1], [2, 1]), cells([0, 2], [1, 2]),
    cells([2, 2], [0, 3], [1, 3], [2, 3], [0, 4], [1, 4], [2, 4]), cells([0, 5], [1, 5], [2, 5], [0, 0])],
  offGrid: COLUMNS.flatMap(([name], k) => [
    { label: name, answers: 3, lights: [1, 2, 3].map((n) => [`${3 * k + n}-down`]), clue: { text: `Three clues of ${name}` } },
    { noAnswer: true, clue: { text: `Jumbles of ${name}` } }]) };
const { frameBars, ...PLAIN } = PAGE;

const LOOK = `Promise.all(["typing", "open", "select", "model"].map((m) => import("/web/app/" + m + ".js"))).then(([{ onKey }, { refreshAll }, { selectEntry }, { selectLight }]) => {
  const wrote = (pick, word) => {
    S.cells.flat().forEach((c) => { c.letter = ""; });
    refreshAll(); pick();
    [...word].forEach((k) => onKey({ key: k, preventDefault() {} }));
    return S.cells.flat().filter((c) => c.letter).map((c) => c.letter + c.x + c.y).sort().join(" ");
  };
  const got = { down: wrote(() => selectEntry(S.entries[0], true), "AB"), over: wrote(() => selectLight(S.unclued[2]), "C"),
    lit: [1, 2, 3].map((n) => { selectLight(S.unclued[n]); refreshAll(); return S.cells.flat().filter((c) => c.el.matches(".hl, .sel")).map((c) => c.x + "," + c.y).join(" "); }) };
  const bars = S.cells.flat().filter((c) => parseFloat(getComputedStyle(c.el).borderRightWidth) > 2).map((c) => c.x + "," + c.y).join(" ");
  return { ...got, bars, clues: document.querySelector(".clues-col").innerText };
})`;

shown(withPhone, { page: PAGE, plain: PLAIN }, {
  async page(ev, says) {
    const got = await ev(LOOK);
    assert(got.bars === "0,0 2,1 1,2 2,4", says("a bar inside the grid and on its frame: " + got.bars));
    assert(got.down === "A02 B00", says("a down light takes the rows in the order its list has them: " + got.down));
    assert(got.over === "C13", says("the across light takes a letter in the square no down light has: " + got.over));
    assert(got.lit.join("|") === "0,2 1,2|2,2 0,3 1,3 2,3 0,4 1,4 2,4|0,0 0,5 1,5 2,5",
      says("and is lit from bar to bar, over the rows and from the last round to the first: " + got.lit.join("|")));
    const times = (words) => got.clues.split(words).length - 1;
    assert(["Three clues of i", "Jumbles of ii", "i 3, 1 (2)"].every((words) => got.clues.includes(words)) && times("ii 5, 4 (2)") === 1,
      says("each couplet has its lights beside it, listed nowhere else: " + got.clues));
  },
  async plain(ev, says) {
    const got = await ev(LOOK);
    assert(got.bars === "0,0 1,2", says("no bar on the frame of a grid that says nothing of one: " + got.bars));
  },
});
