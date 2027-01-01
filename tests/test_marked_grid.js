/* What a paper prints on its grid that is no light, letter or bar (docs/PUZZLE_FORMAT.md `marked`, `dotted`).

     node tests/test_marked_grid.js

   A 3x2 grid whose last square is black: a text in that square and a dotted line under the first one are each drawn
   there and nowhere else, and without the keys the grid has neither. */
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const across = (number, y, solution) => ({ number, direction: "across", position: { x: 0, y }, length: solution.length,
                                           solution, clue: { text: "A clue" } });
const PUZZLE = { id: "test-1", dimensions: { cols: 3, rows: 2 }, bars: [".r.", "..."],
                 entries: [across(1, 0, "ABC"), across(2, 1, "DE")] };

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { refreshGrid, renderGrid } = await app("grid");
  function draw(keys) {
    S.P = { ...PUZZLE, ...keys };
    S.cur = { x: 0, y: 0, dir: "across" };
    buildModel();
    const cells = element("grid").children = [];
    renderGrid();
    const where = (test) => cells.map((el, i) => (test(el) ? i : -1)).filter((i) => i >= 0).join();
    const wearing = (cls) => where((el) => el.classList.contains(cls));
    return { size: cells.length, last: cells[5].innerHTML, marks: where((el) => /class="mark"/.test(el.innerHTML)),
             dots: [wearing("dot-r"), wearing("dot-b")].join("/"), bars: [wearing("bar-r"), wearing("bar-b")].join("/") };
  }

  const bare = draw({});
  check(bare.size === 6 && bare.marks === "" && bare.dots === "/" && bare.bars === "1/",
    "a grid with neither key draws its bars alone: " + JSON.stringify(bare));
  const drawn = draw({ marked: [{ x: 2, y: 1, text: "↘", black: true }], dotted: ["b..", "..."] });
  check(drawn.marks === "5" && drawn.last.includes("↘\uFE0E"),
    "a black square's text is drawn in it alone, as plain type: " + drawn.last);
  check(drawn.dots === "/0" && drawn.bars === "1/", "the dotted line is drawn under its square, and is no bar");
  // A bar printed dashed is drawn as a bar, and marked as one with breaks.
  draw({ dashedBars: [".r.", "..."] });
  const broken = element("grid").children.map((el) => ["bar-r", "cut-r", "cut-b"].filter((c) => el.classList.contains(c)).join("+"));
  check(broken.join("/") === "/bar-r+cut-r////", "a dashed bar is one of the bars, with its own look: " + broken.join("/"));
  draw({ marked: [{ x: 0, y: 0, stroke: "\\" }] });
  const struck = element("grid").children, wears = (el, cls) => el.className.split(" ").includes(cls);
  check(struck[0].innerHTML.includes('x1="0" y1="0" x2="10" y2="10"') && !wears(struck[0], "marked")
        && !/class="stroke"/.test(struck[1].innerHTML), "a stroke is drawn across its square alone, with no outline");
  // Two letters in a square the page prints split stand one in each half; one alone, or in another square, as ever.
  const letters = (stroke, typed) => {
    draw({ marked: [{ x: 0, y: 0, stroke, split: true }] });
    S.cells[0][0].letter = typed;
    refreshGrid();
    const span = S.cells[0][0].el.querySelector(".letter");
    return `${span.className}:${span.innerHTML || span.textContent}`;
  };
  check(letters("/", "AB") === "letter halves-up:<b>A</b><b>B</b>" && letters("\\", "AB") === "letter halves-down:<b>A</b><b>B</b>"
    && letters("/", "A") === "letter:A", "a split square has a letter in each half: " + letters("/", "AB") + " " + letters("/", "A"));
  check(letters("|", "AB") === "letter halves-beside:<b>A</b><b>B</b>" && element("grid").children[0].innerHTML.includes('x1="5" y1="0" x2="5" y2="10"')
    && letters("-", "AB") === "letter halves-over:<b>A</b><b>B</b>" && element("grid").children[0].innerHTML.includes('x1="0" y1="5" x2="10" y2="5"'),
    "a square is split upright or level too");
  draw({ marked: [{ x: 1, y: 0, circle: true }] });
  const ringed = element("grid").children;
  check(/<circle /.test(ringed[1].innerHTML) && !wears(ringed[1], "marked") && !/<circle /.test(ringed[0].innerHTML),
    "a circle is drawn in its square alone, with no outline");
  draw({ marked: [{ x: 1, y: 0, dots: ["across"] }, { x: 0, y: 1, dots: ["across", "down"] }] });
  const dotted = element("grid").children, dotsAt = (i) => ((/class="stroke dots".*?d="([^"]*)"/.exec(dotted[i].innerHTML) || [])[1] || "").split("M").length - 1;
  check(dotsAt(1) === 1 && dotsAt(3) === 2 && dotsAt(0) === 0 && !wears(dotted[1], "marked"), "a dot is drawn for each light the page gives one, with no outline");
  // The black square listed as a light of its own is boxed in; (1, 0) is crossed by an entry.
  const light = (x, y, solution) => ({ cells: [{ x, y }], solution });
  draw({ unclued: [light(2, 1, "F"), light(1, 0, "B")] });
  const shown = element("grid").children.map((el) => wears(el, "unclued"));
  check(!shown[5] && shown[1] && S.unclued[0][0].unclued && S.cells[1][2].el === element("grid").children[5],
    "a square in no entry is drawn unshaded and can still be typed in: " + shown);
  draw({ unclued: [light(2, 1, "F")], marked: [{ x: 2, y: 1, shaded: true }] });
  check(wears(element("grid").children[5], "shaded"), "unless the paper shades it");
  draw({ marked: [{ x: 1, y: 0, shaded: true }, { x: 2, y: 0, shaded: "unsure" }] });
  check(element("grid").children.slice(0, 3).map((el) => el.className.match(/shaded.*|$/)[0]).join("/") === "/shaded/shaded unsure",
    "a square that may be shaded is drawn apart from one that is");
  const all = [[0, 0], [1, 0], [2, 0], [0, 1], [1, 1]].map(([x, y]) => ({ x, y }));
  draw({ unclued: [{ cells: all, solution: "ABCDE" }] });
  check(!element("grid").children.some((el) => wears(el, "unclued")) && S.unclued[0].length === 5,
    "a light that reads the whole grid shades none of it");
  // Two black squares left blank and white: the line between them is not drawn, nor one on the grid's own edge.
  draw({ entries: [across(1, 0, "ABC"), across(2, 1, "D")], blank: ["...", ".oo"],
         drawn: [{ points: [[0, 0.5], [1.5, 2]], dashed: true }] });
  const [, , , , left, right] = element("grid").children;
  check(left.className === "cell block blank blank-t blank-l" && right.className === "cell block blank blank-t",
    "a blank area is edged where it meets the rest of the grid: " + [left.className, right.className]);
  check(element("grid").innerHTML.includes('<polyline class="dashed" points="0,0.5 1.5,2"'),
    "drawn lines are laid over the grid: " + element("grid").innerHTML);
  draw({ drawn: [{ points: [[0, 0.5], [1, 0.5]], arrow: true }] });
  check(/points="0,0.5 1,0.5".*points="0.781,0.62 1,0.5 0.781,0.38"/.test(element("grid").innerHTML),
    "an arrow has its head at the line's last point: " + element("grid").innerHTML);

  // Bars the page leaves to the solver: a tap draws one on the side nearest to it, and a second takes it off.
  const { figureKeys, toggleOwnBar } = await app("figures");
  draw({ barsToAdd: true });
  S.figureLetters = {};
  const tap = (x, y, left, top) => {
    S.cells[y][x].el.getBoundingClientRect = () => ({ left: 0, top: 0, width: 10, height: 10 });
    toggleOwnBar(S.cells[y][x], left, top);
    return S.figureLetters["bars-offgrid"];
  };
  const barred = (cls) => element("grid").children.map((el, i) => (el.classList.contains(cls) ? i : -1)).filter((i) => i >= 0).join();
  check(tap(0, 0, 9, 5) === "0,0r" && tap(1, 1, 5, 1) === "0,0r 1,0b" && barred("own-r") === "0" && barred("own-b") === "1",
    "a bar stands on the side tapped, the same one from either square: " + S.figureLetters["bars-offgrid"]);
  check(tap(1, 0, 1, 5) === "1,0b" && barred("own-r") === "", "and a tap from the other side takes it off");
  check([tap(0, 0, 5, 1), tap(0, 1, 1, 5), tap(1, 1, 9, 5), tap(1, 0, 9, 5)].every((s) => s === "1,0b"),
    "none on the grid's edge, beside a black square or over a printed bar");
  check(figureKeys().join() === "bars-offgrid", "they are saved");
  clearTimeout(S.saveTimer);  // the save itself is progress.js's
  // The bars of a solved page that left them to the solver (openGrid `solvedBars`) show at a square once it is revealed.
  draw({ bars: undefined, barsToAdd: true, openGrid: { way: "spans", solvedBars: ["r.+", "b.."] } });
  S.cells[0][2].revealed = true;
  refreshGrid();
  check(barred("bar-r") === "2" && barred("bar-b") === "2", "only the revealed square's bars are drawn: " + barred("bar-r") + "/" + barred("bar-b"));
  // Squares the page has the solver black out: a tap does, a second undoes it, and one left empty in the answers is black once revealed.
  const { toggleOwnBlock } = await app("figures");
  const black = () => element("grid").children.map((el, i) => (el.classList.contains("own-block") ? i : -1)).filter((i) => i >= 0).join();
  draw({ blocksToAdd: true, fullSquares: [{ x: 2, y: 0, empty: true }] });
  S.figureLetters = {};
  S.cells[0][0].letter = "A";
  toggleOwnBlock(S.cells[0][0]);
  toggleOwnBlock(S.cells[1][1]);
  check(black() === "0,4" && S.figureLetters["blocks-offgrid"] === "0,0 1,1" && figureKeys().join() === "blocks-offgrid",
    "a square tapped goes black and is saved: " + black());
  toggleOwnBlock(S.cells[0][0]);
  check(black() === "4" && S.cells[0][0].letter === "A", "a second tap makes it white, its letter still there");
  S.cells[0][2].revealed = true;
  refreshGrid();
  check(black() === "2,4", "a square with no letter in the answers is black once revealed: " + black());
  clearTimeout(S.saveTimer);
  S.figureLetters = {};
  draw({});
  check(!figureKeys().length, "and a page that leaves none has none");
  S.figureLetters = {};

  // Lines of crosses whose words go in as Morse (openGrid `morse`): one dot or dash a space, once the word fills its line.
  const { elementPaths } = await app("figures");
  const lined = draw({ openGrid: { way: "plain", morse: true }, unruled: "crosses", offGrid: "abcdefg".split("").map((label) => ({ label, clue: { text: "A clue" } })) });
  check(elementPaths().join() === "," && lined.size === 6 && /class="drawn elements"/.test(element("grid").innerHTML), "no word, no dot or dash");
  // Four upright lines of two spaces, then three level ones of three.
  const word = (k, typed) => { S.entries.find((e) => e.offGrid && e.number === k).typed = typed; };
  word(1, "A"); word(4, "S"); word(5, "O"); word(7, "R"); word(6, "RA");
  check(elementPaths().join("|") === "M0 0.5v0M0.5 2h0M2.5 2h0|M0 1.22v0.56M0.22 0h0.56M1.22 0h0.56M2.22 0h0.56M1.22 2h0.56",
    "each word that fills its line is drawn along it, from the top or the left, and one of another length is not: " + elementPaths().join("|"));
  draw({});
  check(!/elements/.test(element("grid").innerHTML), "no other grid has them");

  // The page's own numbers and names.
  const numbered = () => element("grid").children.filter((el) => /class="num"/.test(el.innerHTML)).length;
  draw({});
  const before = numbered();
  const hidden = draw({ noNumbers: true });
  check(before === 2 && numbered() === 0 && hidden.size === 6 && S.byId["1-across"].number === 1,
    "a grid the page prints no numbers in shows none, and its entries keep theirs: " + before + "/" + numbered());
  const edged = draw({ edgeLabels: { top: { labels: ["1", "", "<"], caption: "NORTH" }, left: { labels: ["A", "B"] } } });
  const html = element("grid").innerHTML;
  check(edged.size === 6 && html.includes('<div class="edge edge-top"><span>1</span><span></span><span>&lt;</span></div>')
        && html.includes('<div class="edge edge-top caption outer">NORTH</div>')
        && html.includes('<div class="edge edge-left"><span>A</span><span>B</span></div>') && !/edge-(right|bottom)/.test(html),
    "labels and a caption stand along the sides that have them, after the squares: " + html);
  draw({ edgeLabels: { top: { labels: ["10(3)", "", ""] }, left: { labels: ["10(1)", "8(4)"] } } });
  check(element("grid").innerHTML.includes('<span class="long">10(1)</span><span>8(4)</span>'), "a label longer than the room beside a row is said to be long");
  // The last square is in no light: with a text it is white and holds it, and its bars are drawn.
  const given = draw({ bars: [".rb", ".r."], marked: [{ x: 2, y: 1, text: "K" }] });
  const box = element("grid").children[5];
  check(box.className.split(" ").includes("given") && !wears(box, "block") && given.last.includes(">K<") && !S.cells[1][2],
    "a printed letter in a square of no light is drawn, and nothing is typed there: " + box.className);
  // So is a shaded one with nothing printed in it: the words of Listener 1405 go round such squares.
  draw({ marked: [{ x: 2, y: 1, shaded: true }] });
  const hollow = element("grid").children[5];
  check(wears(hollow, "given") && wears(hollow, "shaded") && !wears(hollow, "block") && !hollow.innerHTML && !S.cells[1][2],
    "a shaded square of no light is drawn shaded and empty: " + hollow.className);
});
