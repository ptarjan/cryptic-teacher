// What a typed page prints in its clues and preamble (tools/typed_forms.py), as a real Chromium lays it out on a phone and on paper,
// in the app's own page (index.html) and styles.
//
//     node tests/test_typed_page.js
"use strict";
const { withPhone } = require("../tools/mobile_browser.js");
const { assert, shown } = require("./_shown_page.js");

const light = (number, direction, x, y, length, clue, more) => ({ number, direction, position: { x, y }, length, solution: null, clue, ...more });
const PUZZLES = {
  // A lettered page of sums, one with curly brackets.
  sums: { id: "test-1", dimensions: { rows: 3, cols: 3 }, numeric: true, bars: ["...", "...", "..."], squareLabels: [["A a", "b", "c"], ["B", "", ""], ["C", "", ""]],
    entries: [light(1, "across", 0, 0, 3, { text: "= {(b + 1)/2}\u00b2 - c", asPrinted: ["{(b", "1)/2}\u00b2"] }, { label: "A" }),
      light(4, "across", 0, 1, 3, { text: "= 2a" }, { label: "B" }), light(5, "across", 0, 2, 3, { text: "= c - A" }, { label: "C" }),
      light(1, "down", 0, 0, 3, { text: "a prime" }, { label: "a" }), light(2, "down", 1, 0, 3, { missing: true }, { label: "b" }),
      light(3, "down", 2, 0, 3, { text: "= 3b" }, { label: "c" })] },
  // The last across clue is numbered 5, and the diagram prints 1 to 4.
  past: { id: "test-2", dimensions: { rows: 3, cols: 3 }, bars: ["...", "...", "..."], squareLabels: [["1", "2", "3"], ["4", "", ""], ["", "", ""]],
    entries: [light(1, "across", 0, 0, 3, { text: "One" }), light(4, "across", 0, 1, 3, { text: "Four" }), light(5, "across", 0, 2, 3, { text: "Five", enumeration: "3" }, { unnumbered: true }),
      light(1, "down", 0, 0, 3, { text: "Down" }), light(2, "down", 1, 0, 3, { text: "Two" }), light(3, "down", 2, 0, 3, { text: "Three" })] },
  // Lights named by a letter and their length: two start in the square of the A, one along the other.
  lengths: { id: "test-4", dimensions: { rows: 2, cols: 4 }, numeric: true, lightPaths: "line", squareLabels: [["A a", "b", "", ""], ["B", "", "", ""]],
    marked: [{ x: 3, y: 0, shaded: true }], entries: [["A2", 0, 0], ["A4", 0, 0], ["B4", 0, 1], ["a2", 0, 0], ["b2", 1, 0]]
      .map(([label, x, y], n) => light(n + 1, label[0] < "a" ? "across" : "down", x, y, +label[1], { text: "= 2b2" }, { label })) },
  // Twelve squares a row, as wide as a phone shows them, with a dot in each corner a page prints one in.
  dots: { id: "test-3", dimensions: { rows: 2, cols: 12 }, bars: [".".repeat(12), ".".repeat(12)],
    marked: [{ x: 1, y: 0, dots: ["across"] }, { x: 3, y: 0, dots: ["across", "down"] }],
    entries: [light(1, "across", 0, 0, 12, { text: "One" }), light(13, "across", 0, 1, 12, { text: "Two" }),
      ...Array.from({ length: 12 }, (_, x) => light(x + 1, "down", x, 0, 2, { text: "Down" }))] },
  // Two linked answers that end in one light, 3 down.
  shared: { id: "test-4", dimensions: { rows: 3, cols: 3 }, bars: ["...", "...", "..."],
    entries: [light(1, "across", 0, 0, 3, { text: "One" }, { group: ["1-across", "3-down"], label: "1, 3" }), light(4, "across", 0, 1, 3, { text: "Four" }, { group: ["4-across", "3-down"], label: "4, 3" }),
      light(5, "across", 0, 2, 3, { text: "Five" }), light(1, "down", 0, 0, 3, { text: "Down" }), light(2, "down", 1, 0, 3, { text: "Two" }), light(3, "down", 2, 0, 3, { text: "See 1." })] },
  // A preamble with a word the print has lost.
  lost: { id: "test-5", dimensions: { rows: 1, cols: 3 }, preamble: "Three men, a \u25af baker and a smith, go in.", bars: ["..."], entries: [light(1, "across", 0, 0, 3, { text: "One" })] },
  // A preamble with words in italics, a boxed table of eight columns, and a second table.
  tables: { id: "test-6", dimensions: { rows: 1, cols: 3 }, preamble: "Points A to E are told from lights _A_ to _E_ thus: and so on. * Found last.", bars: ["..."],
    preambleTable: [{ after: "_E_ thus:", boxed: true, rows: ["_x_", "_y_"].map((head) => [head, "11/18*", "12/19", "13/20", "14/21", "15/22", "16/23", "17/24"]) },
      { after: "and so on.", rows: [["P", "Q"], ["R", "S"]] }], entries: [light(1, "across", 0, 0, 3, { text: "One" })] },
  // A row of empty squares above the grid and one beneath, art on the grid's black squares, and the kind of each clue.
  annexes: { id: "test-7", dimensions: { rows: 7, cols: 5 }, blank: ["...oo", "ooooo", "...oo", "...oo", "...oo", "ooooo", "....."], bars: Array(7).fill("....."),
    annex: [{ name: "Above", x: 0, y: 0, cols: 3, rows: 1 }, { name: "Beneath", x: 0, y: 6, cols: 5, rows: 1 }], drawn: [{ shapes: [{ circle: [1.5, 1.5, 0.3], fill: "paper" }], at: [0, 2] }],
    unclued: [{ note: "Above, row 1", cells: [0, 1, 2].map((x) => ({ x, y: 0 })) }, { note: "Beneath, row 1", cells: [0, 1, 2, 3, 4].map((x) => ({ x, y: 6 })) }],
    entries: [light(1, "across", 0, 2, 3, { text: "One", typeMark: "DLM" }), light(3, "across", 0, 4, 3, { text: "Three", typeMark: "PD" }), light(1, "down", 0, 2, 3, { text: "Down", typeMark: "PD" }), light(2, "down", 2, 2, 3, { text: "Two", typeMark: "PD" })] },
  // A block of the list for two lights, with one count, and a line that is two clues run together for two others, in either order.
  blocks: { id: "test-8", dimensions: { rows: 4, cols: 4 }, bars: Array(4).fill("...."), looseClues: true,
    offGrid: [{ label: "3/4", after: "2-down", clue: { text: "Two run together", enumeration: "4,4" }, answers: 2, among: ["3-down", "4-down"] }],
    entries: [light(1, "across", 0, 0, 4, { text: "First line", enumeration: "4" }, { block: ["1-across", "6-across"] }), light(5, "across", 0, 1, 4, { text: "Five", enumeration: "4" }),
      light(6, "across", 0, 2, 4, { text: "Second line", enumeration: "4" }), light(7, "across", 0, 3, 4, { text: "Seven", enumeration: "4" }), light(1, "down", 0, 0, 4, { text: "One" }),
      light(2, "down", 1, 0, 4, { text: "Two" }), light(3, "down", 2, 0, 4, { lines: [] }), light(4, "down", 3, 0, 4, { lines: [] })] },
  // The box under a grid, with a heading over its blank room.
  headed: { id: "test-10", dimensions: { rows: 2, cols: 8 }, bars: ["........", "........"], figures: [{ kind: "box", name: "True Title", rows: [[""]] }],
    entries: [light(1, "across", 0, 0, 8, { text: "One" }), light(9, "across", 0, 1, 8, { text: "Nine" }), ...Array.from({ length: 8 }, (_, x) => light(x + 1, "down", x, 0, 2, { text: "Down" }))] },
  // A grid with every bar and no number, whose rows and columns go on over an edge that has none.
  joined: { id: "test-9", dimensions: { rows: 5, cols: 5 }, lightPaths: "line", openGrid: { way: "either", wraps: true, barred: true }, looseClues: true, runningClues: true,
    bars: ["b.+..", "rb.bb", "b+r.b", "r...r", "r.+b."], squareLabels: Array.from({ length: 5 }, () => Array(5).fill("")), offGrid: [{ noAnswer: true, clue: { text: "In 1 (4) I met 2A (4)." } }],
    entries: [[0, 0, 3], [3, 0, 2], [0, 1, 1], [1, 1, 4], [0, 2, 2], [2, 2, 1], [3, 2, 2], [0, 3, 1], [1, 3, 4], [0, 4, 1], [1, 4, 2], [3, 4, 2]]
      .map(([x, y, n], i) => light(i + 1, "across", x, y, n, { lines: [] })) },
};

