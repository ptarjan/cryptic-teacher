// The grid and entries of the open puzzle, built from its file.
import { S } from "./state.js";
import { buildLeaderOf, entryId, expandEntries, fits, legsByClue, offGridEntries, partOf, placeOf, spareHubs, squareAt } from "./entry.js";
import { wayOf } from "./cube.js";
import { refreshAll } from "./open.js";

  export function forEachCell(fn) {
    for (let y = 0; y < S.P.dimensions.rows; y++)
      for (let x = 0; x < S.P.dimensions.cols; x++)
        if (S.cells[y][x]) fn(S.cells[y][x]);
  }

  // ---------- build model ----------
  export function buildModel() {
    const { rows, cols } = S.P.dimensions;
    S.cells = Array.from({ length: rows }, () => Array(cols).fill(null));
    const DIR_ORDER = { across: 0, down: 1, offgrid: 2 };
    // Clues under the page's own headings (clueGroups) go in its order, which Tab follows too; any other stands after.
    const printed = (S.P.clueGroups || []).flatMap((g) => g.lights || []);
    const place = (e) => (printed.indexOf(e.base || entryId(e)) + 1) || printed.length + 1;
    S.entries = expandEntries(S.P.entries).concat(offGridEntries(S.P)).sort((a, b) =>
      place(a) - place(b) || DIR_ORDER[a.direction] - DIR_ORDER[b.direction] || placeOf(a) - placeOf(b));
    S.byId = {};
    S.entries.forEach((e) => { S.byId[entryId(e)] = e; });
    S.leaderOf = buildLeaderOf(S.entries);
    S.holders = new Map(S.entries.map((e) => [e, S.byId[S.leaderOf[entryId(e)]] || e]));
    S.legs = legsByClue(S.entries, S.leaderOf);
    S.entries.forEach((e) => {
      if (e.vid || e.offGrid) return;
      for (let i = 0; i < e.length; i++) {
        const { x, y } = squareAt(e, i);
        if (!S.cells[y][x]) S.cells[y][x] = { x, y, sol: null, num: null, across: null, down: null, letter: "", wrong: false, revealed: false };
        const c = S.cells[y][x];
        // A square two answers of one direction share (sharedLights) lists them both; sharedPick in select.js says
        // which it means.
        const way = wayOf(e);
        if (c[way] && c[way] !== entryId(e)) {
          c.shares = c.shares || {};
          (c.shares[way] = c.shares[way] || [c[way]]).push(entryId(e));
        } else c[way] = entryId(e);
        if (i === 0) c.num = c.num || e.number;
        if (e.solution) c.sol = partOf(e, i);
      }
    });
    // Unclued lights own their squares as entries do, but are walked by their listed cells.
    S.unclued = (S.P.unclued || []).map((u, n) => u.cells.map(({ x, y }, i) => {
      if (!S.cells[y][x]) S.cells[y][x] = { x, y, sol: null, num: null, across: null, down: null, letter: "", wrong: false, revealed: false };
      const c = S.cells[y][x];
      if (c.light === undefined) c.light = n;
      c.unclued = true;
      c.sol = c.sol || (u.solution ? partOf(u, i) : null);
      return c;
    }));
    spareHubs(S.P).forEach(({ x, y }) => {
      if (!S.cells[y][x]) S.cells[y][x] = { x, y, sol: null, num: null, across: null, down: null, letter: "", wrong: false, revealed: false };
      S.cells[y][x].spare = true;   // no count of the squares to fill takes it in: most stay empty
    });
    // Squares in no entry (boxed in on all sides) are printed white: only `marked` shades them. So is a light that reads
    // the whole grid (Listener 1223's rows): shading every square would tell none from another.
    const white = S.cells.flat().filter(Boolean).length;
    S.unclued.forEach((l) => {
      if (l.length === white || l.every((c) => !c.across && !c.down)) l.forEach((c) => { c.boxed = true; });
    });
    (S.P.marked || []).forEach(({ x, y, text, shaded, stroke, split, circle, dots }) => {
      const c = S.cells[y] && S.cells[y][x];
      if (!c) return;
      // A mark with none of these keys is an outline.
      if (text) c.mark = text;
      if (shaded) c.shaded = shaded;
      if (stroke) c.stroke = stroke;
      if (split) c.split = true;
      if (circle) c.circle = true;
      if (dots) c.dots = dots;
      if (!text && !shaded && !stroke && !circle && !dots) c.marked = true;
    });
    // Nothing on the page says which squares these are.
    (S.P.fullSquares || []).forEach((f) => {
      const c = S.cells[f.y][f.x];
      c.full = f;
      if (!f.slip) c.sol = f.holds || "";
    });
    applyPrinted();
  }

  // Whether what is typed in square c is right, where the light asking wants `letters` there.
  export const rightIn = (c, letters) => fits(c.letter, letters, c.full, S.P);

  export function applyPrinted() {
    (S.P.printed || []).forEach(({ x, y, letter }) => {
      const c = S.cells[y] && S.cells[y][x];
      if (!c) return;
      c.printed = true; c.sol = c.sol || letter;
      c.letter = letter; c.wrong = false; c.revealed = false;
    });
  }

  // The unclued light the cursor is walking: only on a square no entry covers, since a shared square is reached
  // through its entry.
  export function currentLight() {
    const c = S.cells[S.cur.y] && S.cells[S.cur.y][S.cur.x];
    if (!c || c.across || c.down || c.light === undefined) return null;
    return S.unclued[c.light];
  }
  export function stepLight(delta) {
    const light = currentLight();
    if (!light) return;
    const i = light.findIndex((c) => c.x === S.cur.x && c.y === S.cur.y);
    const c = light[Math.min(light.length - 1, Math.max(0, i + delta))];
    S.cur.x = c.x; S.cur.y = c.y;
  }
  export function selectLight(light) {
    S.hintFocus = null;
    const c = light.find((q) => !q.letter && !q.across && !q.down)
      || light.find((q) => !q.across && !q.down) || light[0];
    S.cur.x = c.x; S.cur.y = c.y;
    if (!c.across && !c.down) S.cur.dir = "across";
    else if (!c[S.cur.dir]) S.cur.dir = c.across ? "across" : "down";
    refreshAll();
  }
  // A square no source answered counts once it is filled.
  export const uncluedSolved = () => S.unclued.every((l) => l.every((c) => (c.sol ? rightIn(c, c.sol) : !!c.letter)));
