import { FIGURES } from "./nets.js";

  // ---------- a grid whose cells are any polygon (`board` of the shape `tiles`) ----------
  // tileNet() gives each cell's corners by its place "x,y": from a net named by a few numbers, or typed point by point.
  // The rest is one code for them all: the side two cells share, the way the arrow keys go, and where the letter and
  // the number stand. tools/tiles.py works out the same corners for the checks; tests/test_tiles.py holds the two together.

  export const EDGE = 0.05;      // room for the outer line of a board
  const tileKey = (x, y) => `${x},${y}`;

  // Squares standing at every second row and column, each the place of a printed number, and from their corners lines at
  // 45 degrees that cross midway between four of them: the cells between two number squares have six sides.
  function crossedNet({ cols, rows }, { numberSide = 1, rim }) {
    const put = {}, h = numberSide / 2, fills = [], fill = rim || "paper";
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const [cx, cy] = [x + 0.5, y + 0.5], point = (across, along, flip) => (flip ? [cx + along, cy + across] : [cx + across, cy + along]);
        if (x % 2 && y % 2) put[tileKey(x, y)] = [[-h, -h], [h, -h], [h, h], [-h, h]].map(([a, b]) => [cx + a, cy + b]);
        if (x % 2 === y % 2) continue;
        // One end: against a number square, or at the frame, which the crossed lines run on to.
        const flip = x % 2 === 0, last = flip ? cols - 1 : rows - 1, at = flip ? x : y;
        const end = (s) => (at === (s < 0 ? 0 : last) ? [[s * 1, 0], [s * 0.5, s * 0.5], [-s * 0.5, s * 0.5]]
          : [[s * 1, 0], [s * h, s * (1 - h)], [-s * h, s * (1 - h)]]);
        const outline = [...end(-1), ...end(1)].map(([a, b]) => point(a, b, flip));
        put[tileKey(x, y)] = flip ? outline.reverse() : outline;
      }
    }
    for (let i = 0; i < cols; i += 2) for (const [e, s] of [[0, 1], [rows, -1]]) fills.push({ fill, points: [[i, e], [i + 1, e], [i + 0.5, e + s / 2]] });
    for (let i = 0; i < rows; i += 2) for (const [e, s] of [[0, 1], [cols, -1]]) fills.push({ fill, points: [[e, i], [e, i + 1], [e + s / 2, i + 0.5]] });
    return { put, fills };
  }

  // Rows of cells one square wide, each row begun `offsets` squares along, and cut where the frame of `width` stands.
  function brickNet({ cols, rows }, { offsets, width }) {
    const put = {};
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const from = x + offsets[y], a = width ? Math.max(0, from) : from, b = width ? Math.min(width, from + 1) : from + 1;
        if (b - a > 0.01) put[tileKey(x, y)] = [[a, y], [b, y], [b, y + 1], [a, y + 1]];
      }
    }
    return { put };
  }

  // A figure of so many `sides`, one level at the top, cut by lines from its corners to the middle: row 0 is the outer
  // ring, whose sides have as many cells as there are rings, and each ring inwards has one fewer to a side.
  function webNet({ rows }, { sides }) {
    const put = {}, half = Math.PI / sides, one = 2 * Math.tan(half);   // a cell's length, its depth being 1
    const counts = Array.from({ length: rows }, (_, y) => sides * (rows - y));
    for (let y = 0; y < rows; y++) {
      const n = rows - y;
      for (let x = 0; x < counts[y]; x++) {
        const turn = 2 * half * Math.floor(x / n), i = x % n, from = (i - n / 2) * one, inner = (n - 1) * one / 2;
        const point = (a, r) => [a * Math.cos(turn) + r * Math.sin(turn), a * Math.sin(turn) - r * Math.cos(turn)];
        const [a, b] = [from, from + one].map((v) => Math.max(-inner, Math.min(inner, v)));
        put[tileKey(x, y)] = [point(from, n), point(from + one, n), point(b, n - 1), ...(b - a > 0.01 ? [point(a, n - 1)] : [])];
      }
    }
    // Left and right go round a ring, up and down to the cell the longest part of the side is shared with.
    const step = (x, y, dx, dy, beside) => {
      if (dx) return [(x + dx + counts[y]) % counts[y], y];
      const next = beside(x, y).filter((n) => n.y === y + dy).sort((a, b) => b.long - a.long)[0];
      return next ? [next.x, next.y] : [x, dy < 0 ? -1 : rows];
    };
    return { put, step };
  }

  // Plain squares under a frame that leans: `lean` is how far a row falls to one column, and a column moves right to one row.
  function skewNet({ cols, rows }, { lean: [falls, moves] }) {
    const put = {}, point = (x, y) => [x + y * moves, y + x * falls];
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) put[tileKey(x, y)] = [point(x, y), point(x + 1, y), point(x + 1, y + 1), point(x, y + 1)];
    return { put };
  }

  // Flat hexagons crossed by upright ones: each flat one is cut in four pentagons, two columns by two rows of the
  // lattice, its top (0, 0), right (1, 0), left (0, 1) and bottom (1, 1). Across runs down to the right, down down to the left.
  function pentagonNet({ cols, rows }) {
    const put = {}, a = Math.SQRT2, e = a * (Math.sqrt(7) - 1) / 6, h = a - e, m = a / 2;
    const parts = [[[-m, -m], [0, -h], [m, -m], [e, 0], [-e, 0]], [[m, -m], [a, -e], [a, e], [m, m], [e, 0]],
      [[-m, m], [-a, e], [-a, -e], [-m, -m], [-e, 0]], [[m, m], [0, h], [-m, m], [-e, 0], [e, 0]]];
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const i = x >> 1, j = y >> 1;
        put[tileKey(x, y)] = parts[x % 2 + 2 * (y % 2)].map(([u, v]) => [(i - j) * a + u, (i + j) * a + v]);
      }
    }
    return { put };
  }

  // Squares cut in two, two columns to a square: the half on the left (or the upper one) and then the other. `cut` is
  // how, one way or two by turns, as on a chessboard.
  const HALVES = {
    "/": [[[0, 0], [1, 0], [0, 1]], [[1, 0], [1, 1], [0, 1]]],
    "\\": [[[0, 0], [1, 1], [0, 1]], [[0, 0], [1, 0], [1, 1]]],
    down: [[[0, 0], [0.5, 0], [0.5, 1], [0, 1]], [[0.5, 0], [1, 0], [1, 1], [0.5, 1]]],
    across: [[[0, 0], [1, 0], [1, 0.5], [0, 0.5]], [[0, 0.5], [1, 0.5], [1, 1], [0, 1]]],
  };
  function halfNet({ cols, rows }, { cut = ["/"] }) {
    const put = {};
    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const c = x >> 1;
        put[tileKey(x, y)] = HALVES[cut[(c + y) % cut.length]][x % 2].map(([u, v]) => [c + u, y + v]);
      }
    }
    return { put };
  }

  // Cells typed corner by corner, one of them repeated by a step along the lattice (`at`) and on the page (`by`).
  function typedNet(size, { points, cells }) {
    const put = {};
    for (const { at: [x, y], corners, repeat = [] } of cells) {
      const [one, two] = [0, 1].map((k) => repeat[k] || { times: 1, at: [0, 0], by: [0, 0] });
      for (let i = 0; i < one.times; i++) {
        for (let j = 0; j < two.times; j++) {
          const along = (key, k) => i * one[key][k] + j * two[key][k];
          put[tileKey(x + along("at", 0), y + along("at", 1))] = corners.map((n) => [points[n][0] + along("by", 0), points[n][1] + along("by", 1)]);
        }
      }
    }
    return { put };
  }

  const NETS = { crossed: crossedNet, bricks: brickNet, web: webNet, skew: skewNet, pentagon: pentagonNet, halves: halfNet, ...FIGURES };

  const boxOf = (points) => [0, 1].flatMap((k) => { const at = points.map((q) => q[k]); return [Math.min(...at), Math.max(...at)]; });

  const TOUCH = 0.02;   // how far apart two typed sides may lie and still be one
  // The longest piece of side that two polygons have in common, its two ends or, along a curve, every point of it; or null.
  function sharedSide(one, two) {
    const pieces = one.map((a, i) => {
      let best = null, most = TOUCH * 2;
      const b = one[(i + 1) % one.length], long = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      const [ux, uy] = [(b[0] - a[0]) / long, (b[1] - a[1]) / long];
      two.forEach((c, j) => {
        const ends = [c, two[(j + 1) % two.length]].map(([x, y]) => [(x - a[0]) * ux + (y - a[1]) * uy, (y - a[1]) * ux - (x - a[0]) * uy]);
        if (ends.some(([, off]) => Math.abs(off) > TOUCH)) return;
        const from = Math.max(0, Math.min(ends[0][0], ends[1][0])), to = Math.min(long, Math.max(ends[0][0], ends[1][0]));
        if (to - from > most) { most = to - from; best = [from, to].map((t) => [a[0] + t * ux, a[1] + t * uy]); }
      });
      return best;
    });
    // Pieces one after the other round the first polygon are one line: a run begins where the piece before it does not reach.
    const n = pieces.length, runs = [], on = (i) => {
      const [was, is] = [pieces[(i + n - 1) % n], pieces[i]];
      return !!was && !!is && Math.hypot(was[1][0] - is[0][0], was[1][1] - is[0][1]) < 1e-6;
    };
    for (let i = 0; i < n; i++) {
      if (!pieces[i] || on(i)) continue;
      const run = [...pieces[i]];
      for (let k = i + 1; k < i + n && on(k % n); k++) run.push(pieces[k % n][1]);
      runs.push(run);
    }
    return runs.sort((a, b) => lineLong(b) - lineLong(a))[0] || null;
  }
  const lineLong = (points) => points.reduce((sum, q, i) => sum + (i ? Math.hypot(q[0] - points[i - 1][0], q[1] - points[i - 1][1]) : 0), 0);

  // How far (px, py) lies inside a polygon: the way to its nearest side, below 0 outside.
  function depthIn(points, px, py) {
    let inside = false, near = Infinity;
    points.forEach(([ax, ay], i) => {
      const [bx, by] = points[(i + 1) % points.length], [dx, dy] = [bx - ax, by - ay];
      if ((ay > py) !== (by > py) && px < ax + (py - ay) / dy * dx) inside = !inside;
      const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy || 1)));
      near = Math.min(near, Math.hypot(ax + t * dx - px, ay + t * dy - py));
    });
    return inside ? near : -near;
  }

  // The middle of the largest circle inside a polygon and its radius. Where the circle can slide, it stands midway.
  export function widestCircle(points) {
    const [left, right, top, foot] = boxOf(points), mid = [(left + right) / 2, (top + foot) / 2];
    const worth = (x, y) => depthIn(points, x, y) - 0.03 * Math.hypot(x - mid[0], y - mid[1]);
    let best = [mid[0], mid[1], worth(...mid)], step = Math.max(right - left, foot - top) / 16;
    const look = (cx, cy, n) => {
      for (let i = -n; i <= n; i++) {
        for (let j = -n; j <= n; j++) {
          const w = worth(cx + i * step, cy + j * step);
          if (w > best[2] + 1e-9) best = [cx + i * step, cy + j * step, w];
        }
      }
    };
    look(...mid, 8);
    for (; step > 1e-4; step /= 2) look(best[0], best[1], 2);
    return { x: best[0], y: best[1], r: depthIn(points, best[0], best[1]) };
  }

  // Letters and figures in the units of their own size: a bold W and a capital's height, a figure's width and height.
  // The print stands about the middle of its line.
  const LETTER = [0.62, 0.48], FIGURE = [0.6, 0.76], CLEAR = 0.03;
  const boxFits = (points, x, y, w, h) => [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]]
    .every(([i, j]) => depthIn(points, x + i * w / 2, y + j * h / 2) >= CLEAR);

  // How large a square's letter fits a cell about (x, y), `size` at most.
  export function letterFits(points, x, y, size) {
    while (size > 0.3 && !boxFits(points, x, y, LETTER[0] * size, LETTER[1] * size)) size -= 0.02;
    return size;
  }

  // Where a cell's letter stands and how large a square's it is, and where the number of `figures` characters stands, of
  // the size `small` or as near it as fits: near the top and the left, off the letter, which gives way for it.
  function layCell(points, figures, small, { x, y, r } = widestCircle(points)) {
    const size = Math.min(1, 2.5 * r);
    if (!figures) return { at: [x, y], size, num: [x, y], small };
    const [left, right, top, foot] = boxOf(points), spots = [];
    for (let i = 1; i < 20; i++) for (let j = 1; j < 20; j++) spots.push([left + (right - left) * i / 20, top + (foot - top) * j / 20]);
    const ways = [[x, y], ...spots.sort((a, b) => Math.hypot(a[0] - x, a[1] - y) - Math.hypot(b[0] - x, b[1] - y))];
    const corner = spots.slice().sort((a, b) => a[0] + a[1] - b[0] - b[1]);
    let best = null;
    for (const part of [1, 0.88, 0.76]) {
      const [w, h] = [FIGURE[0] * figures * small * part, FIGURE[1] * small * part];
      const free = corner.filter(([u, v]) => boxFits(points, u, v, w, h));
      for (let k = 1; free.length && k > 0.45; k -= 0.09) {
        const [lw, lh] = LETTER.map((n) => n * size * k);
        for (const [u, v] of ways) {
          let cost = 1.2 * (1 - k) + 0.8 * (1 - part) + Math.hypot(u - x, v - y);
          if (best && cost >= best.cost) break;
          if (!boxFits(points, u, v, lw, lh)) continue;
          const num = free.find(([a, b]) => Math.abs(a - u) >= (w + lw) / 2 + CLEAR || Math.abs(b - v) >= (h + lh) / 2 + CLEAR);
          if (num) cost += 0.5 * (num[0] - left + num[1] - top);
          if (num && (!best || cost < best.cost)) best = { cost, at: [u, v], size: size * k, num, small: small * part };
        }
      }
    }
    return best || { at: [x, y + r * 0.3], size: size * 0.55, num: [x, y - r * 0.55], small: small * 0.7 };
  }

  const PHONE = 344, LEAST = 7.5;   // the px a board is drawn across on a phone, and the least a number's font may be there

  // The board: see board.js for what a shape gives. `has` is false for a cell the paper has not (`blank`).
  export function tiles(size, board, p) {
    const { put, fills = [], step, links, lines = [], side, names = [] } = (board.net ? NETS[board.net] : typedNet)(size, board);
    const has = (x, y) => !!put[tileKey(x, y)] && !(p.blank && p.blank[y][x] === "o");
    const held = Object.keys(put).map((k) => k.split(",").map(Number)).filter(([x, y]) => has(x, y));
    const [left, right, top, foot] = boxOf([...held.map(([x, y]) => put[tileKey(x, y)]), ...fills.map((f) => f.points),
      ...names.map(({ at: [x, y] }) => [[x - 0.4, y - 0.4], [x + 0.4, y + 0.4]])].flat());
    const move = ([x, y]) => [x - left + EDGE, y - top + EDGE];
    const corners = new Map(held.map(([x, y]) => [tileKey(x, y), put[tileKey(x, y)].map(move)]));
    const width = right - left + 2 * EDGE, small = Math.max(0.27, LEAST * width / PHONE), laid = new Map(), near = new Map(), shapes = new Map();

    // The cells that share a side with one: { x, y, long, dx, dy }, the way to each from middle to middle.
    const beside = (x, y) => {
      const key = tileKey(x, y);
      if (!near.has(key)) {
        const mine = corners.get(key), box = mine && boxOf(mine), [cx, cy] = mine ? lay(x, y).middle : [];
        near.set(key, !mine ? [] : links ? linkedTo(x, y, cx, cy) : held.flatMap(([u, v]) => {
          const theirs = corners.get(tileKey(u, v));
          if (theirs === mine) return [];
          const other = boxOf(theirs);
          if (other[0] > box[1] + TOUCH || other[1] < box[0] - TOUCH || other[2] > box[3] + TOUCH || other[3] < box[2] - TOUCH) return [];
          const joint = sharedSide(mine, theirs);
          if (!joint) return [];
          const [ox, oy] = lay(u, v).middle, long = Math.hypot(ox - cx, oy - cy);
          return [{ x: u, y: v, long: lineLong(joint), dx: (ox - cx) / long, dy: (oy - cy) / long }];
        }));
      }
      return near.get(key);
    };
    // The cells that a line joins to one, where no two share a side.
    const linkedTo = (x, y, cx, cy) => links.flatMap(([a, b]) => {
      const other = a[0] === x && a[1] === y ? b : b[0] === x && b[1] === y ? a : null;
      if (!other || !has(...other)) return [];
      const [ox, oy] = lay(...other).middle, long = Math.hypot(ox - cx, oy - cy);
      return [{ x: other[0], y: other[1], long: 1, dx: (ox - cx) / long, dy: (oy - cy) / long }];
    });
    const lay = (x, y) => {
      const key = tileKey(x, y);
      if (!laid.has(key)) {
        const points = corners.get(key), [ox, , oy] = boxOf(points), name = (p.squareLabels && p.squareLabels[y][x]) || "";
        const { text = "" } = (p.marked || []).find((m) => m.x === x && m.y === y) || {}, figures = name.length || text.length;
        // Cells of one shape are laid out once, about their own top left.
        const own = points.map(([u, v]) => [u - ox, v - oy]), alike = `${figures}:${own.map((q) => q.map((v) => v.toFixed(3) - 0)).join()}`;
        if (!shapes.has(alike)) { const circle = widestCircle(own); shapes.set(alike, { circle, ...layCell(own, figures, small, circle) }); }
        const it = shapes.get(alike), [at, num, middle] = [it.at, it.num, [it.circle.x, it.circle.y]].map(([u, v]) => [u + ox, v + oy]);
        // What the page prints in a cell beside its number stands as far on the letter's other side.
        laid.set(key, { ...it, at, num, middle, mark: name ? [2 * at[0] - num[0], num[1]] : num });
      }
      return laid.get(key);
    };
    return {
      tiled: true,
      place: (x, y) => move([x, y]),   // a point of the net's own units (`drawn`)
      width,
      height: foot - top + 2 * EDGE,
      has,
      fills: fills.map((f) => ({ ...f, points: f.points.map(move) })),
      square(x, y) {
        const points = corners.get(tileKey(x, y)), { at, size: big, num, small: figure, mark } = lay(x, y);
        return { sides: { t: [...points, points[0]], r: [], b: [], l: [] }, at, size: big, num, figure, mark };
      },
      // The next cell of the lattice where that one shares a side; else the neighbour that lies nearest to the way of the
      // arrow, two as near taken by turns so that a run of steps stays in its line; else on along the lattice, over a gap.
      step(x, y, dx, dy) {
        if (step && corners.has(tileKey(x, y))) return step(x, y, dx, dy, beside);
        const ways = beside(x, y).map((n) => ({ ...n, on: n.dx * dx + n.dy * dy })).filter((n) => n.on > 0.25);
        if (!ways.length) return [x + dx, y + dy];
        const next = ways.find((n) => n.x === x + dx && n.y === y + dy);
        if (next) return [next.x, next.y];
        const best = Math.max(...ways.map((n) => n.on)), even = (dx ? x : y) % 2 === 0;
        const level = ways.filter((n) => n.on > best - 0.02).sort((a, b) => (dx ? a.dy - b.dy : a.dx - b.dx));
        const pick = level[even ? level.length - 1 : 0];
        return [pick.x, pick.y];
      },
      bars: (board.bars || []).map(([x, y, u, v]) => {
        const one = corners.get(tileKey(x, y));
        return sharedSide(one, corners.get(tileKey(u, v))) || (side && side(one, u - x, v - y));
      }).filter(Boolean),
      lines: lines.map((line) => line.map(move)),
      names: names.map(({ text, at }) => { const [x, y] = move(at); return { text, x, y, turned: 0 }; }),
    };
  }
