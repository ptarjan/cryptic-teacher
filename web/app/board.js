import { S } from "./state.js";
import { esc } from "./text.js";
import { EDGE, letterFits, tiles, widestCircle } from "./tiles.js";

  // ---------- grids that are not a rectangle of squares (`board`) ----------
  // The puzzle keeps its rows and columns, so entries, answers and checking read it as any other. Only where a square
  // is drawn, and what lies beside it, depend on the shape. Lengths are in units of one square's depth.
  //
  // Each shape gives { width, square(x, y), step(x, y, dx, dy), names }. A square is { sides, at, size, num, mark, oval }:
  // `sides` its outline as four runs of points, clockwise from the top (the order of a printed square's own sides);
  // `at` its middle; `size` how big a printed square its letter would fit; `num` and `mark` where those stand in it;
  // `oval` the ring the page may print in it, [middle, half its width, half its height, degrees turned], or none for a circle.
  // A shape that is not as high as it is wide says its `height`, one whose black squares are drawn says which squares
  // it `has`, and one whose bars are pairs of squares gives each `bar` as a line. `fills` are parts of the drawing that are
  // no square, each its `points` and its `fill`: black, grey, hatched or paper, and `lines` join cells that stand apart. Cells that
  // are any polygon are in tiles.js.

  // Row 0 is the outer ring and column 0 the first segment clockwise from twelve o'clock. A ring of fewer segments
  // than the outer one (`rings`) has squares several columns wide, each held at its first column; `turned` is how many
  // columns past the top each ring's first line stands, and `halved` names the squares a line cuts in two.
  // Under an `arrow` the first segment stands in the middle at the top. A `numberRing` is one more ring outside row 0,
  // row -1 here, and no row of the puzzle.
  // With `sides` each ring line runs straight from spoke to spoke, so many of them, the first at the top. `centre` is what the
  // page has inside the innermost ring: how `deep` in radius, and its `fill`. On a `spiral` each ring runs on into the
  // one inside it, as the groove of a record does, and black fills what is left of the outer circle and the inner.
  function round({ cols, rows }, { rings, turned, halved, numberRing, sectors = [], arrow, sides, centre, spiral }, { blank } = {}) {
    const turn = 2 * Math.PI / cols;
    const from = arrow ? -turn / 2 : 0;
    const wide = Array.from({ length: rows }, (_, y) => (rings ? cols / rings[y] : 1));
    const cuts = new Set((halved || []).map(String)), finer = new Set((halved || []).map(([, y]) => y));
    // The hole in the middle is as big as the narrowest square needs.
    const label = centre ? centre.deep : Math.max(0.5, ...wide.map((w, y) => MIN_WIDTH / (w / (finer.has(y) ? 2 : 1) * turn) - (rows - y - 0.5)));
    const hole = label + (spiral ? 1 : 0);   // where the innermost ring begins
    if (numberRing) wide[-1] = 1;
    const rim = hole + rows + (numberRing ? 1 : 0);
    const mid = rim + (sectors.length || arrow ? NAME_ROOM : EDGE);
    const spoke = sides && Math.PI / sides;   // half the angle from one spoke to the next
    const point = (r, a) => {
      if (spiral) r -= a / (2 * Math.PI);
      if (sides) r *= Math.cos(spoke) / Math.cos((a + 4 * Math.PI) % (2 * spoke) - spoke);
      return [mid + r * Math.sin(a), mid - r * Math.cos(a)];
    };
    const arc = (r, a, b, n) => Array.from({ length: n + 1 }, (_, i) => point(r, a + (b - a) * i / n));
    const circle = (r) => Array.from({ length: 97 }, (_, i) => point(r + i / 96, i * Math.PI / 48));   // of a spiral's page
    const whole = (x, y) => (x - (x - ((turned || [])[y] || 0) + cols) % wide[y] + cols) % cols;
    const span = (x, y) => (cuts.has(`${whole(x, y)},${y}`) ? wide[y] / 2 : wide[y]);   // of the square column x runs through
    const first = (x, y) => {
      const at = whole(x, y), half = span(x, y);
      return (at + ((x - at + cols) % cols < half ? 0 : half)) % cols;
    };
    return {
      width: 2 * mid,
      outer: numberRing ? -1 : 0,
      // Where [columns clockwise from the top, rings in from row 0's outer edge] stands (`drawn`).
      place: (x, y) => point(hole + rows - y, from + x * turn),
      has: (x, y) => first(x, y) === x && !(blank && y >= 0 && blank[y][x] === "o"),
      fills: spiral ? [[hole + rows, hole + rows], [hole, label]].map(([winds, r]) => (
        { points: [...arc(winds, 0, 2 * Math.PI, 96), ...circle(r).reverse()], fill: "black" }))
        : centre && centre.deep ? [{ points: arc(hole, 0, 2 * Math.PI, 96), fill: centre.fill || "paper" }] : [],
      square(x, y) {
        const out = hole + rows - y, a = from + x * turn, b = a + span(x, y) * turn, n = ARC * span(x, y);
        const across = (out - 0.5) * (b - a), outline = { t: arc(out, a, b, n), r: [point(out, b), point(out - 1, b)],
          b: arc(out - 1, b, a, n), l: [point(out - 1, a), point(out, a)] };
        // Round a small centre, or none, a square narrows to a wedge: its letter stands where it is widest.
        const points = Object.values(outline).flat(), wedge = centre && out - 1 < 0.75 && widestCircle(points);
        const at = wedge ? [wedge.x, wedge.y] : point(out - 0.6, (a + b) / 2), size = Math.min(1, wedge ? 2.5 * wedge.r : across / MIN_WIDTH);
        return {
          sides: outline,
          at,
          size: centre || sides ? letterFits(points, ...at, size) : size,
          oval: [point(out - 0.5, (a + b) / 2), 0.44 * Math.min(across, 2), 0.44, (a + b) * 90 / Math.PI],
          num: point(out - 0.18, a + Math.min((b - a) * 0.3, 0.3 / out)),
          mark: point(out - 0.25, b - Math.min((b - a) * 0.3, 0.3 / out)),
        };
      },
      step(x, y, dx, dy) {
        if (dx && spiral) return [(x + dx + cols) % cols, y + Math.floor((x + dx) / cols)];
        if (dx) return [dx > 0 ? (x + span(x, y)) % cols : first((x - 1 + cols) % cols, y), y];
        return wide[y + dy] ? [first(x, y + dy), y + dy] : [x, y + dy];
      },
      // Each name lies along its sector's edge, turned over below the middle so that it reads left to right.
      names: sectors.map((text, i) => {
        const a = (i + 0.5) / sectors.length * 360, [x, y] = point(rim + NAME_ROOM / 2, a * Math.PI / 180);
        return { text, x, y, turned: a > 90 && a < 270 ? a - 180 : a };
      }).concat(arrow ? [{ text: "\u2193", x: mid, y: NAME_ROOM / 2, turned: 0 }] : []),
    };
  }
  const MIN_WIDTH = 0.7;
  const ARC = 4;          // straight pieces to one column of a square's curved side
  const NAME_ROOM = 1.1;  // room for the sectors' names

  // The grid stood on its first corner: across runs down to the right, down runs down to the left.
  function diamond({ cols, rows }) {
    const h = Math.SQRT1_2, point = (x, y) => [(x - y + rows) * h + EDGE, (x + y) * h + EDGE];
    return {
      width: (cols + rows) * h + 2 * EDGE,
      square: (x, y) => ({
        sides: { t: [point(x, y), point(x + 1, y)], r: [point(x + 1, y), point(x + 1, y + 1)],
                 b: [point(x + 1, y + 1), point(x, y + 1)], l: [point(x, y + 1), point(x, y)] },
        at: point(x + 0.6, y + 0.6),
        size: 1,
        num: point(x + 0.27, y + 0.27),
        mark: point(x + 0.8, y + 0.2),
      }),
      step: (x, y, dx, dy) => [x + dx, y + dy],
      names: [],
    };
  }

  // Hexagons in slanted axes, their middles one unit apart: (1, 0) is the square to the right, (0, 1) the one below and
  // half to the right, and (1, -1) joins the third pair of sides. With `columns` the page's axes change places: (0, 1)
  // is straight down and (1, 0) below to the right. These are the six about a square, clockwise from the top left (from
  // the top with `columns`); tools/ring_lights.py has the same list.
  const SIX = [[0, -1], [1, -1], [1, 0], [0, 1], [-1, 1], [-1, 0]];
  const HALF = Math.sqrt(3) / 2;

  // `triangle` is the same net with every third square, `corner`, where six triangles meet: a number printed there, or
  // its letter, stands in a circle, and each other square is the triangle between the three corners beside it.
  function hex({ cols, rows }, { columns, bars = [] }, { blank }, triangles) {
    const has = (x, y) => x >= 0 && y >= 0 && x < cols && y < rows && !(blank && blank[y][x] === "o");
    const corner = (x, y) => triangles && (x - y) % 3 === 0;
    const middle = (x, y) => (columns ? [x * HALF, y + x / 2] : [x + y / 2, y * HALF]);
    // The line between two squares: the ends lie either side of the point halfway from middle to middle.
    const long = triangles ? HALF : HALF / 3;
    const between = (x, y, u, v) => {
      const [ax, ay] = middle(x, y), [bx, by] = middle(u, v), [dx, dy] = [bx - ax, by - ay];
      return [1, -1].map((s) => [(ax + bx) / 2 + s * dy * long, (ay + by) / 2 - s * dx * long]);
    };
    const outline = (x, y) => {
      if (corner(x, y)) {
        const [cx, cy] = middle(x, y);
        return Array.from({ length: 25 }, (_, i) => [cx + CIRCLE * Math.sin(i * Math.PI / 12), cy - CIRCLE * Math.cos(i * Math.PI / 12)]);
      }
      const points = SIX.map(([dx, dy]) => [x + dx, y + dy]).filter(([u, v]) => !corner(u, v)).map(([u, v]) => between(x, y, u, v)[0]);
      return [...points, points[0]];
    };
    const every = [];
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) if (has(x, y)) every.push(...outline(x, y));
    const [left, right, top, foot] = [Math.min(...every.map((q) => q[0])), Math.max(...every.map((q) => q[0])),
      Math.min(...every.map((q) => q[1])), Math.max(...every.map((q) => q[1]))];
    const put = ([px, py]) => [px - left + EDGE, py - top + EDGE];
    return {
      width: right - left + 2 * EDGE,
      height: foot - top + 2 * EDGE,
      has,
      square(x, y) {
        const points = outline(x, y).map(put), at = put(middle(x, y)), round = corner(x, y);
        // The number stands inside the topmost corner, or inside the left of two, and by a side where that is level.
        const high = points.reduce((a, b) => (b[1] < a[1] - 0.01 || (b[1] < a[1] + 0.01 && b[0] < a[0]) ? b : a));
        const inwards = (q, part) => [q[0] + (at[0] - q[0]) * part, q[1] + (at[1] - q[1]) * part];
        return {
          sides: { t: points, r: [], b: [], l: [] },
          at,
          round,
          size: round ? 2 * CIRCLE : triangles ? 0.75 : 0.9,
          num: round ? [at[0], at[1] - 0.21] : inwards(high, triangles ? 0.45 : 0.3),
          mark: [at[0] + 0.3, at[1] - 0.2],
        };
      },
      // Across the slant a step goes half a square aside, one way and then the other, so that a straight run of steps
      // stays in its line; among triangles it goes to the one of the two that is a triangle.
      step(x, y, dx, dy) {
        const [along, d] = columns ? [dy, dx] : [dx, dy], line = columns ? x : y;
        if (along) return [x + dx, y + dy];
        const back = (odd) => (odd ? -d : 0);
        const ways = [(line % 2 !== 0) === (d > 0), (line % 2 !== 0) !== (d > 0)]
          .map((odd) => (columns ? [x + d, y + back(odd)] : [x + back(odd), y + d]));
        return ways.find(([u, v]) => !corner(u, v) && has(u, v)) || ways[0];
      },
      bars: bars.map(([x, y, u, v]) => between(x, y, u, v).map(put)),
      names: [],
    };
  }
  const CIRCLE = 0.42;

  // Octagons and small squares by turns, their middles one unit apart along a row and a column: an octagon shares a side with
  // the four small squares beside it and the four octagons aslant of it. The top left one is an octagon, or with
  // `squareFirst` a small square.
  function octagon({ cols, rows }, { squareFirst }, { blank }) {
    const cut = 1 - Math.SQRT1_2, wide = Math.SQRT1_2;     // half a small square's side, and half an octagon's width
    const small = (x, y) => ((x + y) % 2 === 1) !== !!squareFirst;
    const edge = wide + EDGE;
    return {
      width: cols - 1 + 2 * edge,
      height: rows - 1 + 2 * edge,
      has: (x, y) => x >= 0 && y >= 0 && x < cols && y < rows && !(blank && blank[y][x] === "o"),
      square(x, y) {
        const at = [x + edge, y + edge], out = small(x, y) ? cut : wide;
        const p = (dx, dy) => [at[0] + dx, at[1] + dy];
        return {
          // Clockwise from the top; in a small square each slanting side is a point.
          sides: { t: [p(-cut, -out), p(cut, -out)], r: [p(out, -cut), p(out, cut)],
                   b: [p(cut, out), p(-cut, out)], l: [p(-out, cut), p(-out, -cut), p(-cut, -out)] },
          at,
          small: small(x, y),
          size: small(x, y) ? 2 * cut : 1,
          num: small(x, y) ? p(-0.12, -0.18) : p(-0.2, -0.52),
          mark: small(x, y) ? p(0.17, -0.18) : p(0.2, -0.52),
        };
      },
      step: (x, y, dx, dy) => [x + dx, y + dy],
      names: [],
    };
  }

  const SHAPES = { round, diamond, hex, octagon, triangle: (size, board, p) => hex(size, board, p, true), tiles };
  const worked = new WeakMap();   // a puzzle's board, worked out once
  export function boardOf(p) {
    if (!p.board) return null;
    if (!worked.has(p)) worked.set(p, SHAPES[p.board.shape](p.dimensions, p.board, p));
    return worked.get(p);
  }
  // Where the board of `p` lies, for what is drawn over it: its width and height in squares, whose unit is 1, from the top
  // left corner of the drawing, and its middle.
  export function boardFrame(p) {
    const { width, height = width } = boardOf(p);
    return { width, height, centre: [width / 2, height / 2] };
  }

  // The square beside (x, y), or null at an edge.
  export function beside(x, y, dx, dy) {
    const board = boardOf(S.P), [nx, ny] = board ? board.step(x, y, dx, dy) : [x + dx, y + dy];
    const { cols, rows } = S.P.dimensions;
    return nx < 0 || ny < 0 || nx >= cols || ny >= rows ? null : [nx, ny];
  }

  const pct = (n, of) => (100 * n / of).toFixed(3) + "%";
  // One square's element, put in its place and cut to its outline. The cut also decides which square a tap lands on.
  export function placeSquare(board, el, x, y) {
    const { sides, at, size, num, mark, round, small, figure } = board.square(x, y), high = board.height || board.width;
    const points = [...sides.t, ...sides.r, ...sides.b, ...sides.l];
    const w = 2 * Math.max(...points.map(([px]) => Math.abs(px - at[0])));
    const h = 2 * Math.max(...points.map(([, py]) => Math.abs(py - at[1])));
    const inside = ([px, py]) => [pct(px - at[0] + w / 2, w), pct(py - at[1] + h / 2, h)];
    el.style.left = pct(at[0] - w / 2, board.width);
    el.style.top = pct(at[1] - h / 2, high);
    el.style.width = pct(w, board.width);
    el.style.height = pct(h, high);
    // A circle where lines meet stands over them.
    if (round) el.setAttribute("data-round", "");
    else el.style.clipPath = `polygon(${points.map((q) => inside(q).join(" ")).join(",")})`;
    if (board.tiled && h > 1.2 * w) el.setAttribute("data-tall", "");
    if (small) el.setAttribute("data-small", "");
    el.style.setProperty("--cellsize", `calc(var(--unit) * ${size.toFixed(3)})`);
    if (figure) el.style.setProperty("--figure", `calc(var(--unit) * ${figure.toFixed(3)})`);
    [["num", num], ["mark", mark]].forEach(([kind, q]) => {
      const [left, top] = inside(q);
      el.style.setProperty(`--${kind}-x`, left);
      el.style.setProperty(`--${kind}-y`, top);
    });
  }

  const HATCHING = `<pattern id="hatching" width=".2" height=".2" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">` +
    `<path class="hatch" d="M.1 0V.2"/></pattern>`;
  // Every line of the board: the squares' outlines, then the bars over them, then the names round the edge.
  export function boardLines(board, p, isSquare) {
    const thick = [];
    const line = (points) => points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(3)} ${y.toFixed(3)}`).join("");
    const thin = (board.lines || []).map(line);
    for (let y = board.outer || 0; y < p.dimensions.rows; y++) {
      for (let x = 0; x < p.dimensions.cols; x++) {
        if (y >= 0 && !isSquare(x, y)) continue;
        const { sides } = board.square(x, y), bar = (p.bars && p.bars[y][x]) || ".";
        thin.push(line([...sides.t, ...sides.r, ...sides.b, ...sides.l]));
        // A cell of any shape is outlined along its own sides where the page marks it.
        if (board.tiled && (p.marked || []).some((m) => m.x === x && m.y === y && Object.keys(m).length === 2)) thick.push(line(sides.t));
        if ("r+".includes(bar)) thick.push(line(sides.r));
        if ("b+".includes(bar)) thick.push(line(sides.b));
      }
    }
    (board.bars || []).forEach((bar) => thick.push(line(bar)));
    const ovals = (p.marked || []).filter((m) => m.circle).map(({ x, y }) => {
      const { at, size, oval = [at, size * 0.44, size * 0.44, 0] } = board.square(x, y);
      const [[cx, cy], rx, ry, turned] = oval;
      return `<ellipse rx="${rx.toFixed(3)}" ry="${ry.toFixed(3)}" transform="translate(${cx.toFixed(3)} ${cy.toFixed(3)}) ` +
        `rotate(${turned.toFixed(1)})" vector-effect="non-scaling-stroke"/>`;
    });
    const w = board.width.toFixed(3), h = (board.height || board.width).toFixed(3);
    return `<svg class="board-lines" viewBox="0 0 ${w} ${h}" aria-hidden="true">` +
      (board.fills || []).map(({ points, fill }) => (fill === "hatched" ? HATCHING : "") +
        `<path class="fill ${fill}" d="${line(points)}Z" vector-effect="non-scaling-stroke"/>`).join("") +
      `<path d="${thin.join("")}" vector-effect="non-scaling-stroke"/>` +
      `<path class="thick" d="${thick.join("")}" vector-effect="non-scaling-stroke"/>` + ovals.join("") +
      board.names.map(({ text, x, y, turned }) => `<text transform="translate(${x.toFixed(3)} ${y.toFixed(3)}) ` +
        `rotate(${turned.toFixed(1)})" text-anchor="middle" dy=".35em">${esc(text)}</text>`).join("") + `</svg>`;
  }
