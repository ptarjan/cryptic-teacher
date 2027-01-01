  // ---------- the nets of a tiled board that are a figure of their own (`board.net`) ----------
  // tools/nets.py has the same functions for the checks, and says what each figure is; tests/test_nets.py holds the two
  // together. A net gives `put`, each cell's corners clockwise by its place "x,y", and where it needs them: `links`, the pairs
  // of cells that lines join, in place of shared sides; `lines`, drawn beside the cells; `side`, the line of a bar between
  // two cells of a light that share no side, and with `both` it is drawn on either cell; `names`, printed outside, each { text, at }.

  const each = ({ cols, rows }, of) => {
    const put = {};
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) { const points = of(x, y); if (points) put[`${x},${y}`] = points; }
    return put;
  };

  const SIDE = 2;   // of a square with a diamond in it
  const PARTS = { "1,1": [[1, 0], [2, 1], [1, 2], [0, 1]], "0,0": [[0, 0], [1, 0], [0, 1]], "2,0": [[1, 0], [2, 0], [2, 1]],
    "2,2": [[2, 1], [2, 2], [1, 2]], "0,2": [[0, 1], [1, 2], [0, 2]] };
  const diamonds = (size) => ({ put: each(size, (x, y) => {
    const part = PARTS[`${x % 3},${y % 3}`];
    return part && part.map(([u, v]) => [Math.floor(x / 3) * SIDE + u, Math.floor(y / 3) * SIDE + v]);
  }) });

  // A solid of cubes seen from above its south-west corner: its south side, its west side and its plan, one under the
  // other in the rows with a row left between.
  function isometric(size, { heights }) {
    const deep = heights.length, wide = heights[0].length, high = Math.max(...heights.flat()), cos = Math.sqrt(3) / 2;
    const point = (east, north, up) => [cos * (east - north), -(east + north) / 2 - up];
    return {
      put: each(size, (x, y) => {
        if (y >= 2 * high + 2) {
          const j = y - 2 * high - 2, north = deep - j, up = x < wide && heights[j][x];
          return up ? [point(x, north, up), point(x + 1, north, up), point(x + 1, north - 1, up), point(x, north - 1, up)] : null;
        }
        const south = y < high, foot = high - 1 - (south ? y : y - high - 1);
        if (foot < 0 || foot >= high || x >= (south ? wide : deep)) return null;
        if (south) {
          const row = heights.findLastIndex((r) => r[x] > foot), north = deep - 1 - row;
          return row < 0 ? null : [point(x, north, foot + 1), point(x + 1, north, foot + 1), point(x + 1, north, foot), point(x, north, foot)];
        }
        const at = heights[x].findIndex((h) => h > foot), north = deep - x;
        return at < 0 ? null : [point(at, north, foot + 1), point(at, north - 1, foot + 1), point(at, north - 1, foot), point(at, north, foot)];
      }),
      // A light goes on over a step of the solid: a bar there is on the right-hand side or the foot of the first face.
      side: (points, dx, dy) => (dx ? [points[1], points[2]] : dy ? [points[2], points[3]] : null),
    };
  }

  // Rows of squares over columns that bend, each by an arc, to a tip on the middle line.
  const CURVE = 4;
  function shield(size, { straight, tips, split = 0 }) {
    const { cols } = size, mid = (cols - 1) / 2;
    const bend = (k, down) => {
      const far = cols / 2 - k, radius = (tips[k] ** 2 + far ** 2) / (2 * far);
      return k + radius - Math.sqrt(Math.max(0, radius ** 2 - down ** 2));
    };
    const line = (k, j, turned) => Array.from({ length: CURVE + 1 }, (_, i) => {
      const u = bend(k, j + i / CURVE);
      return [turned ? cols - u : u, straight + j + i / CURVE];
    });
    return { put: each(size, (x, y) => {
      if (y < straight) return [[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1]];
      const j = y - straight, k = Math.min(x, cols - 1 - x), inmost = tips.findLastIndex((tip) => tip > j);
      const halved = j < split, middle = Array.from({ length: CURVE + 1 }, (_, i) => [cols / 2, y + i / CURVE]);
      if (halved ? k === mid : inmost <= k && k < mid) return null;
      const [left, right] = halved && k >= inmost ? (x < mid ? [line(k, j), middle] : [middle, line(k, j, true)]) : k === mid ? [line(inmost, j), line(inmost, j, true)] : x < mid ? [line(k, j), line(k + 1, j)] : [line(k + 1, j, true), line(k, j, true)];
      const points = [left[0], ...right, ...left.slice(1).reverse()];
      return points.filter((q, i) => { const p = points[(i || points.length) - 1]; return Math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-6; });
    }) };
  }

  // Half a circle of rings, named round its rim, over a half circle of spaces, and squares under it.
  function dome(size, { layers: rings, spaces, sectors, radius: [out, hub], heights }) {
    const middle = size.cols / 2, wide = sectors.length / spaces, tops = { [rings + 1]: out };
    for (let y = rings + 1; y < size.rows; y++) tops[y + 1] = tops[y] + (heights ? heights[y - rings - 1] : 1);
    const at = (radius, x) => { const turn = Math.PI * x / sectors.length; return [middle - radius * Math.cos(turn), out - radius * Math.sin(turn)]; };
    const arc = (radius, x, n) => Array.from({ length: 2 * n + 1 }, (_, i) => at(radius, x + i / 2));
    const deep = (out - hub) / rings;
    return {
      put: each(size, (x, y) => {
        if (y > rings) return [[x, tops[y]], [x + 1, tops[y]], [x + 1, tops[y + 1]], [x, tops[y + 1]]];
        if (x >= sectors.length || (y === rings && x % wide)) return null;
        return y === rings ? [[middle, out], ...arc(hub, x, wide)] : [...arc(out - y * deep, x, 1), ...arc(out - (y + 1) * deep, x, 1).reverse()];
      }),
      names: sectors.map((text, x) => ({ text, at: at(out + 0.45, x + 0.5) })),
    };
  }

  // Layers of circles about one in the middle, joined by lines.
  const ROUND = 0.46;
  function circles(size, { sides, corners, joins }) {
    const apart = 1.15 / Math.cos(Math.PI / sides), layer = (y) => Math.max(1, sides * y);
    const corner = (k, y) => [apart * y * Math.sin(2 * Math.PI * k / sides), -apart * y * Math.cos(2 * Math.PI * k / sides)];
    const spot = (x, y) => {
      if (!y) return [0, 0];
      const k = Math.floor(x / y), part = x % y / y, [a, b] = [corner(k, y), corner(k + 1, y)];
      return [a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part];
    };
    const links = [];
    for (let y = 0; y < size.rows; y++) {
      for (let x = 0; x < layer(y); x++) {
        if (y) links.push([[x, y], [(x + 1) % layer(y), y]]);
        if (y + 1 === size.rows) continue;
        const k = y ? Math.floor(x / y) : 0, i = y ? x % y : 0, next = layer(y + 1);
        const out = !y ? Array.from({ length: next }, (_, n) => n) : joins === "edges" ? (i ? [] : [k * (y + 1)])
          : [k * (y + 1) + i, k * (y + 1) + i + 1, ...(i ? [] : [(k * (y + 1) - 1 + next) % next])];
        for (const n of out) links.push([[x, y], [n, y + 1]]);
      }
    }
    const lines = links.map(([a, b]) => {
      const [[ax, ay], [bx, by]] = [spot(...a), spot(...b)], long = Math.hypot(bx - ax, by - ay), [u, v] = [(bx - ax) / long * ROUND, (by - ay) / long * ROUND];
      return [[ax + u, ay + v], [bx - u, by - v]];
    });
    return {
      put: each(size, (x, y) => {
        if (x >= layer(y)) return null;
        const [u, v] = spot(x, y);
        return Array.from({ length: 24 }, (_, i) => [u + ROUND * Math.sin(i * Math.PI / 12), v - ROUND * Math.cos(i * Math.PI / 12)]);
      }),
      links,
      lines,
      names: corners.map((text, k) => { const [u, v] = corner(k, size.rows - 1), long = Math.hypot(u, v); return { text, at: [u + u / long * 0.85, v + v / long * 0.85] }; }),
    };
  }

  // A globe as two round maps side by side: the left one's pole and its rings outwards, then the right one's inwards and its pole.
  const POLE = 1.9, DEEP = 1.2, APART = 0.6, PIECES = 3;
  function globe(size, { hemispheres: [left, right], turn }) {
    const { cols, rows } = size, one = 360 / cols, far = 2 * POLE + DEEP * (left + right) + APART;
    return {
      put: each(size, (x, y) => {
        const west = y <= left, middle = west ? 0 : far, ring = west ? y : rows - 1 - y;
        if (!ring && x) return null;
        const start = west ? turn[0] + one * (cols - 1 - x) : turn[1] + one * (x - 1);
        const arc = (radius, pieces) => Array.from({ length: pieces + 1 }, (_, i) => {
          const t = (start + one * i / PIECES) * Math.PI / 180;
          return [middle + radius * Math.sin(t), -radius * Math.cos(t)];
        });
        return ring ? [...arc(POLE + DEEP * ring, PIECES), ...arc(POLE + DEEP * (ring - 1), PIECES).reverse()] : arc(POLE, cols * PIECES - 1);
      }),
      // A bar between the maps is on the rim of each.
      side: (points, dx, dy) => (dy ? points.slice(0, PIECES + 1) : null),
      both: true,
      // The way of the arrow on the page; outwards from a rim, over it to the other map.
      step(x, y, dx, dy, beside) {
        const ways = beside(x, y).map((n) => ({ ...n, on: n.dx * dx + n.dy * dy })).filter((n) => n.on > 0.25).sort((a, b) => b.on - a.on);
        if (ways.length) return [ways[0].x, ways[0].y];
        return [x, y === left ? left + 1 : y === left + 1 ? left : y];
      },
    };
  }

  export const FIGURES = { diamonds, isometric, shield, dome, circles, globe };