// What each puzzle has to show: (ev, says, width) on a page that is open on it.
const LOOKS = {
  async sums(ev, says, width) {
    const got = await ev(`(() => { const el = clue("1-across").querySelector(".clue-text"); return { said: el.innerText, box: box(el) }; })()`);
    assert(got.said.includes("= {(b + 1)/2}\u00b2 - c"), says("a formula keeps its curly brackets: " + got.said));
    assert(got.box[3] > got.box[1] && got.box[0] >= 0 && got.box[2] <= width, says("and stands on the page: " + got.box));
  },
  async past(ev, says) {
    const got = await ev(`({ name: clue("5-across").querySelector(".clue-num").innerText, squares: [at(0, 1), at(0, 2)].map((el) => (el.querySelector(".num") || {}).textContent || "") })`);
    assert(got.name === "5" && got.squares.join() === "4,", says("a light is called by its clue's number, and its square prints none: " + JSON.stringify(got)));
  },
  async lengths(ev, says) {
    const got = await ev(`Promise.all(["select", "typing", "open"].map((m) => import("/web/app/" + m + ".js"))).then(([{ selectEntry }, { onKey }]) => {
      const lit = (n) => { selectEntry(S.entries[n], true); return S.cells.flat().filter((c) => c.el.matches(".hl, .sel")).map((c) => c.x + "," + c.y).join(" "); };
      const out = { two: lit(0), four: lit(1), names: S.entries.map((e) => clue(e.number + "-" + e.direction).querySelector(".clue-num").innerText).join(), num: at(0, 0).querySelector(".num").textContent };
      [..."1234"].forEach((key) => onKey({ key, preventDefault() {} }));
      return { ...out, row: S.cells[0].map((c) => c.letter).join("") };
    })`);
    assert(got.two === "0,0 1,0" && got.four === "0,0 1,0 2,0 3,0", says("each light is as long as its name says: " + JSON.stringify(got)));
    assert(got.names === "A2,A4,B4,a2,b2" && got.num === "A a" && got.row === "1234", says("called so in the list, and typed along: " + JSON.stringify(got)));
  },
  async lost(ev, says, width) {
    const got = await ev(`({ said: document.getElementById("puzzle-preamble").innerText, box: box(document.querySelector("#puzzle-preamble .clue-damaged")) })`);
    assert(got.said === "Three men, a [a word unreadable in print] baker and a smith, go in.", says("a lost word is said to be unreadable: " + got.said));
    assert(got.box[3] > got.box[1] && got.box[0] >= 0 && got.box[2] <= width, says("on the page: " + got.box));
  },
  async tables(ev, says, width) {
    const got = await ev(`(() => { const all = (s) => [...document.querySelectorAll("#puzzle-preamble" + s)], style = (e) => getComputedStyle(e).fontStyle;
      return { boxes: all(" table").map(box), italics: all(" i").map((e) => e.innerText + " " + style(e)).join(), base: style(all("")[0]), page: document.documentElement.scrollWidth,
        size: parseFloat(getComputedStyle(all(" td")[1]).fontSize), text: all("")[0].innerText }; })()`);
    assert(got.italics === "A italic,E italic,x italic,y italic" && got.base === "normal", says("words in italics stand out from the rest: " + JSON.stringify(got)));
    assert(got.boxes.length === 2 && got.boxes[0][3] <= got.boxes[1][1] && got.boxes.every((b) => b[0] >= 0 && b[2] <= width) && got.page <= width && got.size >= 11,
      says("both tables fit, one after the other: " + JSON.stringify(got)));
    assert(got.text.includes("11/18*") && got.text.trim().endsWith("* Found last.") && !got.text.includes("_"), says("asterisks are kept and no underscore shows: " + got.text));
  },
  async annexes(ev, says, width) {
    const got = await ev(`({ above: box(at(2, 0)), top: box(at(0, 2)), foot: box(at(0, 4)), below: box(at(4, 6)), art: box(document.querySelector("#grid svg.drawn path, #grid svg.drawn-behind path")),
      black: box(document.querySelectorAll("#grid .cell")[16]), clue: clue("1-across").innerText })`);
    assert(got.above[3] < got.top[1] && got.below[1] > got.foot[3] && got.below[2] <= width, says("the rows stand clear above and beneath, on the page: " + JSON.stringify(got)));
    assert(got.art.every((v, i) => (i < 2 ? v >= got.black[i] - 1 : v <= got.black[i] + 1)), says("the art stays on its black square: " + JSON.stringify(got)));
    assert(/DLM\s+One/.test(got.clue), says("a clue's kind stands before it: " + got.clue));
  },
  async blocks(ev, says) {
    const got = await ev(`({ across: [...document.querySelectorAll("#clues-across li")].map((li) => li.innerText.replace(/\\s+/g, " ").trim()).join("|"),
      down: [...document.querySelectorAll("#clues-down li")].map((li) => li.id.slice(5)).join(" "), joint: document.querySelector("#clue-1-offgrid .clue-num").innerText })`);
    assert(got.across === "1 First line|6 Second line (4,4)|5 Five (4)|7 Seven (4)", says("a block is a line for each number and one count: " + got.across));
    assert(got.down === "1-down 2-down 1-offgrid 3-down 4-down" && got.joint === "3/4", says("two clues run together stand once under both numbers: " + JSON.stringify(got)));
  },
  async headed(ev, says, width) {
    const got = await ev(`(async () => {
      (await import("/web/app/figures.js")).renderFigures();
      const [frame, head, room, clues] = [".grid-box", ".box-head", ".box-room", "#clues-across-h"].map((s) => box(document.querySelector(s)));
      return { frame, head, room, clues, last: box(at(7, 1)), said: document.querySelector(".box-head").textContent };
    })()`);
    assert(got.said === "True Title" && got.head[1] >= got.last[3] - 1 && got.head[3] <= got.room[1] + 1 && got.room[3] <= got.frame[3] + 1, says("the heading stands over the room: " + JSON.stringify(got)));
    assert(got.room[3] - got.room[1] >= 20 && got.room[2] - got.room[0] > 150 && got.frame[2] <= width && got.frame[3] <= got.clues[1], says("the room is wide enough to write in and covers nothing: " + JSON.stringify(got)));
  },
  async joined(ev, says) {
    const got = await ev(`(async () => {
      const [m, g] = await Promise.all(["select", "grid"].map((f) => import("/web/app/" + f + ".js"))), spot = (c) => c.x + "," + c.y;
      const go = (x, y, dir, step) => { S.pick = null; Object.assign(S.cur, { x, y, dir }); g.refreshGrid(); step(); return spot(S.cur); };
      const lit = (x, y, dir) => { go(x, y, dir, () => 0); return S.cells.flat().filter((c) => c.el.matches(".hl, .sel")).map(spot).join(" "); };
      const edge = (x, y) => { const s = getComputedStyle(at(x, y)); return [s.borderTopWidth, s.borderRightWidth, s.borderBottomWidth, s.borderLeftWidth].map(parseFloat).join(" "); };
      return { down: lit(1, 4, "down"), across: lit(3, 1, "across"), next: go(1, 4, "down", () => m.moveInEntry(1)), back: go(1, 0, "down", () => m.moveInEntry(-1)), stop: go(1, 1, "down", () => m.moveInEntry(1)),
        gap: go(4, 1, "across", () => m.advanceToGap(false)), arrow: go(4, 1, "across", () => m.moveSpatial(1, 0)), row: edge(0, 3) + "|" + edge(4, 3), column: edge(3, 0) + "|" + edge(3, 4), plain: edge(4, 1),
        outline: parseFloat(getComputedStyle(document.getElementById("grid")).borderTopWidth), nums: document.querySelectorAll("#grid .num").length, note: S.P.preamble || "" };
    })()`);
    assert(got.down === "1,0 1,1 1,3 1,4" && got.across === "0,1 1,1 2,1 3,1 4,1", says("a light is lit over the edge: " + JSON.stringify(got)));
    assert(got.next === "1,0" && got.back === "1,4" && got.stop === "1,1" && got.gap === "0,1" && got.arrow === "0,1", says("typing and the arrow keys go on over it, to the bar: " + JSON.stringify(got)));
    assert(got.row === "0 3 0 3|0 3 0 0" && got.column === "3 0 0 0|0 0 3 0" && got.plain.split(" ")[1] === "0" && got.outline <= 1, says("a bar on the edge stands at both its ends, and an edge without one is thin: " + JSON.stringify(got)));
    assert(got.nums === 0, says("no number shows"));
  },
  async shared(ev, says) {
    const lit = await ev(`(async () => {
      const [{ selectEntry }, { refreshClues }] = await Promise.all(["select", "clues"].map((m) => import("/web/app/" + m + ".js")));
      return ["3-down", "1-across", "4-across", "5-across"].map((id) => { selectEntry(S.byId[id]); refreshClues();
        return [...document.querySelectorAll(".clue-list li.active")].map((li) => li.id.slice(5)).join(" "); });
    })()`);
    assert(lit.join("|") === "1-across 4-across 3-down|1-across 3-down|4-across 3-down|5-across", says("a light that ends two answers is lit with both: " + lit.join("|")));
  },
  async dots(ev, says) {
    const got = await ev(`(() => {
      S.cells.flat().forEach((c) => { c.el.querySelector(".letter").textContent = "W"; });
      const el = at(3, 0), svg = el.querySelector(".dots"), style = getComputedStyle(svg), [l, t, r, b] = box(el), size = (n) => parseFloat(getComputedStyle(n).fontSize);
      const text = (n) => { const range = document.createRange(); range.selectNodeContents(n); return box(range); };
      // Each dot as the page draws it: the middle and half the width of its stroke, in tenths of the square.
      const dots = [...svg.querySelector("path").getAttribute("d").matchAll(/M([\\d.]+) ([\\d.]+)/g)].map((m) => [l + m[1] * (r - l) / 10, t + m[2] * (b - t) / 10]);
      return { square: [l, t, r, b], svg: box(svg), dots, half: parseFloat(style.strokeWidth) * (r - l) / 20, round: style.strokeLinecap, ink: style.stroke, taps: style.pointerEvents,
        num: text(el.querySelector(".num")), letter: text(el.querySelector(".letter")), size: size(el.querySelector(".letter")), one: at(1, 0).querySelector(".dots path").getAttribute("d"), none: !at(0, 0).querySelector(".dots") };
    })()`);
    const [top, foot] = got.dots, [l, t, r, b] = got.square, middle = (got.letter[1] + got.letter[3]) / 2;
    assert(got.none && got.one.split("M").length === 2 && got.dots.length === 2, says("a dot stands where the page has one: " + JSON.stringify(got)));
    assert(got.round === "round" && got.half >= 1.5 && got.taps === "none" && got.svg.every((v, i) => Math.abs(v - got.square[i]) < 1), says("it is round, large enough to see and takes no tap: " + got.half));
    assert(top[0] > (l + r) / 2 && top[1] < (t + b) / 2 && foot[0] < (l + r) / 2 && foot[1] > (t + b) / 2, says("one at the top right and one at the bottom left: " + JSON.stringify(got.dots)));
    // A capital is .72 of its font's size high, about the middle of its line.
    assert(top[1] + got.half <= middle - 0.36 * got.size + 1 && foot[1] - got.half >= middle + 0.36 * got.size - 1, says("clear of the letter: " + JSON.stringify(got)));
    assert(top[0] - got.half > got.num[2], says("and of the number: " + JSON.stringify(got)));
  },
};

shown(withPhone, PUZZLES, LOOKS);
