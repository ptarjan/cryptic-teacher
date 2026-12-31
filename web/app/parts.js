// A grid that is several diagrams (`numberedParts`): which lights a clue line may be for. tools/grid_parts.py has the rules.
import { squareAt } from "./entry.js";
import { S } from "./state.js";

  export const partHolds = (p, { x, y }) => x >= p.x && x < p.x + p.cols && y >= p.y && y < p.y + p.rows;
  // The name of the light that runs `dir` from a square with `printed` in it: its number, or of letters the capital for an
  // across light and the small one for a down light.
  function lightName(printed, dir) {
    const words = printed.split(" "), letters = words.filter((w) => /^[a-z]+$/i.test(w));
    return letters.length ? letters.find((w) => w === (dir === "across" ? w.toUpperCase() : w.toLowerCase())) || "" : words[0];
  }
  const NO_MATCH = { lights: () => [], lines: () => [] };
  // The part that a list's heading names, by a word of its own, and the way it says; null for one that does not name one of each.
  function listOfPart(puz, heading) {
    const said = heading.toLowerCase(), ways = new Set(said.match(/\b(across|down)\b/g) || []);
    const parts = puz.numberedParts.filter((p) => ` ${said.replace(/[^\p{L}\p{N}]+/gu, " ")} `.includes(` ${p.name.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ")} `));
    return parts.length === 1 && ways.size === 1 && parts[0].clued ? { part: parts[0], way: [...ways][0], lines: [] } : null;
  }
  // The lines of each list that clues some of a part's rows or columns in their order (`clued`), each with the lights that leave
  // enough before and after for the rest.
  function inOrder(puz) {
    const lists = [];
    let now = null;
    puz.offGrid.forEach((o) => {
      if (o.heading !== undefined && (now = listOfPart(puz, o.heading))) lists.push(now);
      if (now && !o.noAnswer && !o.notEntered) now.lines.push(o);
    });
    return lists.flatMap(({ part, way, lines }) => {
      const lit = puz.entries.filter((e) => e.direction === way && partHolds(part, e.position))
        .sort((a, b) => a.position.y - b.position.y || a.position.x - b.position.x);
      return lines.map((o, n) => [o, lit.slice(n, n + lit.length - lines.length + 1)]);
    });
  }
  // {lights(line): [entry], lines(light): [clue line]} of `puz`, the lines and the lights of one printed name. The page says
  // no more than that: which is whose is the solver's to find.
  function matchNames(puz) {
    if (!puz.numberedParts || !puz.offGrid || puz.openGrid) return NO_MATCH;
    const part = (e) => puz.numberedParts.findIndex((p) => partHolds(p, e.position));
    const named = {}, ofLine = new Map(), ofLight = new Map();
    [...puz.entries].sort((a, b) => part(a) - part(b)).forEach((e) => {
      const p = puz.numberedParts[part(e)], name = p && !["nothing", "some", "squares"].includes(p.prints) && lightName(puz.squareLabels[e.position.y][e.position.x], e.direction);
      if (name) (named[name + "-" + e.direction] = named[name + "-" + e.direction] || []).push(e);
    });
    let way = "";
    puz.offGrid.forEach((o) => {
      if (o.heading !== undefined) {
        const said = new Set((o.heading.toLowerCase().match(/\b(across|down)\b/g) || []));
        way = said.size === 1 ? [...said][0] : "";
      }
      const name = o.label || "", letters = /^([A-Z]+|[a-z]+)$/.test(name);
      const lights = named[name + "-" + (letters ? (name === name.toUpperCase() ? "across" : "down") : way)] || [];
      if (o.noAnswer || o.notEntered) return;
      ofLine.set(o, lights);
      lights.forEach((e) => ofLight.set(e, [...(ofLight.get(e) || []), o]));
    });
    inOrder(puz).forEach(([o, lights]) => {
      ofLine.set(o, lights);
      lights.forEach((e) => ofLight.set(e, [...(ofLight.get(e) || []), o]));
    });
    return { lights: (o) => ofLine.get(o) || [], lines: (e) => ofLight.get(e) || [] };
  }
  let lastMatch = [null, NO_MATCH];
  const matchNow = () => (lastMatch[0] === S.P ? lastMatch : (lastMatch = [S.P, matchNames(S.P)]))[1];
  const namesOr = (names) => (names.length > 1 ? names.slice(0, -1).join(", ") + " or " + names[names.length - 1] : names[0]);

  // The lights that clue line `e` (an off-grid entry) may be for.
  const lightsOf = (e) => (e && e.offGrid && S.P.numberedParts ? matchNow().lights(S.P.offGrid[e.number - 1]) : []);
  export const partSquares = (e) => lightsOf(e).flatMap((g) => Array.from({ length: g.length }, (_, i) => squareAt(g, i)))
    .map(({ x, y }) => S.cells[y][x]);
  // What the clue line's name says of where its answer goes, in words.
  export function lineGoes(e) {
    const lights = lightsOf(e), names = lights.map((g) => g.label), line = S.P.offGrid[e.number - 1];
    if (!lights.length) return "";
    const open = S.P.numberedParts.filter((p) => p.openBars).map((p) => `a light of ${p.name}, whose bars are left out`);
    if (line.answers > 1 && line.answers >= names.length) return `an answer for each of ${[...names, ...open].join(", ")}`;
    return `for ${namesOr([...names, ...open])}`;
  }
  // On a page whose first row and column head the others with a letter each (`headLetters`, tools/head_letters.py): the square at
  // the head of light e's row or column, whose letter names its clue line.
  export function headOf(e) {
    const { x, y } = S.P.headLetters, across = e.direction === "across", at = across ? { x, y: e.position.y } : { x: e.position.x, y };
    return S.cells[at.y][at.x];
  }
  // The clue line that light e answers, by the letter the solver has at its head; undefined while there is none.
  export const headLine = (e) => S.P.offGrid.find((o) => headOf(e).letter && o.label.toUpperCase() === headOf(e).letter);
  // The squares of the rows and columns that the solver has headed with the letter of clue line e: none before.
  export const headedSquares = (e) => (e && e.offGrid ? S.entries.filter((g) => !g.offGrid && g.clue.lines && headLine(g) === S.P.offGrid[e.number - 1]) : [])
    .flatMap((g) => Array.from({ length: g.length }, (_, i) => squareAt(g, i))).map(({ x, y }) => S.cells[y][x]);
  // The clue lines that a light with no clue of its own may answer.
  export const linesOf = (e) => (e && !e.offGrid && S.P.numberedParts ? matchNow().lines(S.P.entries.find((g) => g.number === e.number && g.direction === e.direction)) : []);
