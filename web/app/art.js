// The artwork a page prints behind and over its grid (`drawn`, docs/PUZZLE_FORMAT.md): shapes in squares from the grid's
// top left corner, or in a board's units from its centre. Everything is worked out as points here and written out by us,
// so nothing of a file's text reaches the page as typed. No page and no state: tools/draw_art.py runs it under node.
// tools/drawn_art.py works out the same points for the checks; tests/test_drawn_art.py holds the two alike.
import { ZODIAC } from "./signs.js";
import { esc } from "./text.js";

  const NUMBER = /^-?(?:\d+(?:\.\d+)?|\.\d+)$/;
  const TAKES = { M: 2, L: 2, C: 6, Q: 4, A: 7, Z: 0 };
  // The commands of a `path`, [letter, numbers], or null where it is anything but M L C Q A Z with plain numbers.
  function parsePath(text) {
    const words = String(text).replace(/([A-Za-z])/g, " $1 ").split(/[\s,]+/).filter(Boolean), out = [];
    let letter = null, i = 0;
    while (i < words.length) {
      if (/^[A-Za-z]$/.test(words[i])) {
        letter = words[i++];
        if (!(letter in TAKES) || (!out.length && letter !== "M")) return null;
        if (letter === "Z") { out.push(["Z", []]); letter = null; continue; }
      } else if (letter === null) return null;
      const taken = words.slice(i, i += TAKES[letter]);
      if (taken.length < TAKES[letter] || !taken.every((w) => NUMBER.test(w))) return null;
      const n = taken.map(Number);
      if (letter === "A" && (n[0] <= 0 || n[1] <= 0 || ![n[3], n[4]].every((f) => f === 0 || f === 1))) return null;
      out.push([letter, n]);
      if (letter === "M") letter = "L";   // more places after a start are lines, as in SVG
    }
    return out.length > 1 ? out : null;
  }

  const STEPS = 24;  // straight pieces to a curve
  // The points of an arc of SVG's kind from (x0, y0), its start left out.
  function arcPoints(x0, y0, [rx, ry, turn, large, sweep, x, y]) {
    if (x0 === x && y0 === y) return [];
    const phi = turn * Math.PI / 180, cos = Math.cos(phi), sin = Math.sin(phi);
    const dx = (x0 - x) / 2, dy = (y0 - y) / 2, u = cos * dx + sin * dy, v = cos * dy - sin * dx;
    const grow = Math.max(1, Math.sqrt((u / rx) ** 2 + (v / ry) ** 2));
    rx *= grow; ry *= grow;
    const rest = Math.max(0, (rx * ry) ** 2 - (rx * v) ** 2 - (ry * u) ** 2) / ((rx * v) ** 2 + (ry * u) ** 2);
    const k = (large === sweep ? -1 : 1) * Math.sqrt(rest), cu = k * rx * v / ry, cv = -k * ry * u / rx;
    const from = Math.atan2((v - cv) / ry, (u - cu) / rx);
    let by = Math.atan2((-v - cv) / ry, (-u - cu) / rx) - from;
    if (sweep && by < 0) by += 2 * Math.PI;
    if (!sweep && by > 0) by -= 2 * Math.PI;
    const n = Math.max(2, Math.ceil(2 * STEPS * Math.abs(by) / Math.PI)), mx = (x0 + x) / 2, my = (y0 + y) / 2;
    return Array.from({ length: n }, (_, i) => {
      const a = from + by * (i + 1) / n, p = rx * Math.cos(a) + cu, q = ry * Math.sin(a) + cv;
      return i === n - 1 ? [x, y] : [cos * p - sin * q + mx, sin * p + cos * q + my];
    });
  }

  // The lines of a path's commands: [{ points, closed }].
  function pathLines(commands) {
    const out = [];
    let line = null;
    const at = () => line.points[line.points.length - 1];
    for (const [letter, n] of commands) {
      if (letter === "M") { line = { points: [n], closed: false }; out.push(line); continue; }
      if (line.closed) { line = { points: [line.points[0]], closed: false }; out.push(line); }
      const [x0, y0] = at();
      if (letter === "Z") line.closed = true;
      else if (letter === "L") line.points.push(n);
      else if (letter === "A") line.points.push(...arcPoints(x0, y0, n));
      else for (let i = 1; i <= STEPS; i++) {
        const t = i / STEPS, s = 1 - t;
        line.points.push(letter === "Q"
          ? [0, 1].map((k) => s * s * [x0, y0][k] + 2 * s * t * n[k] + t * t * n[2 + k])
          : [0, 1].map((k) => s ** 3 * [x0, y0][k] + 3 * s * s * t * n[k] + 3 * s * t * t * n[2 + k] + t ** 3 * n[4 + k]));
      }
    }
    return out.filter((l) => l.points.length > 1);
  }

  // A place in a drawing, [a, b, c, d, e, f] as SVG's matrix has it.
  const SAME = [1, 0, 0, 1, 0, 0];
  const times = ([a, b, c, d, e, f], [g, h, i, j, k, l]) =>
    [a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j, a * k + c * l + e, b * k + d * l + f];
  const put = ([a, b, c, d, e, f], [x, y]) => [a * x + c * y + e, b * x + d * y + f];
  const turned = (deg, [x, y] = [0, 0]) => {
    const a = deg * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a);
    return [cos, sin, -sin, cos, x - cos * x + sin * y, y - sin * x - cos * y];
  };
  const placed = ({ at = [0, 0], turn = 0, size = 1 }) => times([1, 0, 0, 1, ...at], times(turned(turn), [size, 0, 0, size, 0, 0]));
  // Where each copy of a shape stands: those of its `repeat`, then those again in its `mirror`.
  function copies({ repeat, mirror = {} }) {
    let out = [SAME];
    if (repeat) {
      const { times: n, step, turn, about } = repeat;
      out = Array.from({ length: n }, (_, i) => (step ? [1, 0, 0, 1, i * step[0], i * step[1]] : turned(i * turn, about)));
    }
    if ("x" in mirror) out = out.concat(out.map((m) => times([-1, 0, 0, 1, 2 * mirror.x, 0], m)));
    if ("y" in mirror) out = out.concat(out.map((m) => times([1, 0, 0, -1, 0, 2 * mirror.y], m)));
    return out;
  }

  const oval = (cx, cy, rx, ry, turn = 0) => {
    const n = 4 * STEPS, m = turned(turn, [cx, cy]);
    return [{ closed: true, points: Array.from({ length: n }, (_, i) => {
      const a = 2 * Math.PI * i / n;
      return put(m, [cx + rx * Math.cos(a), cy + ry * Math.sin(a)]);
    }) }];
  };
  function outlinesOf(s) {
    if (s.points) return [{ points: s.points, closed: !!s.closed }];
    if (s.path) return pathLines(parsePath(s.path) || []);
    if (s.circle) return oval(s.circle[0], s.circle[1], s.circle[2], s.circle[2]);
    return oval(...s.ellipse);
  }
  const area = (points) => points.reduce((sum, [x, y], i) => {
    const [u, v] = points[(i + 1) % points.length];
    return sum + x * v - u * y;
  }, 0);

  // Every shape of `s` as it is drawn, in order: { shape, lines, scale } or, for words, { shape, at, turn, high }.
  // The copies of one shape are one drawing, so that two halves that meet leave no seam between them.
  function laid(s, m = SAME) {
    const inner = s.sign ? ZODIAC[s.sign] : s.shapes;
    if (inner) return copies(s).flatMap((c) => inner.flatMap((one) => laid(one, times(times(m, c), placed(s)))));
    if ("words" in s) {
      return copies(s).map((c) => {
        const [a, b, , , x, y] = times(times(m, c), placed({ at: s.at, turn: s.turn }));
        return { shape: s, at: [x, y], turn: Math.atan2(b, a) * 180 / Math.PI, high: s.size * Math.hypot(a, b) };
      });
    }
    const own = outlinesOf(s), scale = Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2]));
    return [{ shape: s, scale, lines: copies(s).flatMap((c) => {
      const lines = own.map((l) => ({ closed: l.closed, points: l.points.map((p) => put(times(m, c), p)) }));
      // All copies run the same way round: a shape and its mirror image would cancel out where they overlap.
      return s.fill && lines.reduce((sum, l) => sum + area(l.points), 0) < 0 ? lines.map((l) => ({ ...l, points: [...l.points].reverse() })) : lines;
    }) }];
  }

  const CAPITAL = 0.72;    // a capital's height to its font's
  const LETTER_WIDE = 0.68;  // a letter's width to its font's, about
  const NARROW = { I: 0.4 };  // and the letters much narrower: tools/drawn_art.py says the same
  const wordsBox = ({ shape, at: [x, y], turn, high }) => {
    const w = [...shape.words].reduce((sum, c) => sum + (NARROW[c] || LETTER_WIDE), 0) * high / CAPITAL / 2, h = high / 2;
    return [[-w, -h], [w, -h], [w, h], [-w, h]].map((p) => put(times([1, 0, 0, 1, x, y], turned(turn)), p));
  };
  const ASCENT = 0.74, DESCENT = 0.24;  // how far a font's tall letters and its tails reach from the line it stands on
  const TAILS = /[gjpqyQ()[\]{}|/,;@$]/;
  const GAP_EDGE = 0.06;      // the paper left between words and the squares of the gap they stand in
  // Level words in a gap between rows of squares, or beyond the first or last row, as the gap holds them: moved off the
  // squares they run over, and made smaller where the gap is too low for them. Any other words, and words that already
  // fit, stay as they are. `settled` in tools/drawn_art.py works out the same.
  function settled(s, { cols, rows }, white) {
    if (!("words" in s) || s.turn || s.repeat || s.layer) return s;
    const [x, y] = s.at, [[left], [right]] = wordsBox({ shape: s, at: s.at, turn: 0, high: s.size });
    const first = Math.max(0, Math.floor(left + 1e-9)), last = Math.min(cols, Math.ceil(right - 1e-9));
    let top = -Infinity, foot = Infinity;
    for (let r = 0; r < rows; r++) for (let c = first; c < last; c++) {
      if (!white(c, r)) continue;
      if (r + 1 <= y) top = Math.max(top, r + 1);
      else if (r >= y) foot = Math.min(foot, r);
      else return s;
    }
    if (y === top || y === foot) return s;
    const tail = TAILS.test(s.words) ? DESCENT : 0, font = s.size / CAPITAL, line = y + s.size / 2;
    if (line - ASCENT * font >= top - 1e-9 && line + tail * font <= foot + 1e-9) return s;
    const fit = Math.min(font, (foot - top - 2 * GAP_EDGE) / (ASCENT + tail));
    const on = Math.min(Math.max(line, top + GAP_EDGE + ASCENT * fit), foot - GAP_EDGE - tail * fit);
    return { ...s, at: [x, on - fit * CAPITAL / 2], size: fit * CAPITAL };
  }
  // [left, top, right, bottom] of what `shapes` draw.
  function bounds(shapes) {
    const all = shapes.flatMap((s) => laid(s)).flatMap((one) => (one.lines ? one.lines.flatMap((l) => l.points) : wordsBox(one)));
    return [0, 1].map((k) => Math.min(...all.map((p) => p[k]))).concat([0, 1].map((k) => Math.max(...all.map((p) => p[k]))));
  }

  // A plain line of points, the one form there was at first: drawn as it always was, in the page's ink where it leaves the grid.
  const isPlain = (s) => !!s.points && !["closed", "fill", "angle", "width", "line", "layer", "mirror", "repeat"].some((k) => k in s);
  const isBehind = (s) => s.layer === "behind" || s.layer === "both";

  const f3 = (v) => String(+v.toFixed(3));
  const pathOf = (lines) => lines.map((l) => "M" + l.points.map((p) => p.map(f3).join(" ")).join("L") + (l.closed ? "Z" : "")).join("");

  // The textures a shape may be filled with, as tiles of `grain` squares: { size, ink } in the tile's own units.
  const TEXTURES = {
    hatch: { size: [1, 0.2], ink: '<path d="M0 .1H1" stroke-width=".05"/>' },
    stipple: { size: [0.3, 0.3], ink: '<path d="M.05 .07h0M.2 .03h0M.13 .17h0M.27 .15h0M.05 .25h0M.21 .26h0" stroke-width=".05" stroke-linecap="round"/>' },
    brick: { size: [0.6, 0.4], ink: '<path d="M0 .02H.6M0 .22H.6M.1 .02V.22M.4 .22V.42M.4 0V.02" stroke-width=".035"/>' },
  };
  // What draws one layer of art. `name` begins the ids of its textures, and `grain` makes them coarser on a grid whose
  // squares come out small on a phone.
  function artist(name, grain = 1, off = "") {
    const tiles = new Map();
    const tile = (kind, angle = 45) => {
      const id = `${name}-${kind}${kind === "hatch" ? "-" + String(angle).replace(/[^\d]/g, "_") + (angle < 0 ? "n" : "") : ""}`;
      const { size: [w, h], ink } = TEXTURES[kind];
      tiles.set(id, `<pattern id="${id}" class="tile" patternUnits="userSpaceOnUse" width="${w}" height="${h}" ` +
        `patternTransform="scale(${f3(grain)})${kind === "hatch" ? ` rotate(${f3(-angle)})` : ""}">${ink}</pattern>`);
      return `url(#${id})`;
    };
    function one(it, part) {
      const s = it.shape;
      if (!it.lines) {
        const size = it.high / CAPITAL;
        return part === "line" ? "" : `<text class="${s.fill === "paper" ? "f-paper" : "f-black"}" transform="translate(${it.at.map(f3).join(" ")})` +
          `${it.turn ? ` rotate(${f3(it.turn)})` : ""}" y="${f3(it.high / 2)}" font-size="${f3(size)}">${esc(s.words)}</text>`;
      }
      const d = pathOf(it.lines), textured = s.fill in TEXTURES;
      const fill = !s.fill || part === "line" ? "" : `<path class="${textured ? "f-paper" : "f-" + s.fill}" d="${d}"/>` +
        (textured ? `<path class="textured" fill="${tile(s.fill, s.angle)}" d="${d}"/>` : "");
      // A `tint` is printed on the squares themselves: the whole shape is left off the `off` squares, printed white.
      const kept = (svg) => (off && s.fill === "tint" ? `<g clip-path="url(#${name}-white)">${svg}</g>` : svg);
      if (s.line === false || part === "fill") return kept(fill);
      const own = typeof s.width === "number";
      // A width in squares has its dashes in squares too, as long beside it as the style sheet's are beside a plain line.
      const drawn = (dd, dashed) => `<path class="${["edge-line", own ? "" : s.width || "", dashed ? "dashed" : ""].filter(Boolean).join(" ")}" d="${dd}"` +
        (own ? ` style="stroke-width:${f3(s.width * it.scale)}${dashed ? `;stroke-dasharray:${f3(3.5 * s.width * it.scale)} ${f3(2.5 * s.width * it.scale)}` : ""}"` : ' vector-effect="non-scaling-stroke"') + "/>";
      const heads = s.arrow ? it.lines.map((l) => ({ closed: false, points: arrowHead(l.points) })) : [];
      return kept(fill + drawn(d, s.dashed) + (heads.length ? drawn(pathOf(heads)) : ""));
    }
    return {
      // `part`: "fill" or "line" alone, for a shape whose fill lies behind the squares and whose edge lies over them.
      draw: (s, part) => laid(s).map((it) => one(it, part)).join(""),
      // Paper over what a closed shape leaves outside it, for the corners its edge cuts off the squares.
      outside: (s) => `<path class="f-paper" fill-rule="evenodd" d="M-99-99H199V199H-99Z${laid(s).filter((it) => it.lines).map((it) => pathOf(it.lines)).join("")}"/>`,
      defs: () => {
        const white = off && `<clipPath id="${name}-white"><path clip-rule="evenodd" d="M-99-99H199V199H-99Z${off}"/></clipPath>`;
        return tiles.size || white ? `<defs>${[...tiles.values()].join("")}${white}</defs>` : "";
      },
    };
  }

  // The two strokes of the arrowhead at the end of a line, in squares.
  function arrowHead(points) {
    const [[x0, y0], [x, y]] = points.slice(-2);
    const back = Math.atan2(y0 - y, x0 - x);
    return [back - 0.5, null, back + 0.5].map((a) =>
      (a === null ? [x, y] : [x + 0.25 * Math.cos(a), y + 0.25 * Math.sin(a)]).map((v) => +v.toFixed(3)));
  }

  // How coarse the textures are drawn on a grid with its art `wide` squares across.
  const grainOf = (wide) => Math.min(2, Math.max(1, wide / 15));

  const inside = (lines, x, y) => lines.reduce((n, { points }) => points.reduce((k, [x0, y0], i) => {
    const [x1, y1] = points[(i + 1) % points.length], left = (x1 - x0) * (y - y0) - (x - x0) * (y1 - y0);
    return k + (y0 <= y && y1 > y && left > 0) - (y0 > y && y1 <= y && left < 0);
  }, n), 0) !== 0;

  const asGroup = ({ layer, ...shape }, at) => ({ shapes: [shape], at, ...(layer ? { layer } : {}) });
  const ART_SIDES = ["top", "right", "bottom", "left"];
  // What the grid of puzzle `p` needs of its art, or null where it prints none and stands in one piece. `white(x, y)` says
  // whether a square is shown there, `board` is the grid's shape (board.js) and `name` begins the ids used.
  //   out      how many squares it runs out past each side
  //   near     how many of those, left and right together, may be taken from the squares on a phone
  //   sheet    the drawing stands on a sheet of the grid's own paper, for it is shaded or lies behind the squares
  //   through  whether nothing hides the drawing at a square: `blank`, or black and joined on to a barred grid's edge
  //   behind, over   the two layers' drawings
  export function artOf(p, { white, board, name = "art" }) {
    // On a round board a plain line's places are columns clockwise and rings in; any other shape has the board's own units.
    // On a board of `curves` every shape is in the curves' own units: one that is no plain line goes there as a group moved as a whole.
    const onRings = (s) => (board && p.board && p.board.curves && !isPlain(s) ? asGroup(s, board.place(0, 0).map((v, k) => v - from[k])) : board && board.place && isPlain(s) ? { ...s, points: s.points.map(([x, y]) => board.place(x, y).map((v, k) => +(v - from[k]).toFixed(3))) } : s);
    const wide = board ? board.width : p.dimensions.cols, high = board ? board.height || board.width : p.dimensions.rows;
    const from = board ? [wide / 2, high / 2] : [0, 0];
    const items = (p.drawn || []).map((s) => (board ? onRings(s) : settled(s, p.dimensions, white))), { cols, rows } = p.dimensions, parts = p.numberedParts || [];
    // Diagrams with nothing but white paper between them stand apart, with no frame round them all.
    const partOf = (x, y) => parts.some((q) => x >= q.x && x < q.x + q.cols && y >= q.y && y < q.y + q.rows);
    const paper = (x, y) => !!p.blank && p.blank[y][x] === "o", every = Array.from({ length: rows * cols }, (_, i) => [i % cols, Math.floor(i / cols)]);
    const apart = parts.length > 0 && every.some(([x, y]) => !partOf(x, y)) && every.every(([x, y]) => partOf(x, y) || paper(x, y));
    if (!items.length && !apart) return null;
    const runs = (shapes) => {
      if (!shapes.length) return { top: 0, right: 0, bottom: 0, left: 0 };
      const [l, t, r, b] = bounds(shapes);
      return { top: Math.max(0, -t - from[1]), right: Math.max(0, r + from[0] - wide), bottom: Math.max(0, b + from[1] - high), left: Math.max(0, -l - from[0]) };
    };
    const out = runs(items), shaped = items.filter((s) => !isPlain(s)), past = runs(shaped);
    const behind = items.some(isBehind), alone = !board && (behind || apart);
    if (shaped.length) for (const side of ART_SIDES) if (out[side]) out[side] += 0.05;  // half the line's own width
    const both = out.left + out.right, roomy = shaped.length || ART_SIDES.some((side) => out[side] > 3);

    // The squares nothing is shown at, from the edge inwards.
    const clear = new Set(), key = (x, y) => y * cols + x;
    if (alone) {
      const ahead = [];
      for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
        if (white(x, y)) continue;
        if (paper(x, y)) clear.add(key(x, y));
        else if (p.bars && behind && (!x || !y || x === cols - 1 || y === rows - 1)) ahead.push([x, y]);
      }
      while (ahead.length) {
        const [x, y] = ahead.pop();
        if (x < 0 || y < 0 || x >= cols || y >= rows || white(x, y) || clear.has(key(x, y))) continue;
        clear.add(key(x, y));
        ahead.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]);
      }
    }
    const through = (x, y) => x < 0 || y < 0 || x >= cols || y >= rows || clear.has(key(x, y));
    const cells = (test, by = 0) => {
      let d = "";
      for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) if (test(x, y)) d += `M${f3(x - by)} ${f3(y - by)}h${f3(1 + 2 * by)}v${f3(1 + 2 * by)}h${f3(-1 - 2 * by)}Z`;
      return d;
    };
    const rim = () => {
      let d = "";
      for (let y = 0; y <= rows; y++) for (let x = 0; x <= cols; x++) {
        if (x < cols && through(x, y - 1) !== through(x, y)) d += `M${x} ${y}h1`;
        if (y < rows && through(x - 1, y) !== through(x, y)) d += `M${x} ${y}v1`;
      }
      return `<path class="rim" d="${d}" vector-effect="non-scaling-stroke"/>`;
    };

    const grain = grainOf(wide + both), svg = (cls, ink, inner) => (inner ? `<svg class="${cls}" viewBox="0 0 ${board ? wide.toFixed(3) : wide} ${board ? high.toFixed(3) : high}" ` +
      `preserveAspectRatio="none" aria-hidden="true">${ink ? ink.defs() : ""}${board ? `<g transform="translate(${from.map(f3).join(" ")})">${inner}</g>` : inner}</svg>` : "");
    const blanked = items.some((s) => s.fill === "tint") && p.blank ? cells(paper) + cells((x, y) => p.blank[y][x] === "s") : "";
    const under = artist(name + "-behind", grain), over = artist(name, grain, blanked);
    // Where a shape's edge lies in front it cuts off the corners of the squares it crosses.
    const cut = (s, i) => {
      const lines = laid(s).flatMap((it) => it.lines || []);
      const d = board ? "" : cells((x, y) => white(x, y) && inside(lines, x + 0.5, y + 0.5) && ![0, 1].every((u) => [0, 1].every((v) => inside(lines, x + u, y + v))), 0.1);
      return d ? `<clipPath id="${name}-cut-${i}"><path d="${d}"/></clipPath><g clip-path="url(#${name}-cut-${i})">${over.outside(s)}</g>` : "";
    };
    const leaves = (points) => points.some(([x, y]) => (board ? true : x < 0 || y < 0 || x > cols || y > rows));
    const below = items.filter(isBehind).map((s) => under.draw(s, s.layer === "both" ? "fill" : undefined)).join("");
    const cuts = items.map((s, i) => (s.layer === "both" ? cut(s, i) : "")).join("");
    const above = items.map((s) => (s.layer === "behind" ? "" : s.layer === "both" ? over.draw(s, "line") : isPlain(s) ? plain(s, leaves(s.points)) : over.draw(s))).join("");
    return {
      out, near: roomy ? Math.min(both, wide / 3) : both, alone, through: alone ? through : () => false,
      sheet: shaped.length > 0 && (behind || ART_SIDES.some((side) => past[side])),
      behind: svg("drawn-behind", under, below + (alone ? `<path class="slab" d="${cells((x, y) => !through(x, y))}"/>` : "")),
      over: svg("drawn", over, (alone ? rim() + cuts : "") + above),
    };
  }

  const polyline = (points, dashed, out) => `<polyline${dashed || out ? ` class="${[dashed && "dashed", out && "out"].filter(Boolean).join(" ")}"` : ""} ` +
    `points="${points.map(([x, y]) => `${+x},${+y}`).join(" ")}" vector-effect="non-scaling-stroke"/>`;
  // A line of one point: a stroke of no length, which its round ends make a dot.
  const spot = ([x, y]) => `<path class="dot" d="M${+x},${+y}h0" vector-effect="non-scaling-stroke"/>`;
  // A plain line; one that leaves the grid is drawn in the page's colour, as no white square lies under it.
  const plain = (l, out) => (l.points.length > 1 ? polyline(l.points, l.dashed, out) : spot(l.points[0])) + (l.arrow ? polyline(arrowHead(l.points)) : "");
