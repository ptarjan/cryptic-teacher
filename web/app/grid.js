import { S } from "./state.js";
import { boardFrame, boardLines, boardOf, placeSquare } from "./board.js";
import { $, softKeyboardPossible } from "./dom.js";
import { nuxTypeIt } from "./newcomer.js";
import { currentLight, forEachCell } from "./model.js";
import { cellInEntry, downSquares, gridEntry, keyboardUp, namedSquares, onCellClick, selectEntry } from "./select.js";
import { esc } from "./text.js";
import { ownBars, ownBlocks, toggleOwnBar, toggleOwnBlock } from "./figures.js";

  // ---------- grid rendering ----------
  // A line printed across a square, in tenths of it, and how the letters of its two halves are laid.
  const STROKES = { "/": { line: [0, 10, 10, 0], halves: "halves-up" }, "\\": { line: [0, 0, 10, 10], halves: "halves-down" },
    "|": { line: [5, 0, 5, 10], halves: "halves-beside" }, "-": { line: [0, 5, 10, 5], halves: "halves-over" } };
  const SIDES = ["top", "right", "bottom", "left"];
  // What the page prints outside the grid (`edgeLabels`): a label at each square of a side, then the side's caption,
  // or a caption for each of the equal parts it is divided in (`captions`).
  function edgeHtml(edges) {
    return SIDES.filter((side) => edges[side]).map((side) => {
      const { labels, caption, captions } = edges[side];
      const named = (text, cls) => (text ? `<div class="edge edge-${side} ${cls}${labels ? " outer" : ""}">${text}</div>` : "");
      return (labels ? `<div class="edge edge-${side}">${labels.map((l) => `<span>${esc(l)}</span>`).join("")}</div>` : "") +
        named(esc(caption || ""), "caption") + named((captions || []).map((c) => `<span>${esc(c)}</span>`).join(""), "captions");
    }).join("");
  }

  // How many squares the print runs out past each side of the grid: `drawn` lines, a frame the page prints beside it, and
  // the box under it (figures.js), a little deeper than a square.
  function runOut({ drawn, figures, dimensions: { cols, rows } }) {
    const by = { top: 0, right: 0, bottom: (figures || []).some((f) => f.kind === "box") ? 1.25 : 0, left: 0 };
    (drawn || []).forEach((l) => l.points.forEach(([x, y]) => {
      by.top = Math.max(by.top, -y); by.right = Math.max(by.right, x - cols);
      by.bottom = Math.max(by.bottom, y - rows); by.left = Math.max(by.left, -x);
    }));
    return by;
  }
  // Whether a line leaves the grid: it is then drawn in the page's colour, as no white square lies under it.
  const leaves = (points, { cols, rows }) => points.some(([x, y]) => x < 0 || y < 0 || x > cols || y > rows);

  const polyline = (points, dashed, out) => `<polyline${dashed || out ? ` class="${[dashed && "dashed", out && "out"].filter(Boolean).join(" ")}"` : ""} ` +
    `points="${points.map(([x, y]) => `${+x},${+y}`).join(" ")}" vector-effect="non-scaling-stroke"/>`;

  // A `drawn` line of one point: a stroke of no length, which its round ends make a dot.
  const dot = ([x, y]) => `<path class="dot" d="M${+x},${+y}h0" vector-effect="non-scaling-stroke"/>`;

  // The page's `drawn` lines, on a sheet `w` by `h`; `at` puts a point where a board has it.
  const drawnHTML = (drawn, w, h, at = (q) => q, out = () => false, cls = "drawn") => `<svg class="${cls}" viewBox="0 0 ${w} ${h}" ` +
    `preserveAspectRatio="none" aria-hidden="true">` + drawn.map((l) => {
      const points = l.points.map(at);
      return (points.length > 1 ? polyline(points, l.dashed, out(points)) : dot(points[0])) + (l.arrow ? polyline(arrowHead(points), false, out(points)) : "");
    }).join("") + `</svg>`;

  // The two strokes of the arrowhead at the end of a `drawn` line, in squares.
  function arrowHead(points) {
    const [[x0, y0], [x, y]] = points.slice(-2);
    const back = Math.atan2(y0 - y, x0 - x);
    return [back - 0.5, null, back + 0.5].map((a) =>
      (a === null ? [x, y] : [x + 0.25 * Math.cos(a), y + 0.25 * Math.sin(a)]).map((v) => +v.toFixed(3)));
  }

  // `lines` over the grid of puzzle `p`, in squares from its top left. Drawn as SVG so that they print.
  export function linesHtml(p, lines, cls) {
    const board = boardOf(p), { cols, rows } = p.dimensions;
    if (!board) return drawnHTML(lines, cols, rows, undefined, (points) => leaves(points, p.dimensions), cls);
    return board.place ? drawnHTML(lines, board.width.toFixed(3), (board.height || board.width).toFixed(3),
      ([x, y]) => board.place(x, y).map((v) => v.toFixed(3)), undefined, cls) : "";
  }

  // What is marked in one square: a text, a line across it, a circle. Drawn as SVG, not a background, so
  // that it prints.
  export function signHtml({ text, stroke, circle }) {
    const [x1, y1, x2, y2] = stroke ? STROKES[stroke].line : [];
    return (text ? `<span class="mark">${esc(text)}</span>` : "") +
      (stroke ? `<svg class="stroke" viewBox="0 0 10 10" preserveAspectRatio="none" ` +
        `aria-hidden="true"><line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" vector-effect="non-scaling-stroke"/></svg>` : "") +
      (circle ? `<svg class="stroke" viewBox="0 0 10 10" aria-hidden="true">` +
        `<circle cx="5" cy="5" r="4.7" fill="none" vector-effect="non-scaling-stroke"/></svg>` : "");
  }

  // The room the grid leaves for what puzzle `p` prints outside it, which it takes from its squares.
  export function makeRoom(p) {
    const grid = $("grid"), out = runOut(p);
    grid.classList.toggle("edged", !!p.edgeLabels || SIDES.some((side) => out[side]));
    for (const side of SIDES) grid.style.setProperty("--out-" + side, out[side]);
    grid.style.setProperty("--out-x", out.left + out.right);
    const lay = grid.closest && grid.closest(".layout");
    if (lay) {
      lay.style.setProperty("--out-x", out.left + out.right);
      lay.style.setProperty("--out-y", out.top + out.bottom);
    }
  }

  export function renderGrid() {
    const grid = $("grid");
    grid.innerHTML = "";
    const board = boardOf(S.P);
    grid.classList.toggle("board", !!board);
    // How many squares wide and high the drawing is.
    const wide = board ? boardFrame(S.P).width.toFixed(3) : S.P.dimensions.cols;
    const high = board ? boardFrame(S.P).height.toFixed(3) : S.P.dimensions.rows;
    grid.style.gridTemplateColumns = board ? "" : `repeat(${wide}, var(--cellsize))`;
    grid.style.setProperty("--cols", wide);
    grid.style.setProperty("--rows", high);
    // How many lines of labels and captions stand beside the grid, and above and below it together.
    const edges = S.P.edgeLabels || {};
    const lines = (...sides) => sides.reduce((n, side) => n + Object.keys(edges[side] || {}).length, 0);
    makeRoom(S.P);
    grid.style.setProperty("--edge-x", lines("left", "right"));
    for (const side of SIDES) grid.style.setProperty("--edge-" + side, lines(side));
    // The wide layout sizes the grid's column off the puzzle's shape, and that column is a sibling of the grid, so
    // the numbers go on their shared parent.
    const lay = grid.closest && grid.closest(".layout");
    if (lay) {
      lay.style.setProperty("--cols", wide);
      lay.style.setProperty("--rows", high);
      lay.style.setProperty("--edge-x", lines("left", "right"));
      lay.style.setProperty("--edge-y", lines("top", "bottom"));
    }
    if (!layoutTracked) { layoutTracked = true; trackLayoutTop(); }
    const boxes = {};
    for (let y = 0; y < S.P.dimensions.rows; y++) {
      for (let x = 0; x < S.P.dimensions.cols; x++) {
        const div = document.createElement("div");
        const c = S.cells[y][x];
        if (!c && board && !(board.has && board.has(x, y))) continue;
        if (board) placeSquare(board, div, x, y);
        if (!c) {
          div.className = "cell block";
          // An area the page leaves white and in no light, blank ("o") or ruled in squares ("s"): its edge is drawn where it
          // meets the rest of the grid.
          const area = S.P.blank && S.P.blank[y][x];
          const blank = (dx, dy) => S.P.blank[y + dy][x + dx] === area;
          if (area && area !== ".") {
            const { cols, rows } = S.P.dimensions;
            div.className += " blank" + (area === "s" ? " ruled" : "") + [["t", 0, -1], ["r", 1, 0], ["b", 0, 1], ["l", -1, 0]].filter(([, dx, dy]) =>
              x + dx >= 0 && x + dx < cols && y + dy >= 0 && y + dy < rows && !blank(dx, dy))
              .map(([side]) => " blank-" + side).join("");
            // What the page prints on the paper beside its diagrams: a heading over one, the name of a row (`numberedParts`).
            const beside = S.P.numberedParts && S.P.squareLabels[y][x];
            if (beside) div.innerHTML = `<span class="beside${beside.length > 2 ? " heading" : ""}">${esc(beside)}</span>`;
          }
          // U+FE0E asks for the plain glyph: a phone draws a bare arrow as a coloured emoji.
          const mark = (S.P.marked || []).find((m) => m.black && m.x === x && m.y === y);
          if (mark) div.innerHTML = `<span class="mark">${esc(mark.text)}\uFE0E</span>`;
          // A white square in no light, shut in by bars, for what the page prints in it: there is nothing to type there.
          const given = (S.P.marked || []).find((m) => m.text && !m.black && m.x === x && m.y === y);
          if (given) {
            div.className = "cell given" + (given.shaded ? " shaded" : "");
            div.innerHTML = `<span class="mark">${esc(given.text)}</span>`;
            boxes[[x, y]] = div;
          }
          // The number a light goes round (`startHidden`) stands in a square of its own; a tap on it picks the light.
          // A cell of a tiled board may hold a printed number and nothing else.
          const hub = (S.P.startHidden || (board && board.tiled)) && S.P.squareLabels[y][x];
          const round = hub && S.P.startHidden && S.entries.find((e) => (e.label || String(e.number)) === hub);
          if (hub && !S.P.startHidden || round) {
            div.className += " hub";
            div.innerHTML = `<span class="hub-num">${esc(hub)}</span>`;
            boxes[[x, y]] = div;
          }
          if (round) div.addEventListener("click", () => selectEntry(round, true));
        } else {
          // The rings no clue names are most of a round board, and the paper leaves them white.
          div.className = "cell" + (c.unclued && !c.boxed && !board ? " unclued" : "") + (c.printed ? " printed" : "") +
            (c.marked ? " marked" : "") +
            (c.shaded ? " shaded" : "");
          // A page that names its own squares (lightPaths) prints those names, not the entry numbers.
          const name = S.P.squareLabels ? S.P.squareLabels[c.y][c.x] : S.gridNumbers && !S.P.noNumbers && c.num;
          if (name) div.innerHTML = `<span class="num">${esc(name)}</span>`;
          const span = document.createElement("span");
          span.className = "letter";
          div.appendChild(span);
          div.insertAdjacentHTML("beforeend", signHtml({ text: c.mark, stroke: c.stroke, circle: c.circle && !board }));
          c.el = div;
          const tapped = (at) => {
            // The squares keep a tap from moving the focus, so a box of the page's (`data-square`, figures.js) lets go here:
            // what is typed next is for this square.
            const box = document.activeElement;
            if (box && box.getAttribute && box.getAttribute("data-square")) box.blur();
            if (S.barring) toggleOwnBar(c, at.clientX, at.clientY); else if (S.blocking) toggleOwnBlock(c); else onCellClick(c);
          };
          div.addEventListener("mousedown", (ev) => { ev.preventDefault(); tapped(ev); });
          // Only a touch whose finger did not move is a tap: scrolling over the grid must not change the
          // selection.
          div.addEventListener("touchstart", (ev) => {
            const t = ev.touches[0];
            S.touchAnchor = { x: t.clientX, y: t.clientY };
          }, { passive: true });
          div.addEventListener("touchend", (ev) => {
            const t = ev.changedTouches[0];
            // preventDefault first, on both paths: it suppresses the mouse events iOS synthesises after a touch.
            // Returning before it would let a finger that had moved reach the mousedown above and select the cell.
            ev.preventDefault();
            if (S.touchAnchor && Math.hypot(t.clientX - S.touchAnchor.x, t.clientY - S.touchAnchor.y) > 10) return;
            tapped(t);
          }, { passive: false });
        }
        grid.appendChild(div);
      }
    }
    if (board) {
      grid.insertAdjacentHTML("beforeend", boardLines(board, S.P, board.has || ((x, y) => !!S.cells[y][x])));
      if (S.P.drawn) grid.insertAdjacentHTML("beforeend", linesHtml(S.P, S.P.drawn));
      refreshGrid();
      return;
    }
    if (S.P.drawn) grid.insertAdjacentHTML("beforeend", linesHtml(S.P, S.P.drawn));
    if (S.P.edgeLabels) grid.insertAdjacentHTML("beforeend", edgeHtml(S.P.edgeLabels));
    // Lines of the grid the page leaves out (`unruled`): each such square grows over the line beside it.
    if (S.P.unruled) {
      const crosses = S.P.unruled === "crosses", { cols, rows } = S.P.dimensions;
      forEachCell(({ x, y, el }) => {
        const ch = crosses ? "+" : S.P.unruled[y][x];
        if ("r+".includes(ch) && x + 1 < cols) el.classList.add("open-r");
        if ("b+".includes(ch) && y + 1 < rows) el.classList.add("open-b");
      });
      if (crosses) grid.insertAdjacentHTML("beforeend", `<svg class="drawn crosses" viewBox="0 0 ${cols} ${rows}" preserveAspectRatio="none" aria-hidden="true">` +
        `<path d="${Array.from({ length: (cols - 1) * (rows - 1) }, (_, i) => `M${i % (cols - 1) + 0.88} ${Math.floor(i / (cols - 1)) + 1}h.24m-.12 -.12v.24`).join("")}" ` +
        `vector-effect="non-scaling-stroke"/></svg>`);
    }
    // A barred grid's bars, and the dotted line a paper divides its areas with: "r" on a cell is one on its right, "b"
    // one below it, "+" both.
    [["bar", S.P.bars], ["dot", S.P.dotted]].forEach(([kind, rows]) => (rows || []).forEach((row, y) => {
      [...row].forEach((ch, x) => {
        const c = S.cells[y] && S.cells[y][x], el = c ? c.el : boxes[[x, y]];
        if (!el) return;
        if (ch === "r" || ch === "+") el.classList.add(kind + "-r");
        if (ch === "b" || ch === "+") el.classList.add(kind + "-b");
      });
    }));
    // Word-separator marks. A barred grid has none, as a thick line there would read as a bar.
    if (!S.P.bars) S.entries.forEach((e) => {
      // A virtual lead's squares are its base's; an off-grid clue has none; a listed path has no one edge to mark.
      if (e.vid || e.offGrid || e.cells) return;
      (e.clue.separators || []).forEach(({ at: pos, mark }) => {
        if (pos <= 0 || pos >= e.length) return;
        const x = e.position.x + (e.direction === "across" ? pos - 1 : 0);
        const y = e.position.y + (e.direction === "down" ? pos - 1 : 0);
        const c = S.cells[y][x];
        if (!c || !c.el) return;
        const suffix = e.direction === "across" ? "r" : "b";
        c.el.classList.add((mark === "-" ? "dash-" : "sep-") + suffix);
      });
    });
    refreshGrid();
  }

  // On a touch screen the cursor square is drawn only while the keyboard is up, because it marks where the next
  // typed letter goes. Without touch it always shows.
  let cursorWasShown = true;
  function cursorVisible() {
    if (!softKeyboardPossible()) return true;
    return keyboardUp();
  }
  // Redraw only on a change, from the events that raise or drop the keys.
  export function syncCursor() {
    if (cursorVisible() !== cursorWasShown) refreshGrid();
  }

  export function refreshGrid() {
    const e = gridEntry();
    const showCur = cursorWasShown = cursorVisible();
    const typeIt = !S.jigsaw && nuxTypeIt(e);
    const light = currentLight(), named = S.pick ? namedSquares(S.pick) : downSquares(), own = S.P.barsToAdd && ownBars();
    const blocks = S.P.blocksToAdd && ownBlocks();
    // A line picked off an `openGrid`'s list lights its own squares or, where the page names none, no row of the grid.
    const lined = named.length || (S.P.openGrid && S.pick && S.pick.offGrid);
    forEachCell((c) => {
      const el = c.el;
      if (!el) return;
      const span = el.querySelector(".letter");
      // A square the page prints split in halves shows two letters one in each: the first in the half on the left, or the upper one.
      const halved = c.split && c.letter.length === 2;
      if (halved) span.innerHTML = [...c.letter].map((l) => `<b>${esc(l)}</b>`).join("");
      else span.textContent = c.letter;
      span.className = "letter" + (halved ? " " + STROKES[c.stroke].halves : "");
      // Several letters share the square's width.
      if (S.P.fullSquares || c.split) span.style.fontSize = c.letter.length > 1 && !halved ? `calc(var(--cellsize) / ${c.letter.length})` : "";
      if (own) for (const way of ["r", "b"]) el.classList.toggle("own-" + way, own.has(`${c.x},${c.y}${way}`));
      // One left empty in the answers is black once it is revealed.
      if (blocks) el.classList.toggle("own-block", blocks.has(`${c.x},${c.y}`) || !!(c.revealed && c.full && c.full.empty));
      el.classList.toggle("wrong", !!c.wrong);
      el.classList.toggle("revealed", !!c.revealed);
      const inEntry = lined ? named.includes(c) : e && cellInEntry(c.x, c.y, e);
      el.classList.toggle("hl", !!(inEntry || (light && light.indexOf(c) >= 0)) && !(showCur && c.x === S.cur.x && c.y === S.cur.y));
      el.classList.toggle("sel", showCur && c.x === S.cur.x && c.y === S.cur.y);
      // The walkthrough's last instruction is "type it in", so the empty squares wear its pointer.
      el.classList.toggle("walk-point", !!inEntry && !c.letter && typeIt);
    });
  }

  // Where the puzzle starts on the page, for the wide layout's height sum: CSS cannot know how tall the header
  // above it is.
  let layoutTracked = false;
  function trackLayoutTop() {
    const lay = document.querySelector && document.querySelector("#app .layout");
    if (!lay || !lay.getBoundingClientRect) return;
    const set = () => {
      const r = lay.getBoundingClientRect();
      const y = r.top + (window.pageYOffset || 0);
      if (y > 0) document.documentElement.style.setProperty("--lay-top", Math.round(y) + "px");
    };
    set();
    if (window.ResizeObserver) {
      const head = document.querySelector(".puzzle-head");
      if (head) new ResizeObserver(set).observe(head);
    }
    window.addEventListener("resize", set);
  }
