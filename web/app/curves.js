  // ---------- cells between typed `curves`: circles and straight lines that cross (`board` of the shape `tiles`) ----------
  // tools/curves.py works out the same corners, step for step, and has the checks; tests/test_curves.py holds the two together.
  // An angle grows clockwise, as y runs down, and so does a cell's outline.

  const NEAR = 0.02;     // two crossings no further apart are one, and a line that ends so near a curve ends on it
  const STEP = 7.5, SHORT = 0.1;   // degrees of a circle to one straight piece of a side, and the least length of one
  const AHEAD = 0.3;     // how far along two lines are told apart that leave a crossing side by side
  const far = ([a, b], [c, d]) => Math.hypot(a - c, b - d);

  // How far (px, py) lies inside a polygon: the way to its nearest side, below 0 outside.
  export function depthIn(points, px, py) {
    let inside = false, near = Infinity;
    points.forEach(([ax, ay], i) => {
      const [bx, by] = points[(i + 1) % points.length], [dx, dy] = [bx - ax, by - ay];
      if ((ay > py) !== (by > py) && px < ax + (py - ay) / dy * dx) inside = !inside;
      const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy || 1)));
      near = Math.min(near, Math.hypot(ax + t * dx - px, ay + t * dy - py));
    });
    return inside ? near : -near;
  }
  const areaOf = (points) => points.reduce((sum, [ax, ay], i) => { const [bx, by] = points[(i + 1) % points.length]; return sum + ax * by - bx * ay; }, 0) / 2;

  // The centre of a cell's area.
  export function areaMiddle(points) {
    const sum = (k) => points.reduce((all, a, i) => { const b = points[(i + 1) % points.length]; return all + (a[k] + b[k]) * (a[0] * b[1] - b[0] * a[1]); }, 0);
    return [0, 1].map((k) => sum(k) / 6 / areaOf(points));
  }

  // Every copy of a typed cell or curve, itself first: how many columns and rows on it is, and where it lays a point.
  // Each step of a `repeat` moves it on `by` so much, or turns it `turn` degrees clockwise `about` a place.
  function moved([x, y], { by, turn, about }, n) {
    if (turn === undefined) return [x + n * by[0], y + n * by[1]];
    const a = n * turn * Math.PI / 180, [u, v] = [x - about[0], y - about[1]];
    return [about[0] + u * Math.cos(a) - v * Math.sin(a), about[1] + u * Math.sin(a) + v * Math.cos(a)];
  }
  export const repeated = ({ repeat = [] }) => repeat.reduce((all, step) => all.flatMap(({ at, lay }) =>
    Array.from({ length: step.times }, (_, n) => ({ at: at.map((v, k) => v + n * (step.at || [0, 0])[k]), lay: (q) => moved(lay(q), step, n) }))),
  [{ at: [0, 0], lay: (q) => q }]);

  // How far (x, y) is from a curve: a circle [x, y, radius] or a line [x, y, u, v].
  function off(curve, x, y) {
    if (curve.length === 3) return Math.abs(Math.hypot(x - curve[0], y - curve[1]) - curve[2]);
    const [ax, ay, bx, by] = curve, [dx, dy] = [bx - ax, by - ay];
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
    return Math.hypot(ax + t * dx - x, ay + t * dy - y);
  }

  // The points where two curves cross or touch.
  function meet(one, two) {
    if (one.length < two.length) [one, two] = [two, one];
    if (two.length === 4) {
      const [ax, ay, bx, by] = one, [cx, cy, dx, dy] = two, [u, v, s, t] = [bx - ax, by - ay, dx - cx, dy - cy], cross = u * t - v * s;
      const ends = [[one, two], [two, one]].flatMap(([line, other]) => [line.slice(0, 2), line.slice(2)].filter(([x, y]) => off(other, x, y) < NEAR));
      if (Math.abs(cross) < 1e-9 || ends.length) return ends;
      const [m, n] = [((cx - ax) * t - (cy - ay) * s) / cross, ((cx - ax) * v - (cy - ay) * u) / cross];
      return m >= 0 && m <= 1 && n >= 0 && n <= 1 ? [[ax + m * u, ay + m * v]] : [];
    }
    if (one.length === 4) {
      const [ax, ay, bx, by] = one, [cx, cy, r] = two, long = Math.hypot(bx - ax, by - ay), [ux, uy] = [(bx - ax) / long, (by - ay) / long];
      const foot = (cx - ax) * ux + (cy - ay) * uy, high = (cx - ax) * uy - (cy - ay) * ux;
      if (Math.abs(high) > r + NEAR / 10) return [];
      const half = Math.sqrt(Math.max(0, r * r - high * high));
      return [foot - half, foot + half].filter((w) => w >= -NEAR && w <= long + NEAR).map((w) => Math.max(0, Math.min(long, w))).map((w) => [ax + w * ux, ay + w * uy]);
    }
    const [ax, ay, r] = one, [bx, by, s] = two, d = Math.hypot(bx - ax, by - ay);
    if (d < NEAR || d > r + s + NEAR / 10 || d < Math.abs(r - s) - NEAR / 10) return [];
    const along = (d * d + r * r - s * s) / (2 * d), half = Math.sqrt(Math.max(0, r * r - along * along)), [ux, uy] = [(bx - ax) / d, (by - ay) / d];
    return [1, -1].map((k) => [ax + along * ux - k * half * uy, ay + along * uy + k * half * ux]);
  }

  // The crossings, and the pieces of curve from one to the next: { a, b, points, arc }.
  function network({ curves }) {
    const laid = [];
    curves.forEach((item) => repeated(item).forEach(({ lay }) => {
      const shapes = item.circle ? [[...lay(item.circle.slice(0, 2)), item.circle[2]]] : item.points.slice(1).map((q, k) => [...lay(item.points[k]), ...lay(q)]);
      shapes.forEach((shape) => {
        if (!laid.some((old) => old.length === shape.length && old.every((v, k) => Math.abs(v - shape[k]) < NEAR))) laid.push(shape);
      });
    }));
    const nodes = [], on = laid.map(() => new Set()), edges = [];
    const node = (q) => { const k = nodes.findIndex((p) => far(p, q) < NEAR); return k < 0 ? nodes.push(q) - 1 : k; };
    laid.forEach((one, i) => laid.slice(i + 1).forEach((two, j) => meet(one, two).forEach((q) => { const k = node(q); on[i].add(k); on[i + 1 + j].add(k); })));
    laid.forEach((shape, i) => {
      if (shape.length === 4) {
        const [ax, ay, bx, by] = shape, along = (k) => (nodes[k][0] - ax) * (bx - ax) + (nodes[k][1] - ay) * (by - ay);
        on[i].add(node([ax, ay])).add(node([bx, by]));
        const run = [...on[i]].sort((a, b) => along(a) - along(b));
        run.slice(1).forEach((b, k) => edges.push({ a: run[k], b, points: [nodes[run[k]], nodes[b]] }));
        return;
      }
      const [x, y, r] = shape;
      if (!on[i].size) on[i].add(node([x, y - r]));
      const at = (k) => Math.atan2(nodes[k][1] - y, nodes[k][0] - x), run = [...on[i]].sort((a, b) => at(a) - at(b)), whole = 2 * Math.PI;
      run.forEach((a, k) => {
        const b = run[(k + 1) % run.length], turn = (at(b) - at(a) + whole) % whole || whole;
        const pieces = Math.max(1, Math.min(Math.ceil(turn * 180 / Math.PI / STEP - 1e-6), Math.floor(r * turn / SHORT)));
        const between = Array.from({ length: pieces - 1 }, (_, n) => at(a) + turn * (n + 1) / pieces).map((v) => [x + r * Math.cos(v), y + r * Math.sin(v)]);
        edges.push({ a, b, points: [nodes[a], ...between, nodes[b]], arc: [x, y, r, at(a), turn] });
      });
    });
    const once = [];   // a side two curves lie along is one
    edges.forEach((edge) => {
      const { a, b, points } = edge, n = points.length;
      const mid = n > 2 ? points[n >> 1] : [0, 1].map((k) => (points[0][k] + points[1][k]) / 2);
      if (!once.some((o) => Math.min(a, b) === Math.min(o.a, o.b) && Math.max(a, b) === Math.max(o.a, o.b)
        && ((n === 2 && o.points.length === 2) || far(mid, o.mid) < NEAR))) once.push({ ...edge, mid });
    });
    return { nodes, edges: once };
  }

  // The point `along` an edge from its first end, or from its last.
  function ahead({ points, arc }, back, along) {
    if (arc) {
      const [x, y, r, start, turn] = arc, a = back ? start + turn - along / r : start + along / r;
      return [x + r * Math.cos(a), y + r * Math.sin(a)];
    }
    const [p, q] = back ? [points[1], points[0]] : points, part = along / far(p, q);
    return [p[0] + (q[0] - p[0]) * part, p[1] + (q[1] - p[1]) * part];
  }

  // Every way round that keeps the paper beside it on the right: clockwise round a cell, the other way round the outside.
  function outlines(board) {
    const { nodes, edges } = network(board), leaving = nodes.map(() => []), after = {}, seen = new Set(), out = [];
    edges.forEach(({ a, b }, n) => { leaving[a].push([n, false]); leaving[b].push([n, true]); });
    leaving.forEach((ways, k) => {
      const along = Math.min(AHEAD, ...ways.map(([n]) => (edges[n].arc ? edges[n].arc[2] * edges[n].arc[4] : far(...edges[n].points)) / 2));
      const turned = ways.map((way) => { const [x, y] = ahead(edges[way[0]], way[1], along); return { way, at: Math.atan2(y - nodes[k][1], x - nodes[k][0]) }; })
        .sort((a, b) => a.at - b.at).map(({ way }) => way);
      // Who comes in along one goes out by the next on the right.
      turned.forEach(([n, back], i) => { after[`${n},${!back}`] = turned[(i || turned.length) - 1]; });
    });
    edges.forEach((_, first) => [false, true].forEach((way) => {
      const points = [];
      for (let [n, back] = [first, way]; !seen.has(`${n},${back}`); [n, back] = after[`${n},${back}`]) {
        seen.add(`${n},${back}`);
        points.push(...(back ? edges[n].points.slice().reverse() : edges[n].points).slice(0, -1));
      }
      if (points.length) out.push(points);
    }));
    return out;
  }

  // Each cell is the piece round the point typed `in` it.
  export function curvedNet(size, board) {
    const put = {}, pieces = outlines(board).map((points) => ({ points, area: areaOf(points) })).filter(({ area }) => area > 0).sort((a, b) => a.area - b.area);
    board.cells.forEach((cell) => repeated(cell).forEach(({ at, lay }) => {
      const [x, y] = lay(cell.in), piece = pieces.find(({ points }) => depthIn(points, x, y) > 0);
      if (piece) put[`${cell.at[0] + at[0]},${cell.at[1] + at[1]}`] = piece.points;
    }));
    return { put };
  }
