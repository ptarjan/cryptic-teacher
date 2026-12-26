import { S } from "./state.js";
import { $, softKeyboardPossible } from "./dom.js";
import { nuxTypeIt } from "./newcomer.js";
import { currentLight, forEachCell } from "./model.js";
import { gridEntry, keyboardUp, onCellClick } from "./select.js";

  // ---------- grid rendering ----------
  export function renderGrid() {
    const grid = $("grid");
    grid.innerHTML = "";
    grid.style.gridTemplateColumns = `repeat(${S.P.dimensions.cols}, var(--cellsize))`;
    grid.style.setProperty("--cols", S.P.dimensions.cols);
    // The wide layout sizes the grid column off the puzzle's shape, and that
    // column is a sibling of the grid, so the numbers live on their shared parent.
    const lay = grid.closest && grid.closest(".layout");
    if (lay) {
      lay.style.setProperty("--cols", S.P.dimensions.cols);
      lay.style.setProperty("--rows", S.P.dimensions.rows);
    }
    if (!layoutTracked) { layoutTracked = true; trackLayoutTop(); }
    for (let y = 0; y < S.P.dimensions.rows; y++) {
      for (let x = 0; x < S.P.dimensions.cols; x++) {
        const div = document.createElement("div");
        const c = S.cells[y][x];
        if (!c) {
          div.className = "cell block";
        } else {
          div.className = "cell" + (c.unclued ? " unclued" : "") + (c.printed ? " printed" : "");
          if (c.num && S.gridNumbers) div.innerHTML = `<span class="num">${c.num}</span>`;
          const span = document.createElement("span");
          span.className = "letter";
          div.appendChild(span);
          c.el = div;
          div.addEventListener("mousedown", (ev) => { ev.preventDefault(); onCellClick(c); });
          // Only treat a touch as a tap if the finger didn't move (scrolling
          // over the grid must not change the selection).
          div.addEventListener("touchstart", (ev) => {
            const t = ev.touches[0];
            S.touchAnchor = { x: t.clientX, y: t.clientY };
          }, { passive: true });
          div.addEventListener("touchend", (ev) => {
            const t = ev.changedTouches[0];
            // preventDefault FIRST, on both paths. It is what suppresses the
            // mouse events iOS synthesises after a touch, and the mousedown
            // above is one of them — so bailing out before it would let a finger
            // that HAD moved fall through to mousedown and select the cell
            // anyway, which is the exact thing this guard exists to stop.
            ev.preventDefault();
            if (S.touchAnchor && Math.hypot(t.clientX - S.touchAnchor.x, t.clientY - S.touchAnchor.y) > 10) return;
            onCellClick(c);
          }, { passive: false });
        }
        grid.appendChild(div);
      }
    }
    // A barred grid's bars: "r" on a cell is a bar on its right, "b" one
    // below it, "+" both.
    (S.P.bars || []).forEach((row, y) => {
      [...row].forEach((ch, x) => {
        const c = S.cells[y] && S.cells[y][x];
        if (!c || !c.el) return;
        if (ch === "r" || ch === "+") c.el.classList.add("bar-r");
        if (ch === "b" || ch === "+") c.el.classList.add("bar-b");
      });
    });
    // word-separator marks; a barred grid has none, as a thick line there
    // would read as a bar
    if (!S.P.bars) S.entries.forEach((e) => {
      if (e.vid || e.offGrid) return;   // a virtual lead's squares are its base's; an off-grid clue has none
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

  // Paul 10-30: "Why do we show a cursor selection when there isnt a keyboard
  // up". On a touch screen the cursor square marks where the next typed letter
  // goes, which means nothing while the keys are away, so it is drawn as one
  // more square of the entry until they return. A screen with no touch (a
  // desktop and its physical keyboard) has no soft keyboard to wait for and
  // always shows it.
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
    const light = currentLight();
    forEachCell((c) => {
      const el = c.el;
      if (!el) return;
      el.querySelector(".letter").textContent = c.letter;
      el.classList.toggle("wrong", !!c.wrong);
      el.classList.toggle("revealed", !!c.revealed);
      const inEntry = e && ((e.direction === "across" && c.y === e.position.y && c.x >= e.position.x && c.x < e.position.x + e.length)
        || (e.direction === "down" && c.x === e.position.x && c.y >= e.position.y && c.y < e.position.y + e.length));
      el.classList.toggle("hl", !!(inEntry || (light && light.indexOf(c) >= 0)) && !(showCur && c.x === S.cur.x && c.y === S.cur.y));
      el.classList.toggle("sel", showCur && c.x === S.cur.x && c.y === S.cur.y);
      // The walk's last instruction is "type it in", and this is where that
      // happens: the empty squares wear the walk's pointer.
      el.classList.toggle("walk-point", !!inEntry && !c.letter && typeIt);
    });
  }

  // Where the puzzle starts on the page, for the wide layout's height sum (CSS
  // cannot know how tall the header and preamble above it are).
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
