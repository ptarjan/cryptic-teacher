import { S } from "./state.js";
import { esc } from "./text.js";

  // ---------- grids that are not a rectangle of squares (`board`) ----------
  // The puzzle keeps its rows and columns, so entries, answers and checking read it as any other. Only where a square
  // is drawn, and what lies beside it, depend on the shape. Lengths are in units of one square's depth.
  //
  // Each shape gives { width, square(x, y), step(x, y, dx, dy), names }. A square is { sides, at, size, num, mark }:
  // `sides` its outline as four runs of points, clockwise from the top (the order of a printed square's own sides);
  // `at` its middle; `size` how big a printed square its letter would fit; `num` and `mark` where those stand in it.

  // Row 0 is the outer ring and column 0 the first segment clockwise from twelve o'clock. A ring of fewer segments
  // than the outer one (`rings`) has squares several columns wide, each held at its first column.
  function round({ cols, rows }, { rings, sectors = [] }) {
    const turn = 2 * Math.PI / cols;
    const wide = Array.from({ length: rows }, (_, y) => (rings ? cols / rings[y] : 1));
    // The hole in the middle is as big as the narrowest square needs.
    const hole = Math.max(0.5, ...wide.map((w, y) => MIN_WIDTH / (w * turn) - (rows - y - 0.5)));
    const mid = hole + rows + (sectors.length ? NAME_ROOM : EDGE);
    const point = (r, a) => [mid + r * Math.sin(a), mid - r * Math.cos(a)];
    const arc = (r, a, b, n) => Array.from({ length: n + 1 }, (_, i) => point(r, a + (b - a) * i / n));
    const first = (x, y) => x - x % wide[y];
    return {
      width: 2 * mid,
      square(x, y) {
        const out = hole + rows - y, a = x * turn, b = a + wide[y] * turn, n = ARC * wide[y];
        const across = (out - 0.5) * (b - a);
        return {
          sides: { t: arc(out, a, b, n), r: [point(out, b), point(out - 1, b)],
                   b: arc(out - 1, b, a, n), l: [point(out - 1, a), point(out, a)] },
          at: point(out - 0.55, (a + b) / 2),
          size: Math.min(1, across / MIN_WIDTH),
          num: point(out - 0.2, a + Math.min((b - a) * 0.3, 0.3 / out)),
          mark: point(out - 0.25, b - Math.min((b - a) * 0.3, 0.3 / out)),
        };
      },
      step(x, y, dx, dy) {
        if (dx) return [(x + dx * wide[y] + cols) % cols, y];
        return wide[y + dy] ? [first(x, y + dy), y + dy] : [x, y + dy];
      },
      // Each name lies along its sector's edge, turned over below the middle so that it reads left to right.
      names: sectors.map((text, i) => {
        const a = (i + 0.5) / sectors.length * 360, [x, y] = point(hole + rows + NAME_ROOM / 2, a * Math.PI / 180);
        return { text, x, y, turned: a > 90 && a < 270 ? a - 180 : a };
      }),
    };
  }
  const MIN_WIDTH = 0.7;
  const ARC = 4;          // straight pieces to one column of a square's curved side
  const EDGE = 0.05;      // room for the outer line
  const NAME_ROOM = 1.1;  // room for the sectors' names

  // The grid stood on its first corner: across runs down to the right, down runs down to the left.
  function diamond({ cols, rows }) {
    const h = Math.SQRT1_2, point = (x, y) => [(x - y + rows) * h + EDGE, (x + y) * h + EDGE];
    return {
      width: (cols + rows) * h + 2 * EDGE,
      square: (x, y) => ({
        sides: { t: [point(x, y), point(x + 1, y)], r: [point(x + 1, y), point(x + 1, y + 1)],
                 b: [point(x + 1, y + 1), point(x, y + 1)], l: [point(x, y + 1), point(x, y)] },
        at: point(x + 0.55, y + 0.55),
        size: 1,
        num: point(x + 0.2, y + 0.2),
        mark: point(x + 0.8, y + 0.2),
      }),
      step: (x, y, dx, dy) => [x + dx, y + dy],
      names: [],
    };
  }

  const SHAPES = { round, diamond };
  export const boardOf = (p) => (p.board ? SHAPES[p.board.shape](p.dimensions, p.board) : null);

  // The square beside (x, y), or null at an edge.
  export function beside(x, y, dx, dy) {
    const board = boardOf(S.P), [nx, ny] = board ? board.step(x, y, dx, dy) : [x + dx, y + dy];
    const { cols, rows } = S.P.dimensions;
    return nx < 0 || ny < 0 || nx >= cols || ny >= rows ? null : [nx, ny];
  }

  const pct = (n, of) => (100 * n / of).toFixed(3) + "%";
  // One square's element, put in its place and cut to its outline. The cut also decides which square a tap lands on.
  export function placeSquare(board, el, x, y) {
    const { sides, at, size, num, mark } = board.square(x, y);
    const points = [...sides.t, ...sides.r, ...sides.b, ...sides.l];
    const w = 2 * Math.max(...points.map(([px]) => Math.abs(px - at[0])));
    const h = 2 * Math.max(...points.map(([, py]) => Math.abs(py - at[1])));
    const inside = ([px, py]) => [pct(px - at[0] + w / 2, w), pct(py - at[1] + h / 2, h)];
    el.style.left = pct(at[0] - w / 2, board.width);
    el.style.top = pct(at[1] - h / 2, board.width);
    el.style.width = pct(w, board.width);
    el.style.height = pct(h, board.width);
    el.style.clipPath = `polygon(${points.map((q) => inside(q).join(" ")).join(",")})`;
    el.style.setProperty("--cellsize", `calc(var(--unit) * ${size.toFixed(3)})`);
    [["num", num], ["mark", mark]].forEach(([kind, q]) => {
      const [left, top] = inside(q);
      el.style.setProperty(`--${kind}-x`, left);
      el.style.setProperty(`--${kind}-y`, top);
    });
  }

  // Every line of the board: the squares' outlines, then the bars over them, then the names round the edge.
  export function boardLines(board, p, isSquare) {
    const thin = [], thick = [];
    const line = (points) => points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(3)} ${y.toFixed(3)}`).join("");
    for (let y = 0; y < p.dimensions.rows; y++) {
      for (let x = 0; x < p.dimensions.cols; x++) {
        if (!isSquare(x, y)) continue;
        const { sides } = board.square(x, y), bar = (p.bars && p.bars[y][x]) || ".";
        thin.push(line([...sides.t, ...sides.r, ...sides.b, ...sides.l]));
        if ("r+".includes(bar)) thick.push(line(sides.r));
        if ("b+".includes(bar)) thick.push(line(sides.b));
      }
    }
    const w = board.width.toFixed(3);
    return `<svg class="board-lines" viewBox="0 0 ${w} ${w}" aria-hidden="true">` +
      `<path d="${thin.join("")}" vector-effect="non-scaling-stroke"/>` +
      `<path class="thick" d="${thick.join("")}" vector-effect="non-scaling-stroke"/>` +
      board.names.map(({ text, x, y, turned }) => `<text transform="translate(${x.toFixed(3)} ${y.toFixed(3)}) ` +
        `rotate(${turned.toFixed(1)})" text-anchor="middle" dy=".35em">${esc(text)}</text>`).join("") + `</svg>`;
  }
