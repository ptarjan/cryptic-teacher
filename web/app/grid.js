import { S } from "./state.js";
import { artOf } from "./art.js";
import { boardFrame, boardLines, boardOf, placeSquare } from "./board.js";
import { $, softKeyboardPossible } from "./dom.js";
import { nuxPointsStrip } from "./newcomer.js";
import { currentLight, forEachCell } from "./model.js";
import { cellInEntry, downSquares, gridEntry, keyboardUp, namedSquares, onCellClick, selectEntry } from "./select.js";
import { twinsOf } from "./cube.js";
import { letterSign, turnedAlphabet } from "./turned.js";
import { hasOwnKeys, squaresHold, valueClass, valueHtml } from "./values.js";
import { esc, squareSign } from "./text.js";
import { elementPaths, ownBars, ownBlocks, toggleOwnBar, toggleOwnBlock } from "./figures.js";

  // ---------- grid rendering ----------
  // A line printed across a square, in tenths of it, and how the letters of its two halves are laid.
  const STROKES = { "/": { line: [0, 10, 10, 0], halves: "halves-up" }, "\\": { line: [0, 0, 10, 10], halves: "halves-down" },
    "|": { line: [5, 0, 5, 10], halves: "halves-beside" }, "-": { line: [0, 5, 10, 5], halves: "halves-over" } };
  const SIDES = ["top", "right", "bottom", "left"];
  // A bar between a square and the like square of the next layer of a cube (`throughBars`).
  const shadeClass = (shaded) => (!shaded ? "" : shaded === "unsure" ? " shaded unsure" : " shaded");
  const THROUGH_BAR = `<svg class="stroke through-bar" viewBox="0 0 10 10" aria-hidden="true"><line x1="6.4" y1="9.6" x2="9.6" y2="6.4" vector-effect="non-scaling-stroke"/></svg>`;
  // What the page prints outside the grid (`edgeLabels`): a label at each square of a side, then the side's caption,
  // or a caption for each of the equal parts it is divided in (`captions`). With `atSquares` a label stands `--deep` squares in,
  // on the first square of its column or row past the holes ("o" of `blank`).
  // A side with a musical key among its labels ("G♯ mi") sets each on two lines, the key over its mode (class "two").
  const twoLines = ({ labels }) => (labels || []).some((text) => text.includes(" "));

  function edgeHtml(edges, blank) {
    const deep = (side, i) => {
      if (!edges[side].atSquares || !blank) return 0;
      const line = side === "top" || side === "bottom" ? blank.map((row) => row[i]) : [...blank[i]];
      if (side === "bottom" || side === "right") line.reverse();
      return Math.max(0, line.findIndex((ch) => ch !== "o"));
    };
    const two = (side) => twoLines(edges[side]);
    const label = (side, text, i) => {
      const n = deep(side, i), cls = [text.length > 4 && !two(side) && "long", n && "deep"].filter(Boolean).join(" ");
      if (two(side)) text = text.replace(" ", "\n");
      return `<span${cls ? ` class="${cls}"` : ""}${n ? ` style="--deep:${n}"` : ""}>${esc(text)}</span>`;
    };
    return SIDES.filter((side) => edges[side]).map((side) => {
      const { labels, caption, captions } = edges[side];
      const named = (text, cls) => (text ? `<div class="edge edge-${side} ${cls}${labels ? " outer" : ""}${two(side) ? " two" : ""}">${text}</div>` : "");
      return (labels ? `<div class="edge edge-${side}${two(side) ? " two" : ""}">${labels.map((l, i) => label(side, l, i)).join("")}</div>` : "") +
        named(esc(caption || ""), "caption") + named((captions || []).map((c) => `<span>${esc(c)}</span>`).join(""), "captions");
    }).join("");
  }

  // `lines` over the grid of puzzle `p`, drawn as `drawn` is (art.js), as one more layer of class `cls`.
  export function linesHtml(p, lines, cls) {
    return artOf({ ...p, drawn: lines, numberedParts: undefined }, { white: shown, board: boardOf(p), name: "lines" }).over.replace('class="drawn"', `class="${cls}"`);
  }

  // Whether the puzzle in front has something to show at a square: a light's, or one with a print of its own (`blank` ruled in squares, `marked`, `startHidden`).
  const shown = (x, y) => !!(S.cells[y] && S.cells[y][x]) || !!(S.P.blank && S.P.blank[y][x] === "s")
    || (S.P.marked || []).some((m) => (m.text || m.shaded) && !m.black && m.x === x && m.y === y) || !!((S.P.startHidden || (S.P.board && S.P.board.shape === "hex")) && S.P.squareLabels[y][x]);

  // What is marked in one square: a text, a line across it, a circle, a dot in the top right corner or the bottom left. Drawn as SVG, not a background, so
  // that it prints.
  export function signHtml({ text, stroke, circle, dots }) {
    const [x1, y1, x2, y2] = stroke ? STROKES[stroke].line : [];
    return (text ? `<span class="mark">${esc(text)}</span>` : "") +
      (stroke ? `<svg class="stroke" viewBox="0 0 10 10" preserveAspectRatio="none" ` +
        `aria-hidden="true"><line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" vector-effect="non-scaling-stroke"/></svg>` : "") +
      (circle ? `<svg class="stroke" viewBox="0 0 10 10" aria-hidden="true">` +
        `<circle cx="5" cy="5" r="4.7" fill="none" vector-effect="non-scaling-stroke"/></svg>` : "") +
      (dots ? `<svg class="stroke dots" viewBox="0 0 10 10" aria-hidden="true"><path d="${dots.map((way) => (way === "across" ? "M8.2 1.1h0" : "M1.6 8.1h0")).join("")}"/></svg>` : "");
  }

  // The most columns of a grid in several diagrams, or with a second one beside it (`annex`), or widths of a card, that a phone shows whole: a wider one keeps squares a finger can hit, and scrolls.
  const PARTS_FIT = 17;
  // Brings the cursor's square into the part of a wide grid that shows.
  function followCursor() {
    const wrap = $("grid-wrap"), c = S.cells[S.cur.y] && S.cells[S.cur.y][S.cur.x];
    if (!wrap || !wrap.classList.contains("parts-wide") || !(wrap.scrollWidth > wrap.clientWidth) || !c || !c.el) return;
    const left = c.el.offsetLeft, size = c.el.offsetWidth;
    if (left < wrap.scrollLeft + size) wrap.scrollLeft = Math.max(0, left - 2 * size);
    else if (left + 2 * size > wrap.scrollLeft + wrap.clientWidth) wrap.scrollLeft = left + 3 * size - wrap.clientWidth;
  }

  // The room the grid leaves for what puzzle `p` prints outside it, which it takes from its squares; its art (artOf), or
  // null. The box under the grid (figures.js) is a little deeper than a square.
  export function makeRoom(p) {
    const grid = $("grid"), art = artOf(p, { white: shown, board: boardOf(p) });
    const out = art ? { ...art.out } : { top: 0, right: 0, bottom: 0, left: 0 };
    const box = (p.figures || []).find((f) => f.kind === "box");
    if (box) out.bottom = Math.max(out.bottom, box.name ? 1.95 : 1.25);
    for (const [cls, on] of [["edged", !!p.edgeLabels || SIDES.some((side) => out[side])], ["has-drawn", !!art],
      ["alone", !!art && art.alone], ["sheeted", !!art && art.sheet]]) grid.classList.toggle(cls, on);
    for (const side of SIDES) grid.style.setProperty("--out-" + side, out[side]);
    grid.style.setProperty("--out-x", out.left + out.right);
    // On a phone the squares give up a quarter of their size at most, and what is then too wide is scrolled to.
    const near = art ? art.near : 0, wrap = $("grid-wrap");
    grid.style.setProperty("--out-near", near);
    if (wrap) wrap.classList.toggle("art-wide", near < out.left + out.right);
    if (wrap) wrap.classList.toggle("parts-wide", (!!(p.numberedParts || p.annex) && p.dimensions.cols > PARTS_FIT)
      || (p.squaresHold === "card" && !!p.board && boardFrame(p).width > PARTS_FIT));
    const lay = grid.closest && grid.closest(".layout");
    if (lay) {
      lay.style.setProperty("--out-x", out.left + out.right);
      lay.style.setProperty("--out-y", out.top + out.bottom);
    }
    return art;
  }

  export function renderGrid() {
    const grid = $("grid");
    grid.innerHTML = "";
    const board = boardOf(S.P);
    grid.classList.toggle("board", !!board);
    grid.classList.toggle("joined", !!(S.P.openGrid || {}).barred && !!S.P.openGrid.wraps);
    // How many squares wide and high the drawing is.
    const wide = board ? boardFrame(S.P).width.toFixed(3) : S.P.dimensions.cols;
    const high = board ? boardFrame(S.P).height.toFixed(3) : S.P.dimensions.rows;
    grid.style.gridTemplateColumns = board ? "" : `repeat(${wide}, var(--cellsize))`;
    grid.style.setProperty("--cols", wide);
    grid.style.setProperty("--rows", high);
    // How many lines of labels and captions stand beside the grid, and above and below it together.
    const edges = S.P.edgeLabels || {};
    const lines = (...sides) => sides.reduce((n, side) => n + Object.keys(edges[side] || {}).length + twoLines(edges[side] || {}), 0);
    const art = makeRoom(S.P);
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
          if (art && art.through(x, y)) div.className += " through";
          else if (area && area !== ".") {
            const { cols, rows } = S.P.dimensions;
            div.className += " blank" + (area === "s" ? " ruled" : "") + [["t", 0, -1], ["r", 1, 0], ["b", 0, 1], ["l", -1, 0]].filter(([, dx, dy]) =>
              x + dx >= 0 && x + dx < cols && y + dy >= 0 && y + dy < rows && !blank(dx, dy))
              .map(([side]) => " blank-" + side).join("");
          }
          if (area === "o") {
            // What the page prints on the paper beside its diagrams: a heading over one, the name of a row (`numberedParts`).
            const beside = S.P.numberedParts && S.P.squareLabels && S.P.squareLabels[y][x];
            if (beside) div.innerHTML = `<span class="beside${beside.length > 2 ? " heading" : ""}">${esc(beside)}</span>`;
          }
          // U+FE0E asks for the plain glyph: a phone draws a bare arrow as a coloured emoji.
          const mark = (S.P.marked || []).find((m) => m.black && m.x === x && m.y === y);
          if (mark) div.innerHTML = `<span class="mark">${esc(mark.text)}\uFE0E</span>`;
          // A white square in no light, shut in by bars, for what the page prints in it, or a shaded one that a light goes round: there is
          // nothing to type there.
          const given = (S.P.marked || []).find((m) => (m.text || m.shaded) && !m.black && m.x === x && m.y === y);
          if (given) {
            div.className = "cell given" + shadeClass(given.shaded);
            if (given.text) div.innerHTML = `<span class="mark">${esc(given.text)}</span>`;
            boxes[[x, y]] = div;
          }
          // The number a light goes round (`startHidden`) stands in a square of its own; a tap on it picks the light.
          // A cell of a tiled board, or of one of hexagons, may hold a printed number and nothing else.
          const hub = (S.P.startHidden || (board && (board.tiled || S.P.board.shape === "hex"))) && S.P.squareLabels[y][x];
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
            shadeClass(c.shaded);
          // A page that names its own squares (lightPaths) prints those names, not the entry numbers.
          const name = S.P.squareLabels ? S.P.squareLabels[c.y][c.x] : S.gridNumbers && !S.P.noNumbers && c.num;
          if (name) div.innerHTML = `<span class="num">${esc(name)}</span>`;
          const span = document.createElement("span");
          span.className = "letter";
          div.appendChild(span);
          if (S.P.throughBars && S.P.throughBars[y][x] === "t") div.insertAdjacentHTML("beforeend", THROUGH_BAR);
          div.insertAdjacentHTML("beforeend", signHtml({ text: c.mark, stroke: c.stroke, circle: c.circle && !board, dots: c.dots }));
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
    // What the page draws behind its squares and over them. Drawn as SVG so that it prints.
    function layArt() {
      if (!art) return;
      if (art.behind) grid.insertAdjacentHTML("afterbegin", art.behind);
      if (art.over) grid.insertAdjacentHTML("beforeend", art.over);
      // Wide art is scrolled to on a phone: the grid shows first.
      const wrap = $("grid-wrap");
      if (wrap && wrap.classList.contains("art-wide")) wrap.scrollLeft = grid.offsetLeft - (wrap.clientWidth - grid.offsetWidth) / 2;
    }
    if (board) {
      grid.insertAdjacentHTML("beforeend", boardLines(board, S.P, board.has || ((x, y) => !!S.cells[y][x])));
      layArt();
      refreshGrid();
      return;
    }
    layArt();
    if (S.P.edgeLabels) grid.insertAdjacentHTML("beforeend", edgeHtml(S.P.edgeLabels, S.P.blank));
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
    if ((S.P.openGrid || {}).morse) {
      grid.insertAdjacentHTML("beforeend", `<svg class="drawn elements" viewBox="0 0 ${S.P.dimensions.cols} ${S.P.dimensions.rows}" preserveAspectRatio="none" aria-hidden="true">` +
        `<path class="dot" vector-effect="non-scaling-stroke"/><path class="dash" vector-effect="non-scaling-stroke"/></svg>`);
    }
    // A barred grid's bars, and the dotted line a paper divides its areas with: "r" on a cell is one on its right, "b"
    // one below it, "+" both.
    // `dashedBars` says which bars the page prints dashed.
    [["bar", S.P.bars], ["dot", S.P.dotted], ["cut", S.P.dashedBars]].forEach(([kind, rows]) => (rows || []).forEach((row, y) => {
      [...row].forEach((ch, x) => {
        const c = S.cells[y] && S.cells[y][x], el = c ? c.el : boxes[[x, y]];
        if (!el) return;
        if (ch === "r" || ch === "+") el.classList.add(kind + "-r");
        if (ch === "b" || ch === "+") el.classList.add(kind + "-b");
        // Where a row or column runs on over the edge (openGrid `wraps`), a bar on the edge is printed at both its ends.
        if (kind !== "bar" || !(S.P.openGrid || {}).wraps) return;
        if (x === row.length - 1 && "r+".includes(ch) && S.cells[y][0]) S.cells[y][0].el.classList.add("bar-l");
        if (y === rows.length - 1 && "b+".includes(ch) && S.cells[0][x]) S.cells[0][x].el.classList.add("bar-t");
      });
    }));
    // A bar on the grid's own right-hand frame, where a light that runs on from row to row ends (`frameBars`, rows from 1).
    ((S.P.frameBars || {}).right || []).forEach((row) => {
      const c = (S.cells[row - 1] || []).at(-1);
      if (c) c.el.classList.add("bar-r");
    });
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
    if (!softKeyboardPossible() || hasOwnKeys()) return true;   // cards, terms and halves are typed with keys under the grid
    return keyboardUp();
  }
  // Redraw only on a change, from the events that raise or drop the keys.
  export function syncCursor() {
    if (cursorVisible() !== cursorWasShown) refreshGrid();
  }

  export function refreshGrid() {
    const e = gridEntry();
    const showCur = cursorWasShown = cursorVisible();
    const typeIt = nuxPointsStrip();
    const light = currentLight(), named = S.pick ? namedSquares(S.pick) : downSquares(), own = S.P.barsToAdd && ownBars();
    const blocks = S.P.blocksToAdd && ownBlocks(), solved = (S.P.openGrid || {}).solvedBars;
    // A line picked off an `openGrid`'s list lights its own squares or, where the page names none, no row of the grid.
    if ((S.P.openGrid || {}).morse) {
      const paths = elementPaths();
      [".dot", ".dash"].forEach((cls, i) => { const path = $("grid").querySelector(".elements " + cls); if (path) path.setAttribute("d", paths[i]); });
    }
    const twins = twinsOf(S.cells[S.cur.y] && S.cells[S.cur.y][S.cur.x]);
    const lined = named.length || (S.P.openGrid && S.pick && S.pick.offGrid);
    forEachCell((c) => {
      const el = c.el;
      if (!el) return;
      const span = el.querySelector(".letter");
      // A square the page prints split in halves shows two letters one in each: the first in the half on the left, or the upper one.
      const halved = c.split && c.letter.length === 2;
      if (halved) span.innerHTML = [...c.letter].map((l) => `<b>${esc(l)}</b>`).join("");
      else if (squaresHold()) span.innerHTML = valueHtml(c.letter);
      else if (turnedAlphabet() && c.letter) span.innerHTML = letterSign(c.letter);
      else span.textContent = squareSign(c.letter);
      span.className = "letter" + (halved ? " " + STROKES[c.stroke].halves : squaresHold() ? valueClass(c.letter) : "");
      // Several letters share the square's width.
      if (S.P.fullSquares || c.split) span.style.fontSize = c.letter.length > 1 && !halved ? `calc(var(--cellsize) / ${c.letter.length})` : "";
      if (own) for (const way of ["r", "b"]) el.classList.toggle("own-" + way, own.has(`${c.x},${c.y}${way}`));
      // One left empty in the answers is black once it is revealed.
      if (blocks) el.classList.toggle("own-block", blocks.has(`${c.x},${c.y}`) || !!(c.revealed && c.full && c.full.empty));
      if (S.P.edgesMatch) el.classList.toggle("twin", showCur && twins.includes(c));
      el.classList.toggle("wrong", !!c.wrong);
      el.classList.toggle("revealed", !!c.revealed);
      // The bars the page left the solver to draw (openGrid `solvedBars`) show at a square once it is revealed.
      if (solved) for (const way of ["r", "b"]) el.classList.toggle("bar-" + way, !!c.revealed && [way, "+"].includes((solved[c.y] || "")[c.x]));
      const inEntry = lined ? named.includes(c) : e && cellInEntry(c.x, c.y, e);
      el.classList.toggle("hl", !!(inEntry || (light && light.indexOf(c) >= 0)) && !(showCur && c.x === S.cur.x && c.y === S.cur.y));
      el.classList.toggle("sel", showCur && c.x === S.cur.x && c.y === S.cur.y);
      // The walkthrough's last instruction is "type it in", so the empty squares wear its pointer.
      el.classList.toggle("walk-point", !!inEntry && !c.letter && typeIt);
    });
    followCursor();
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
