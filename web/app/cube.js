// A grid in parts that is a cube (`solid`): the layers of one, with lights that run through them, or its six faces laid out flat.
// tools/cube.py has the rules. Also the third way lights run on a board of hexagons (`board.third`, tools/third_way.py), kept as a
// cube's through lights are.
import { S } from "./state.js";

  const partAt = (x, y) => (S.P.numberedParts || []).findIndex((p) => x >= p.x && x < p.x + p.cols && y >= p.y && y < p.y + p.rows);
  export const layered = () => S.P.solid === "layers";
  // What the page calls its third way: "Through" on a cube's layers, "Up" on a board of hexagons, or nothing.
  const thirdWay = () => (layered() ? "Through" : (S.P.board || {}).third);
  // The way a light runs, and the slot of a square (S.cells) that names it: "through" for one that goes the third way, whose
  // `direction` in the file is "down", under a number of ours.
  export const wayOf = (e) => (thirdWay() && e.cells && (e.label || "").endsWith(` ${thirdWay()}`) ? "through" : e.direction);
  const LIGHT_WAYS = ["across", "down", "through"];
  // The ways the lights of square c run, `from` first and the rest in turn; the next one a tap goes on to.
  export const waysAt = (c, from) => {
    const at = Math.max(0, LIGHT_WAYS.indexOf(from));
    return [...LIGHT_WAYS.slice(at), ...LIGHT_WAYS.slice(0, at)].filter((way) => c[way]);
  };
  export const nextWay = (c, from) => waysAt(c, from).find((way) => way !== from);

  // The square `delta` layers on from (x, y), or null.
  export function layerOn(x, y, delta) {
    const parts = S.P.numberedParts, k = layered() ? partAt(x, y) : -1, to = k >= 0 && parts[k + delta];
    return to ? (S.cells[to.y + y - parts[k].y] || [])[to.x + x - parts[k].x] || null : null;
  }

  // The face beyond a side of one whose columns, rows and front point `right`, `down` and `out`.
  const reversed = (v) => v.map((k) => -k);
  const FOLDS = {
    right: ([right, down, out]) => [reversed(out), down, right], left: ([right, down, out]) => [out, down, reversed(right)],
    down: ([right, down, out]) => [right, reversed(out), down], up: ([right, down, out]) => [right, out, reversed(down)],
  };
  // [[[x, y], [x, y]], ...]: the squares either side of each edge of the cube that the net `parts` folds to; [] where it is none.
  function meetings(parts) {
    const xs = [...new Set(parts.map((p) => p.x))].sort((a, b) => a - b), ys = [...new Set(parts.map((p) => p.y))].sort((a, b) => a - b);
    const spot = (p) => [xs.indexOf(p.x), ys.indexOf(p.y)], at = Object.fromEntries(parts.map((p, k) => [spot(p), k]));
    const faces = { 0: [[1, 0, 0], [0, 1, 0], [0, 0, 1]] }, todo = [0];
    while (todo.length) {
      const k = todo.pop(), [x, y] = spot(parts[k]);
      [["right", x + 1, y], ["left", x - 1, y], ["down", x, y + 1], ["up", x, y - 1]].forEach(([side, u, v]) => {
        const n = at[[u, v]];
        if (n !== undefined && !faces[n]) { faces[n] = FOLDS[side](faces[k]); todo.push(n); }
      });
    }
    const size = parts[0].cols, sides = {};
    if (new Set(Object.values(faces).map((f) => String(f[2].map((n) => n + 0)))).size !== 6) return [];
    parts.forEach((p, k) => {
      const [right, down, out] = faces[k];
      for (let i = 0; i < size; i++) {
        const along = 2 * i + 1 - size;
        [[i, 0, along, -size], [i, size - 1, along, size], [0, i, -size, along], [size - 1, i, size, along]].forEach(([x, y, u, v]) => {
          const key = [0, 1, 2].map((n) => out[n] * size + right[n] * u + down[n] * v + 0).join();
          (sides[key] = sides[key] || []).push([p.x + x, p.y + y]);
        });
      }
    });
    return Object.values(sides).filter((pair) => pair.length === 2);
  }
  // The squares either side of each bar inside a face.
  const overBars = () => (S.P.bars || []).flatMap((row, y) => [...row].flatMap((ch, x) => [["r+", x + 1, y], ["b+", x, y + 1]]
    .filter(([signs, u, v]) => signs.includes(ch) && partAt(x, y) >= 0 && partAt(u, v) === partAt(x, y)).map(([, u, v]) => [[x, y], [u, v]])));
  // The squares that hold what square c holds, over an edge of the cube (`edgesMatch`), at a corner two, and where that says "bars" over one of them.
  let lastTwins = [null, null];
  export function twinsOf(c) {
    const told = S.P.edgesMatch, listed = Array.isArray(told);   // the net of another solid lists its own
    if (!c || !told || !(listed || S.P.solid === "net")) return [];
    if (lastTwins[0] !== S.cells) {
      const beside = new Map(), add = (a, b) => beside.set(a, [...(beside.get(a) || []), b]);
      (listed ? told : meetings(S.P.numberedParts)).concat(told === "bars" ? overBars() : []).forEach((pair) => {
        const [a, b] = pair.map(([x, y]) => S.cells[y] && S.cells[y][x]);
        if (a && b) { add(a, b); add(b, a); }
      });
      lastTwins = [S.cells, beside];
    }
    const found = [c];
    for (const at of found) (lastTwins[1].get(at) || []).forEach((n) => { if (!found.includes(n)) found.push(n); });
    return found.slice(1);
  }
  // Puts what square c now holds in the squares that meet it. `locked(square)`: one that a finished answer keeps.
  export function copyOver(c, locked = () => false) {
    twinsOf(c).filter((t) => !locked(t)).forEach((t) => { t.letter = c.letter; t.wrong = false; t.revealed = c.revealed; });
  }
  // What the page's reader is told of such a grid, under the preamble.
  export const cubeNote = (puz) => [
    puz.solid === "layers" ? "The diagrams are the layers of a cube, one behind another. A Through light starts in the square of its number and goes on in the "
      + "same square of each next diagram; the Page Down and Page Up keys go that way." : "",
    (puz.board || {}).third ? `Lights run three ways: across, down (down to the right) and ${puz.board.third.toLowerCase()} (up to the right). Tap a square again to change way.` : "",
    puz.throughBars ? "A thick stroke in a square's lower right corner is a bar between it and the next layer." : "",
    (puz.board || {}).seam ? "The grid goes on over each edge to the opposite one. A letter typed beside a thick line goes into the cell over the line too."
      : puz.edgesMatch ? "A letter typed at an edge of a face goes into the square that meets it on the folded " + (Array.isArray(puz.edgesMatch) ? "solid" : "cube") + " too." : "",
    puz.edgesMatch === "bars" ? "So does one typed beside a bar inside a face, into the square over the bar." : ""].filter(Boolean);
