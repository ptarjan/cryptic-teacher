/* A puzzle whose clue lines are tied to no one light (looseClues).

     node tests/test_loose_clues.js

   The lines stand in a list of their own, under their headings, and one with no answer has no box. A light with no clue
   of its own is listed by name, and nothing on the page says which line it answers until it is right; then it shows the
   line, whose box fills itself. A puzzle without the flag is listed as before. */
"use strict";
const fs = require("fs");
const path = require("path");
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");
const FIXTURE = require("./fixtures/loose-clues.json");

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderClues, refreshClues } = await app("clues");
  const { checkSolvedEntries, gridDone, isEntrySolved, noHintsSolve } = await app("check");
  const { entryId, lineSquare, offGridEntries, shownName, slipNote } = await app("entry"), { renderScore } = await app("score"), { panelView } = await app("panelview");
  const { squareChars } = await app("text");
  const row = (id) => ["across", "down", "offgrid"].flatMap((d) => element("clues-" + d).children).find((li) => li.id === "clue-" + id);
  // refreshClues finds a row by its id, which this bare page does not know.
  const real = document.getElementById;
  document.getElementById = (id) => (/^clue-\d/.test(id) ? row(id.slice(5)) : real(id));
  const open = (puz) => {
    S.P = JSON.parse(JSON.stringify(puz));
    S.meta = { id: puz.id };
    S.pick = null;
    buildModel();
    ["across", "down", "offgrid"].forEach((d) => { element("clues-" + d).children = []; });
    renderClues();
  };
  const rows = () => element("clues-offgrid").children;
  const boxes = (li) => li.children.filter((c) => c.className === "offgrid-answer");
  const words = (id) => row(id).querySelector(".clue-text").innerHTML;
  const type = (id) => {
    const e = S.byId[id], across = e.direction === "across";
    [...e.solution].forEach((ch, i) => {
      S.cells[e.position.y + (across ? 0 : i)][e.position.x + (across ? i : 0)].letter = ch;
    });
    checkSolvedEntries();
    refreshClues();
  };

  open(FIXTURE);
  check(element("clues-offgrid-h").textContent === "Clues", "the lines are headed Clues");
  const order = rows().map((li) => li.className || li.id).join();
  check(order === "line-heading,clue-1-offgrid,clue-2-offgrid,clue-3-offgrid,line-heading,clue-4-offgrid,line-only",
    "headings and the line with no answer stand where they are printed: " + order);
  check(/Fives/.test(rows()[0].innerHTML) && />a</.test(rows()[1].innerHTML), "a heading and a line's name show");
  check(rows().filter((li) => boxes(li).length).length === 4 && !boxes(rows()[6]).length, "a noAnswer line has no box");
  check(boxes(rows()[1])[0].maxLength === 5 && boxes(rows()[3])[0].maxLength > 5,
    "a line printed with no count does not tell its length");
  check(offGridEntries(FIXTURE).length === 4, "a noAnswer line is no clue to solve");

  check(row("4-across").classList.contains("bare") && words("4-across") === "", "a light with no clue is listed by name only");
  check(panelView(S.byId["4-across"], [], null).silence === "loose", "its panel says the page ties no clue to it");
  type("4-across");
  check(/Works set to music/.test(words("4-across")) && !row("4-across").classList.contains("bare"),
    "once right it shows its line: " + words("4-across"));
  check(isEntrySolved(S.byId["1-offgrid"]) && S.byId["1-offgrid"].typed === "OPERA", "and the line is answered, its box filled");
  check(noHintsSolve(S.byId["1-offgrid"]), "a clean solve of the light is one of the line");
  check(!["1-down", "2-down", "3-down", "5-across"].some(words), "no other light says anything");
  renderScore();
  check(/<strong>1\/5<\/strong>/.test(element("scorebar").innerHTML), "a light and its line are one clue: " + element("scorebar").innerHTML);
  type("3-down");
  check(!isEntrySolved(S.byId["4-offgrid"]), "a line over two lights waits for both");
  type("5-across");
  check(isEntrySolved(S.byId["4-offgrid"]) && S.byId["4-offgrid"].typed === "TRADETITLE", "and is answered with the second");
  ["1-across", "1-down", "2-down"].forEach(type);
  check(gridDone(), "the grid right is the puzzle done, no box typed in");

  // An unsolved puzzle's line with no count: nothing says what a box would take.
  const unsolved = JSON.parse(JSON.stringify(FIXTURE));
  unsolved.offGrid.forEach((o) => { delete o.solution; });
  open(unsolved);
  check(!boxes(row("3-offgrid")).length && boxes(row("1-offgrid")).length === 1, "a line with neither answer nor count has no box");

  // A line whose two answers go in as one letter (openGrid value): the box says which comes first.
  open({ ...FIXTURE, openGrid: { way: "value" } });
  const both = boxes(row("3-offgrid"))[0];
  check(/8, then 4/.test(both.placeholder) && both.maxLength === 12, "the box asks for the longer answer first: " + both.placeholder);

  // A page that prints no grid (openGrid `built`): the page says the sheet is paper to work on, and says it of no other.
  check(/prints no grid/.test(slipNote({ ...FIXTURE, openGrid: { way: "plain", built: true } }))
    && !/prints no grid/.test(slipNote({ ...FIXTURE, openGrid: { way: "plain" } })), "a built grid's sheet is called a blank sheet, and no other grid is");
  // A line whose number counts no letters (openGrid split: how far its two parts differ in length): the box takes any answer.
  open({ ...unsolved, openGrid: { way: "split" } });
  const uncounted = boxes(row("1-offgrid"))[0];
  check(uncounted.maxLength === 30, "the box has room for more: " + uncounted.maxLength);

  // An openGrid's rows are no clues, and a line lights the squares it names (Listener 1242, 3341), not the row last stood in.
  const { selectEntry: pickLine, namedSquares } = await app("select");
  const blankLights = FIXTURE.entries.map((e) => ({ ...e, clue: { lines: [] } }));
  const labels = Array.from({ length: FIXTURE.dimensions.rows }, () => Array(FIXTURE.dimensions.cols).fill(""));
  const spot = (c) => c.x + "," + c.y, first1 = FIXTURE.entries[0].position;
  const last26 = FIXTURE.entries.map((e) => e.position).find((c) => spot(c) !== spot(first1));
  labels[first1.y][first1.x] = "1"; labels[last26.y][last26.x] = "26";
  open({ ...FIXTURE, openGrid: { way: "chess" }, squareLabels: labels, entries: blankLights,
         offGrid: FIXTURE.offGrid.map((o, i) => ({ ...o, label: i ? undefined : "K. 26-1" })) });
  pickLine(S.byId["1-offgrid"], true);
  const lit = namedSquares(S.pick).map(spot).join(" ");
  check(lit === `${spot(last26)} ${spot(first1)}` && spot(S.cur) === spot(last26),
    "a line names its squares and the cursor goes to the first: " + lit);
  check(!namedSquares(S.byId["2-offgrid"]).length, "a line with no number names none");
  // A line that names its first and last squares by the grid's edges lights those two.
  open({ ...FIXTURE, openGrid: { way: "touching" }, entries: blankLights, squareLabels: labels.map((r) => r.map(() => "")),
         offGrid: FIXTURE.offGrid.map((o, i) => (i ? o : { ...o, label: "B7-F9", starts: last26, ends: first1 })) });
  pickLine(S.byId["1-offgrid"], true);
  check(namedSquares(S.pick).map(spot).join(" ") === `${spot(last26)} ${spot(first1)}` && spot(S.cur) === spot(last26),
    "a line lights the squares its name gives by the edges");
  // Two diagrams, each numbered from 1 (openGrid `diagrams`): a line lights the number of its own; a piece's answer lights none.
  const twice = labels.map((r) => r.map(() => "")), wholeRow = (y) => ({ number: y + 1, direction: "across", position: { x: 0, y }, length: 5, clue: { lines: [] } });
  twice[0][1] = "1"; twice[1][3] = "1";
  open({ ...FIXTURE, squareLabels: twice, entries: [0, 1, 2, 3, 4].map(wholeRow),
         openGrid: { way: "strips", diagrams: [{ heading: "A", rows: 1 }, { heading: "B", rows: 4 }], pieces: { heading: "Pieces", words: "" } },
         offGrid: ["A", "B", "Pieces"].map((heading) => ({ heading, label: "1", clue: { text: "Fit", enumeration: "3" } })) });
  const inEach = ["1-offgrid", "2-offgrid", "3-offgrid"].map((id) => { pickLine(S.byId[id], true); return namedSquares(S.pick).map(spot).join(" "); });
  check(inEach.join("|") === "1,0|3,1|", "each diagram's line lights its own number: " + inEach.join("|"));
  // Lines that run right or down from their numbers (openGrid `heading`): the squares a count gives are lit, and typing goes
  // down for a line of the Down list.
  const { onCellClick, moveSpatial, downSquares } = await app("select"), { typeLetter, backspace } = await app("typing");
  const names = labels.map((r) => r.map(() => ""));
  names[0][0] = "1"; names[0][2] = "2";
  const rowsOnly = Array.from({ length: 5 }, (_, y) => ({ number: y + 1, direction: "across", position: { x: 0, y }, length: 5, clue: { lines: [] } }));
  const heads = { ...FIXTURE, openGrid: { way: "heading" }, squareLabels: names, entries: rowsOnly, offGrid: [
    { heading: "Across", label: "1", clue: { text: "Fit", enumeration: "2,1" } }, { heading: "Down", label: "2", clue: { text: "Warn", enumeration: "4" } },
    { heading: "Set A", label: "a", clue: { text: "Somewhere", enumeration: "3" } }] };
  const lighted = (id) => { pickLine(S.byId[id], true); return namedSquares(S.pick).map(spot).join(" "); };
  open(heads);
  check(lighted("1-offgrid") === "0,0 1,0 2,0" && S.cur.dir === "across", "an across line's squares: " + lighted("1-offgrid"));
  check(!lighted("3-offgrid"), "a line with no number has none");
  check(lighted("2-offgrid") === "2,0 2,1 2,2 2,3" && S.cur.dir === "down", "a down line's: " + lighted("2-offgrid"));
  S.pick = null;
  ["A", "B"].forEach(typeLetter);
  check(S.cells[0][2].letter + S.cells[1][2].letter === "AB" && spot(S.cur) === "2,2", "typing goes down the column: " + spot(S.cur));
  backspace();
  check(!S.cells[1][2].letter && spot(S.cur) === "2,1", "and backspace up it: " + spot(S.cur));
  check(downSquares().length === 5, "the column is lit while it is typed");
  onCellClick(S.cells[1][2]);
  check(S.cur.dir === "across" && !downSquares().length, "a second tap on the square turns along the row");
  moveSpatial(0, 1);
  check(S.cur.dir === "down" && spot(S.cur) === "2,2", "the down arrow turns down");
  open({ ...heads, bars: [".....", "..b..", ".....", ".....", "....."] });
  check(lighted("2-offgrid") === "2,0", "a count that does not fit before a bar lights the number alone: " + lighted("2-offgrid"));
  check(downSquares().map(spot).join(" ") === "2,0 2,1", "and typing stops there");
  const twins = { ...heads, offGrid: [heads.offGrid[0], { label: "1", clue: { text: "Suit", enumeration: "4" } }, { ...heads.offGrid[1], label: "1" }] };
  open({ ...twins, openGrid: { way: "heading", pairs: true } });
  check(lighted("1-offgrid") === "0,0" && lighted("2-offgrid") === "0,0", "two clues whose answers make one entry light its number alone");
  check(lighted("3-offgrid") === "0,0 0,1 0,2 0,3", "the down clue of that number has its squares: " + lighted("3-offgrid"));
  open({ ...heads, openGrid: { way: "heading", moved: true } });
  check(lighted("2-offgrid") === "2,0" && lighted("1-offgrid") === "0,0 1,0 2,0", "a down answer that may be moved lights its number alone");
  open({ ...heads, fullSquares: [] });
  check(lighted("2-offgrid") === "2,0", "as does one whose squares may take two letters");
  open({ ...heads, blocksToAdd: true });
  check(lighted("2-offgrid") === "2,0", "or one whose squares the solver may black out");
  open({ ...FIXTURE, openGrid: { way: "chess" }, squareLabels: labels, entries: blankLights,
         offGrid: FIXTURE.offGrid.map((o, i) => ({ ...o, label: i ? undefined : "K. 26-1" })) });
  renderScore();
  check(/<strong>0\/4<\/strong>/.test(element("scorebar").innerHTML), "only the lines are counted: " + element("scorebar").innerHTML);

  // A line named by a row or column of the page (openGrid edge) lights all of it, by the name at the grid's edge, the one printed
  // in its first square, or its count where the page prints none; and one whose row the page leaves to the solver, nothing.
  const flat = (cols, rows, keys, lines) => {
    const across = Array.from({ length: rows }, (_, y) => ({ number: y + 1, direction: "across", position: { x: 0, y }, length: cols, clue: { lines: [] } }));
    open({ ...FIXTURE, dimensions: { cols, rows }, bars: undefined, entries: across, squareLabels: Array.from({ length: rows }, () => Array(cols).fill("")),
           offGrid: lines.map(([label, heading]) => ({ label, ...(heading ? { heading } : {}), clue: { text: "A clue", enumeration: "2" } })), ...keys });
    return lines.map((_, i) => namedSquares(S.byId[`${i + 1}-offgrid`]).map(spot).join(" "));
  };
  const edges = { bottom: { labels: ["A", "B", "C"] }, right: { labels: ["Z", "Y"] } };
  const byEdge = flat(3, 2, { openGrid: { way: "edge", order: "any" }, edgeLabels: edges }, [["B"], ["Y"], ["Y"], ["Q"]]);
  check(byEdge.join("|") === "1,0 1,1|0,1 1,1 2,1|0,1 1,1 2,1|", "a line lights the row or column of its letter: " + byEdge.join("|"));
  const bySquare = flat(2, 3, { openGrid: { way: "edge", order: "printed" }, bars: ["..", ".b", ".."], edgeLabels: { left: { labels: ["1", "2", "3"] } },
    squareLabels: [["", "a"], ["", ""], ["", ""]] }, [["2", "Rows"], ["a", "Down (prime)"]]);
  check(bySquare.join("|") === "0,1 1,1|1,0 1,1", "or from the square that prints its name to the bar: " + bySquare.join("|"));
  pickLine(S.byId["2-offgrid"], true);
  check(spot(S.cur) === "1,0" && S.cur.dir === "down", "and typing goes the way the line runs: " + S.cur.dir);
  const corner = flat(2, 2, { openGrid: { way: "edge", order: "printed", whole: true }, bars: ["r.", ".."], squareLabels: [["1 A", "B"], ["2", ""]] },
    [["1", "Across"], ["2"], ["A", "Down"], ["B"]]);
  check(corner.join("|") === "0,0 1,0|0,1 1,1|0,0 0,1|1,0 1,1", "or two names in the first square, its row's and its column's: " + corner.join("|"));
  const byCount = flat(3, 2, { openGrid: { way: "edge", order: "first", wraps: true } }, [["1", "Across"], ["1"], ["2"], ["3", "Down"]]);
  check(byCount.join("|") === "0,0 1,0 2,0||0,1 1,1 2,1|2,0 2,1", "or of its count, a second clue under a name none: " + byCount.join("|"));
  // a page whose answers go on over the edge (openGrid `wraps`): so does typing, and backspace
  const typeOver = (openGrid, x, y, dir) => {
    flat(3, 2, { openGrid }, [["1", "Across"], ["2", "Down"]]);
    S.pick = null;
    Object.assign(S.cur, { x, y, dir });
    typeLetter("A");
    const on = spot(S.cur);
    backspace();
    return on + " " + spot(S.cur);
  };
  check(typeOver({ way: "plain", wraps: true }, 2, 1, "across") === "0,1 2,1", "a row goes on at its start");
  check(typeOver({ way: "plain", wraps: true }, 1, 1, "down") === "1,0 1,1", "and a column at its top");
  const on = { way: "edge", order: "printed", runsOn: true };
  check(typeOver(on, 2, 0, "across") === "0,1 2,0", "or a row goes on in the next");
  check(typeOver(on, 0, 1, "down") === "1,0 0,1", "and a column in the next");
  check(typeOver(on, 2, 1, "across") === "2,1 2,1", "but the last in none");
  check(typeOver({ ...on, wraps: true }, 2, 1, "across") === "0,0 2,1", "unless the page says it goes on to the first");
  check(typeOver({ way: "plain" }, 2, 1, "across") === "2,1 2,1", "but not on a page that does not say so");
  const planner = flat(2, 3, { openGrid: { way: "edge", order: "any", plain: "across", whole: true }, bars: ["..", "bb", ".."],
    squareLabels: [["7", "8"], ["", ""], ["", ""]] }, [["", "Across"], ["7"], ["8", "Down"], ["8"]]);
  check(planner.join("|") === "||1,0 1,1 1,2|1,0 1,1 1,2", "a name over a whole column, past a bar, and a list that names no row: " + planner.join("|"));
  const parted = flat(5, 1, { openGrid: { way: "edge", order: "any", across: [0, 0, 2, 1], down: [3, 0, 2, 1] } }, [["1", "Across"], ["2", "Down"]]);
  check(parted.join("|") === "0,0 1,0|4,0", "each list in its own diagram: " + parted.join("|"));
  const cited = flat(3, 2, { openGrid: { way: "sum" }, edgeLabels: { left: { labels: ["S", "H"] } } }, [["2S-H"], ["H1-2"], ["Q"]]);
  check(cited.join("|") === "1,0 1,1|0,1 1,1|", "a line lights the squares it cites: " + cited.join("|"));
  pickLine(S.byId["1-offgrid"], true);
  check(spot(S.cur) === "1,0" && boxes(row("1-offgrid"))[0].maxLength === 30, "and its word, which goes in no square, has a box");

  // The list of lines is given the width only where the lights are names alone (not in Listener 4050).
  const wide = () => element("offgrid-section").classList.contains("loose");
  open({ ...FIXTURE, entries: blankLights });
  check(wide(), "lights that are names alone leave the lines the width");
  open({ ...FIXTURE, entries: blankLights.map((e, i) => (i ? e : { ...e, clue: { text: "Words", enumeration: "5" } })) });
  check(!wide(), "lights with clues of their own share it");

  // A numerical's sums, tied to no light. open.js sets the phone's digit keypad off the same flag (`numeric`).
  open({ ...FIXTURE, numeric: true, entries: FIXTURE.entries.map((e) => ({ ...e, solution: "12345", clue: { lines: [] } })),
         offGrid: [{ label: "1", noAnswer: true, clue: { text: "(D, M, q')" } }] });
  check(rows().length === 1 && /D, M, q/.test(rows()[0].querySelector(".clue-text").innerHTML || rows()[0].innerHTML), "a sum shows");
  check(!boxes(rows()[0]).length && !element("offgrid-section").classList.contains("hidden"), "with no box, though none is a clue to solve");
  check(squareChars("a1b2") === "12", "and the squares take digits only");
  check(/"inputmode", S\.P\.numeric \? "numeric"/.test(fs.readFileSync(path.join(__dirname, "../web/app/open.js"), "utf8")),
    "and the phone's digit keypad comes up");

  // A light the page prints no number for (`unnumbered`): the number filed for it is ours and shown nowhere.
  const { renderHintPanel } = await app("panel"), { selectEntry } = await app("select");
  const named = (id) => { selectEntry(S.byId[id], true); renderHintPanel(); return element("hint-clue").innerHTML; };
  open({ ...FIXTURE, entries: FIXTURE.entries.map((e) => (e.number === 5 ? { ...e, unnumbered: true } : e)) });
  check(!/clue-num/.test(row("5-across").innerHTML) && !/entry-tag|5A/.test(named("5-across")),
    "a light printed with no number has none in the list or the panel: " + named("5-across"));
  check(/clue-num">4</.test(row("4-across").innerHTML) && /entry-tag">4A</.test(named("4-across")),
    "and a numbered one beside it keeps its own: " + named("4-across"));

  // Which line a light answers is asked only where the lines are entered.
  const silence = (offGrid) => { open({ ...FIXTURE, offGrid, entries: blankLights }); named("4-across"); return element("hint-body").innerHTML; };
  check(/which of the lines/.test(silence(FIXTURE.offGrid)), "a light is said to answer one of the lines");
  check(/prints no clue for this light/.test(silence(FIXTURE.offGrid.map((o) => ({ ...o, notEntered: true })))),
    "but not one of lines that are never entered");

  // The mark a page prints at each clue's number, saying of what type it is (`typeMark`): in the list and the panel.
  const typed = FIXTURE.entries.map((e) => (e.number === 5
    ? { ...e, clue: { text: "Bare rigid strengthener", enumeration: "5", typeMark: "DLM" } } : e));
  open({ ...FIXTURE, entries: typed, offGrid: FIXTURE.offGrid.map((o) => ({ ...o, clue: { ...o.clue, typeMark: "RL" } })) });
  check(/^<b class="type-mark">DLM<\/b> /.test(words("5-across")) && />DLM</.test(named("5-across")),
    "a clue's type mark shows before its words: " + words("5-across"));
  check(/^<b class="type-mark">RL<\/b> /.test(words("1-offgrid")), "and a line's: " + words("1-offgrid"));

  // A note the page prints after a clue's count (`countNote`): in the list and the panel, after the count.
  open({ ...FIXTURE, entries: FIXTURE.entries.map((e) => (e.number === 5
    ? { ...e, clue: { text: "Bare rigid strengthener", enumeration: "5", countNote: "[Shortest spelling.]" } } : e)) });
  check(/\(5\).*\[Shortest spelling\.\]/.test(words("5-across")) && /\[Shortest spelling\.\]/.test(named("5-across")),
    "a clue's note shows after its count: " + words("5-across"));
  check(!/clue-note/.test(words("4-across")), "and a clue with none shows none");

  // A light the page lets run either of two ways (`otherCells`) says so beside its clue.
  open({ ...FIXTURE, entries: FIXTURE.entries.map((e) => (e.number === 5 ? { ...e, otherCells: [{ x: 0, y: 0 }] } : e)) });
  check(/either of two ways/.test(words("5-across")) && !/either of two ways/.test(words("4-across")), "a light of two ways says so: " + words("5-across"));

  // A clue printed in bold keeps it in the list and the panel, its count apart; the others stay plain.
  open({ ...FIXTURE, entries: FIXTURE.entries.map((e) => (e.number === 5
    ? { ...e, clue: { text: "Bare rigid strengthener", enumeration: "5", bold: true } } : e)) });
  check(/<b class="clue-bold">Bare rigid strengthener<\/b>/.test(words("5-across")) && /clue-bold/.test(named("5-across")),
    "a clue printed in bold shows so: " + words("5-across"));
  check(!/clue-bold/.test(words("4-across")), "and a plain one does not");

  // Lines the page prints under a numbered clue (`after`, Listener 1589) are listed there, in the order printed.
  const [first, second] = FIXTURE.offGrid;
  open({ ...FIXTURE, offGrid: [{ clue: first.clue, solution: first.solution, after: "1-across" },
    { clue: second.clue, solution: second.solution, after: "1-across" }, ...FIXTURE.offGrid.slice(2)] });
  const under = element("clues-across").children.map((li) => li.id).join();
  check(under.startsWith("clue-1-across,clue-1-offgrid,clue-2-offgrid,clue-4-across"), "a line stands under its clue: " + under);
  check(rows().map((li) => li.className || li.id).join() === "clue-3-offgrid,line-heading,clue-4-offgrid,line-only",
    "and the others in the list of lines");
  check(boxes(row("1-offgrid")).length === 1, "with its box");

  // The panel names a light as the page does: by its number alone where every clue is a line under no Across or Down.
  const bare = FIXTURE.entries.map((e) => ({ ...e, clue: { lines: [] } }));
  const shown = () => FIXTURE.entries.map((e) => shownName(S.byId[e.number + "-" + e.direction])).join();
  open({ ...FIXTURE, entries: bare });
  check(shown() === "1A,4,5,1D,2,3", "plain numbers, but for a number that starts a light each way: " + shown());
  open({ ...FIXTURE, entries: bare, offGrid: FIXTURE.offGrid.map((o, i) => (i ? o : { ...o, heading: "ACROSS" })) });
  check(shown() === "1A,4A,5A,1D,2D,3D", "a list headed Across keeps the letters: " + shown());
  open({ ...FIXTURE, entries: bare, offGrid: FIXTURE.offGrid.map((o, i) => (i ? o : { ...o, clue: { text: "4A: Works" } })) });
  check(shown() === "1A,4A,5A,1D,2D,3D", "and lines that name their lights so: " + shown());

  // Without the flag: Genius 280's kind of off-grid clue.
  const plain = { ...FIXTURE, entries: FIXTURE.entries.map((e) => ({ ...e, clue: { text: "Words", enumeration: "5" } })),
                  offGrid: [{ clue: { text: "Below the grid", enumeration: "3" }, solution: "CAT" }] };
  delete plain.looseClues;
  open(plain);
  check(element("clues-offgrid-h").textContent === "Off the grid" && rows().length === 1 && boxes(rows()[0])[0].maxLength === 3
    && !/clue-num/.test(rows()[0].innerHTML), "an off-grid clue is listed as before");

  // A line whose printed label names its lights: shown at them from the start, listed once, and typed in the grid.
  open({ ...FIXTURE, offGrid: FIXTURE.offGrid.map((o, k) => (k !== 3 ? o
    : { ...o, label: "3 and 5", answers: 2, lights: [["3-down"], ["5-across"]] })) });
  refreshClues();
  check(!row("3-down") && !row("5-across") && !!row("4-across"), "its lights have no row of their own, the others keep theirs");
  check(!boxes(row("4-offgrid")).length && row("4-offgrid").children.some((c) => c.className === "to-lights" && c.children.length === 2),
    "the line has a way to each light and no box");
  check(!isEntrySolved(S.byId["4-offgrid"]), "it is not solved yet");
  type("3-down"); type("5-across");
  check(isEntrySolved(S.byId["4-offgrid"]), "and is once both are in");
  const goes = (at) => lineSquare(S.byId["4-offgrid"], at), size = S.byId["3-down"].length;
  check(entryId(goes(0)[0]) === "3-down" && goes(0)[1] === 0 && entryId(goes(size)[0]) === "5-across", "its letters go along its lights in turn");
  // Listener 1583's "2U": the line reads the light from its far end, and the grid holds it from its number.
  open({ ...FIXTURE, offGrid: FIXTURE.offGrid.map((o, k) => (k !== 3 ? o
    : { ...o, label: "3U, 5", answers: 2, lights: [["3-down"], ["5-across"]], backwards: ["3-down"] })) });
  check(entryId(goes(0)[0]) === "3-down" && goes(0)[1] === size - 1 && goes(size)[1] === 0, "one it reads backwards from its far end");

  // Clues under the page's own headings (clueGroups), in its order.
  const lists = () => ["across", "down"].map((d) => element("clues-" + d).children
    .map((li) => (li.className === "line-heading" ? li.innerHTML
      : (/clue-num">([^<]*)/.exec(li.innerHTML) || [])[1])).join(" "));
  const headed = { ...plain, offGrid: [] };
  open({ ...headed, clueGroups: [{ heading: "THEMATIC ACROSS", lights: ["4-across"] },
    { heading: "ACROSS", lights: ["1-across", "5-across"] }, { heading: "DOWN", lights: ["1-down", "2-down", "3-down"] }] });
  check(lists().join("|") === "4 ACROSS 1 5|1 2 3" && element("clues-across-h").textContent === "THEMATIC ACROSS"
    && element("clues-down-h").textContent === "DOWN", "groups stand under their headings, the downs in their column: " + lists().join("|"));
  open({ ...headed, clueGroups: [{ heading: "TURN 1", lights: ["1-down", "5-across", "2-down"] },
    { heading: "TURN 2", lights: ["4-across", "1-across", "3-down"] }] });
  check(lists().join("|") === "1d 5 2 TURN 2 4 1a 3|" && element("clues-down-section").classList.contains("hidden"),
    "groups of both ways are one list, a number of two lights saying which: " + lists().join("|"));
  check(S.entries.map((e) => e.number + e.direction[0]).join() === "1d,5a,2d,4a,1a,3d", "and Tab goes down that list");
  open(headed);
  check(lists().join("|") === "1 4 5|1 2 3" && element("clues-across-h").textContent === "Across"
    && element("clues-down-h").textContent === "Down", "without them the lists are as before: " + lists().join("|"));
  check(shown() === "1A,4A,5A,1D,2D,3D", "and the names too: " + shown());
  open({ ...headed, clueGroups: [{ lights: ["1-down", "5-across", "2-down", "4-across", "1-across", "3-down"] }] });
  check(shown() === "1A,4,5,1D,2,3", "one group with no heading: " + shown());

  // A lettered clue whose answer goes in squares that make no light (Listener 3197): the app lights them.
  open({ ...plain, squareLabels: undefined, offGrid: [{ label: "A", clue: { text: "Mixed up", enumeration: "3" }, cells: [{ x: 2, y: 0 }, { x: 2, y: 1 }, { x: 2, y: 2 }], jumbled: true }] });
  const own = S.byId["1-offgrid"];
  check(own.length === 3 && own.jumbled && namedSquares(own).map((c) => c.x + "," + c.y).join(" ") === "2,0 2,1 2,2",
    "a line's own squares are the ones lit: " + JSON.stringify(own.ownSquares));
  pickLine(own, true);
  const { onKey } = await app("typing"), key = (k) => onKey({ key: k, preventDefault() {} });
  ["x", "y", "z"].forEach(key);
  check([0, 1, 2].map((y) => S.cells[y][2].letter).join("") === "XYZ" && S.cur.dir === "down", "and typing goes down them: " + S.cur.dir);
  key("ArrowUp");
  check(!S.pick && S.cur.y === 1, "an arrow hands the clue back to the cursor's light");

  // A cube of a page of their nets (Listener 2419): one letter of its word is on a face the page leaves out.
  open({ ...plain, squareLabels: undefined, offGrid: [{ label: "1", clue: { text: "Mixed up" }, cells: [{ x: 2, y: 0 }, { x: 2, y: 1 }], jumbled: true, unseen: 1 }] });
  check(S.byId["1-offgrid"].length === 3 && namedSquares(S.byId["1-offgrid"]).length === 2, "a face unseen counts a letter and lights no square");

  // A page of a diagram and a preamble: the preamble stands in the clue list, over the lights' names.
  open({ id: "listener-1", dimensions: { rows: 1, cols: 3 }, lightPaths: "line", noClueList: true, numeric: true, preamble: "Read it round.",
    board: { shape: "round" }, squareLabels: [["A", "", "B"]], entries: [{ number: 1, direction: "across", label: "A", position: { x: 0, y: 0 }, length: 3,
      clue: { lines: [] }, solution: null }] });
  const listed = element("clues-across").children;
  check(/Read it round/.test(listed[0].innerHTML) && listed[1].id === "clue-1-across" && />A</.test(listed[1].innerHTML) && listed.length === 2,
    "a page with no clue shows its preamble and its lights");
  check(element("clues-down-section").classList.contains("hidden") && element("offgrid-section").classList.contains("hidden"), "and no other list");
});
