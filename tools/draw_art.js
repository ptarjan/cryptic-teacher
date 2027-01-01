// The drawing tools/draw_art.py writes: a grid with its artwork as the app draws it (web/app/art.js), its squares ruled and
// their lines numbered along the edges. {puzzle, white: [[x, y], ...]} on stdin, an SVG on stdout.
"use strict";
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");

const STYLE = `svg{overflow:visible;fill:none;stroke:#000;stroke-width:2px}
.edge-line{stroke-linejoin:round}.edge-line.thin{stroke-width:1px}.edge-line.bar{stroke-width:3px}.dashed{stroke-dasharray:7 5}
.dot{stroke-width:7px;stroke-linecap:round}.f-black,.f-paper,.f-grey,.f-tint,.textured,text{stroke:none}.f-black,text{fill:#000}.f-paper{fill:#fff}
.f-grey{fill:#bbb}.f-tint{fill:#000;fill-opacity:.18}.tile{stroke:#000}.slab{fill:#999;stroke:none}.rim{stroke-linecap:square}
text{font-family:Helvetica,Arial,sans-serif;font-weight:600;text-anchor:middle}.rule{stroke:#1669b5;stroke-width:1px;stroke-opacity:.35}
.at{fill:#1669b5;font-size:11px;font-weight:400}.board-lines{stroke:#777;stroke-width:1px}.board-lines .thick{stroke:#000;stroke-width:3px}.board-lines text{font-size:.62px}`;
const SQUARE = 40, EDGE = 30;

(async () => {
  const { puzzle, white } = JSON.parse(fs.readFileSync(0, "utf8"));
  // The app's modules read a page as they load; this is none.
  global.window = global;
  const app = (name) => import(pathToFileURL(path.join(__dirname, "..", "web", "app", `${name}.js`)).href);
  const { boardLines, boardOf } = await app("board"), { artOf } = await app("art");
  const board = boardOf(puzzle), held = new Set(white.map(String)), isWhite = (x, y) => held.has(`${x},${y}`);
  const { cols, rows } = puzzle.dimensions, art = artOf(puzzle, { white: isWhite, board }) || { out: { top: 0, right: 0, bottom: 0, left: 0 }, behind: "", over: "" };
  const wide = board ? board.width : cols, high = board ? board.height || board.width : rows, from = board ? [wide / 2, high / 2] : [0, 0];
  const left = Math.ceil(art.out.left), top = Math.ceil(art.out.top), w = left + wide + Math.ceil(art.out.right), h = top + high + Math.ceil(art.out.bottom);
  const sized = (svg) => svg.replace("<svg ", `<svg width="${wide * SQUARE}" height="${high * SQUARE}" `);
  // The squares, unless the art lies behind them and draws their ground itself.
  let squares = "";
  if (!board) {
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const paper = ((puzzle.blank || [])[y] || "")[x], blank = paper === "o";
      if (isWhite(x, y) || paper === "s") squares += `<rect x="${x * SQUARE}" y="${y * SQUARE}" width="${SQUARE}" height="${SQUARE}" fill="#fff" stroke="#999" stroke-width="1"/>`;
      else if (!blank && !(art.through && art.through(x, y))) squares += `<rect x="${x * SQUARE}" y="${y * SQUARE}" width="${SQUARE}" height="${SQUARE}" fill="#000"/>`;
    }
    if (!art.alone) squares += `<rect width="${cols * SQUARE}" height="${rows * SQUARE}"/>`;
  }
  // The lines whole numbers stand on, on a board counted from its centre.
  let ruled = "";
  const span = (first, last, zero) => { const out = []; for (let n = Math.ceil(first - zero - 1e-9); n <= last - zero + 1e-9; n++) out.push(n); return out; };
  for (const n of span(-left, w - left, from[0])) {
    const x = (n + from[0]) * SQUARE;
    ruled += `<path class="rule" d="M${x} ${-top * SQUARE}V${(h - top) * SQUARE}"/><text class="at" x="${x}" y="${-top * SQUARE - 8}">${n}</text><text class="at" x="${x}" y="${(h - top) * SQUARE + 18}">${n}</text>`;
  }
  for (const n of span(-top, h - top, from[1])) {
    const y = (n + from[1]) * SQUARE;
    ruled += `<path class="rule" d="M${-left * SQUARE} ${y}H${(w - left) * SQUARE}"/><text class="at" x="${-left * SQUARE - 14}" y="${y + 4}">${n}</text><text class="at" x="${(w - left) * SQUARE + 14}" y="${y + 4}">${n}</text>`;
  }
  const lines = board ? sized(boardLines(board, puzzle, board.has || isWhite)) : squares;
  const W = w * SQUARE + 2 * EDGE, H = h * SQUARE + 2 * EDGE;
  process.stdout.write(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><style>${STYLE}</style>` +
    `<rect width="${W}" height="${H}" fill="#fff" stroke="none"/><g transform="translate(${EDGE + left * SQUARE} ${EDGE + top * SQUARE})">` +
    `${sized(art.behind)}${lines}${sized(art.over)}${ruled}</g></svg>\n`);
})().catch((e) => { console.error(e); process.exit(1); });
