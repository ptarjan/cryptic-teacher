import { S } from "./state.js";
import { beside } from "./board.js";
import { $, CLUE_PHONE_MQ, isTouchPrimary } from "./dom.js";
import { entryId, goesRound, squareAt, squaresRound, walkOf } from "./entry.js";
import { currentLight, stepLight } from "./model.js";
import { headedSquares, partSquares } from "./parts.js";
import { layerOn, nextWay, wayOf, waysAt } from "./cube.js";
import { syncCursor } from "./grid.js";
import { cellConfirmed, focusKbd, keepKbd, movePage } from "./typing.js";
import { entryCells } from "./check.js";
import { refreshAll } from "./open.js";

  // ---------- selection & movement ----------
  // The clue being worked on: in a jigsaw, or for an off-grid clue, the one picked off the list; otherwise the
  // light under the cursor.
  export function currentEntry() { return S.jigsaw || (S.pick && S.pick.offGrid) ? S.pick : gridEntry(); }
  // The light under the cursor, which typing, checking and clearing act on.
  export function gridEntry() {
    const c = S.cells[S.cur.y] && S.cells[S.cur.y][S.cur.x];
    if (!c) return null;
    const dir = waysAt(c, S.cur.dir)[0];
    let id = c[dir];
    const all = c.shares && c.shares[dir];
    if (all) id = sharedPick(all, sharedKeep, (i) => !S.P.startHidden && S.byId[i].position.x === c.x && S.byId[i].position.y === c.y);
    const e = id ? S.byId[id] : null;
    if (e) sharedKeep = id;
    // On a light that leads two answers, the one picked off the clue list; a whole run, on any of its lights.
    const v = S.leadPick && S.byId[S.leadPick];
    return v && e && leadsThrough(v, id) ? v : e;
  }
  // Whether the virtual lead v is worked on at the light `id`.
  export const leadsThrough = (v, id) => (v.whole ? v.cells.some((c) => c.light === id) : v.base === id);
  // Answers of one direction that run into each other share squares (a puzzle's sharedLights). A shared square
  // means the answer being worked on if it is one of them, so typing carries on through the overlap; else the one
  // starting there; else the earlier one.
  let sharedKeep = null;
  function sharedPick(ids, keep, startsHere) {
    if (keep && ids.indexOf(keep) >= 0) return keep;
    return ids.find(startsHere) || ids[0];
  }

  // Air kept between a placed panel and the edge of the screen, in px.
  const HINT_SCROLL_GAP = 8;
  // Placing the panel after a tap. scrollIntoView({block:"nearest"}) is not enough: it depends on where you
  // started, so one tap moves a little and the next moves the rest. Instead:
  // - Measure after layout, never in the tick of the tap: refreshAll() has just changed the panel's height.
  // - Scroll to one absolute target, so a second tap finds the panel in view and moves nothing.
  // - Measure against visualViewport (visibleBand): iOS does not shrink window.innerHeight for the soft keyboard,
  //   so a panel "in view" by that can be behind the keys.

  // True when #hint-clue is the phone's sticky row on top of the hint panel (CLUE_PHONE_MQ) and showing.
  export function clueIsPinned() {
    const c = $("hint-clue"), grid = $("grid-wrap");
    return !!(c && grid && window.matchMedia && matchMedia(CLUE_PHONE_MQ).matches
      && c.parentNode && c.parentNode === grid.parentNode && c.getBoundingClientRect
      && c.getClientRects && c.getClientRects().length);
  }
  // The part of the page you can see, in getBoundingClientRect()'s coordinates. offsetTop is where the visible
  // part starts inside the layout viewport; innerHeight is the fallback without visualViewport.
  function visibleBand() {
    const vv = window.visualViewport;
    const band = (vv && vv.height) ? { top: vv.offsetTop || 0, bottom: (vv.offsetTop || 0) + vv.height }
      : { top: 0, bottom: window.innerHeight || 0 };
    // The home-screen app's tab bar (appnav.js) covers the foot of the screen.
    const bar = document.querySelector && document.querySelector(".tabbar");
    const rect = bar && bar.getClientRects && bar.getClientRects().length && bar.getBoundingClientRect();
    if (rect && rect.height) band.bottom = Math.min(band.bottom, rect.top);
    // The pinned clue row covers the top of the band once it sticks, and sits right above the panel before that,
    // so the panel's top is only in view below it either way.
    if (clueIsPinned()) band.top += $("hint-clue").getBoundingClientRect().height || 0;
    return band;
  }
  // Wait for the viewport to hold still, then scroll once. Scrolling at the tap measures a band the keyboard is
  // about to shrink, and re-placing on every resize loops: our own scroll collapses Safari's URL bar, which fires
  // resize, which scrolls again. Each viewport event pushes the placement back one settle; the deadline bounds
  // that.
  const HINT_SETTLE_MS = 90;
  const HINT_DEADLINE_MS = 600;
  // The deadline can pass while the keyboard is still coming in, so look again once the viewport has been quiet
  // this long (confirmHintPlacement).
  const HINT_CONFIRM_MS = 450;
  // How long after the tap a late keyboard is still corrected for. A keyboard that has not started coming up looks
  // the same as one that never will, so the placement does not wait for it. Long enough for the first keyboard of
  // a session, which iOS builds slowly; after it the page belongs to the reader.
  const HINT_WATCH_MS = 5000;
  // Taller than any URL bar, shorter than any soft keyboard.
  const KEYBOARD_MIN_PX = 100;
  export function keyboardUp() {
    const vv = window.visualViewport;
    const ih = window.innerHeight || 0;
    return !!(vv && vv.height && ih && ih - vv.height >= KEYBOARD_MIN_PX);
  }
  // Do not try to guess at the tap whether a keyboard is coming: an iPad with a hardware keyboard looks like a
  // phone about to raise one. Place on the settle always, and let confirmHintPlacement correct for keys that turn
  // up.
  let settleTimer = null, settleBy = 0, confirmTimer = null, placedKeys = null,
      watchUntil = 0;
  // What this tap brings into view, as element ids. The target is the panel, or the rung that just opened: a panel
  // taller than the screen is placed by its top, and the new rung is at the bottom. The owner is the box the
  // target belongs to and falls back to (the finish box passes its own). The end is where the target stops when it
  // is a run of the panel, such as the clue down to the letter strip.
  let placeTargetId = "hint-panel", placeOwnerId = "hint-panel", placeEndId = null;
  export function scrollToHintPanel(targetId, ownerId, endId) {
    placeTargetId = targetId || "hint-panel";
    placeOwnerId = ownerId || "hint-panel";
    placeEndId = endId || null;
    const now = Date.now();
    settleBy = now + HINT_DEADLINE_MS;
    watchUntil = now + HINT_WATCH_MS;
    if (confirmTimer) { clearTimeout(confirmTimer); confirmTimer = null; }
    armHintPlacement();
  }
  function armHintPlacement() {
    if (settleTimer) clearTimeout(settleTimer);
    // The settle, or what is left of the deadline if viewport events have eaten most of it.
    const left = Math.max(0, settleBy - Date.now());
    settleTimer = setTimeout(() => {
      placeHintPanel();
      armConfirm(HINT_CONFIRM_MS);
    }, Math.min(HINT_SETTLE_MS, left));
  }
  // Re-arming postpones a pending confirm.
  function armConfirm(delay) {
    if (confirmTimer) clearTimeout(confirmTimer);
    confirmTimer = setTimeout(confirmHintPlacement, delay);
  }
  // Re-place only if the keyboard has come or gone since we placed, any number of times inside the watch window.
  // Do not key this on the band: our own smooth scroll moves it (iOS pans the visual viewport and slides the URL
  // bar away), so the correction would trigger itself. Nor on "does the panel look wrong": the scroll may still be
  // in flight. Nor on a count of moves: a pan would spend it before the keys arrived.
  function confirmHintPlacement() {
    confirmTimer = null;
    if (placedKeys === null || Date.now() > watchUntil) return;
    if (keyboardUp() === placedKeys) return;
    placeHintPanel();
  }
  // Only called off the settle and confirm timers, so layout has been flushed.
  function placeHintPanel() {
    settleTimer = null; settleBy = 0;
    const panel = $(placeOwnerId);
    if (!panel || panel.classList.contains("hidden")) return;
    // Falls back to the whole panel when the target is not on the page or has no height.
    let p = (placeTargetId !== placeOwnerId && $(placeTargetId)) || panel;
    if (!p.getBoundingClientRect) return;
    let r = p.getBoundingClientRect();
    if (!r.height && p !== panel) { p = panel; r = panel.getBoundingClientRect(); }
    const end = p !== panel && placeEndId && $(placeEndId);
    const er = end && end.getBoundingClientRect();
    if (er && er.height && er.bottom > r.bottom) {
      r = { top: r.top, bottom: er.bottom, height: er.bottom - r.top };
    }
    const band = visibleBand();
    const vh = band.bottom - band.top;
    if (vh <= 0 || !r.height) return;
    // For confirmHintPlacement to compare against. Recorded even when we do not scroll: "already in view" may have
    // been measured before the keyboard arrived.
    placedKeys = keyboardUp();
    if (r.top >= band.top && r.bottom <= band.bottom) return;   // all there already
    // A run only decides whether to move. Once it must, the whole panel goes if it fits, so its rungs stay on
    // screen.
    if (end) {
      const pr = panel.getBoundingClientRect();
      if (pr.height <= vh - HINT_SCROLL_GAP) r = pr;
    }
    const y = window.pageYOffset || 0;
    // Too tall to fit, or hanging off the top: line its top up with the top of the band. Otherwise it is below, so
    // pull its bottom up to the band's floor.
    const top = (r.height > vh - HINT_SCROLL_GAP || r.top < band.top)
      ? y + r.top - band.top - HINT_SCROLL_GAP
      : y + r.bottom - band.bottom + HINT_SCROLL_GAP;
    movePage(top);
  }
  // Act only while a tap is waiting to land or its keyboard could still be arriving: a rotation, a dismissal or an
  // ordinary scroll must not move the page under a reader. Listen to scroll as well as resize, because when the
  // page cannot scroll further iOS pans the visual viewport instead, which moves offsetTop and fires scroll only.
  if (window.visualViewport && window.visualViewport.addEventListener) {
    const settling = () => {
      if (settleBy) armHintPlacement();
      // The confirm delay, not the shorter settle: our own smooth scroll fires here too, and looking mid-flight
      // would measure a page still moving.
      else if (Date.now() < watchUntil) armConfirm(HINT_CONFIRM_MS);
    };
    window.visualViewport.addEventListener("resize", settling);
    window.visualViewport.addEventListener("scroll", settling);
    window.visualViewport.addEventListener("resize", syncCursor);
  }
  if (document.addEventListener) {
    document.addEventListener("focusin", () => setTimeout(syncCursor, 300));
    document.addEventListener("focusout", () => setTimeout(syncCursor, 300));
  }
  // A keyboard raised for another field is that field's, so focus landing anywhere but the hidden inputs ends the
  // tap's watch. Otherwise the picker's search box would drag the page back to the clue.
  if (document.addEventListener) document.addEventListener("focusin", (ev) => {
    const id = ev.target && ev.target.id;
    if (id === "kbd" || id === "ana-kbd") return;
    watchUntil = 0; settleBy = 0;
    if (settleTimer) { clearTimeout(settleTimer); settleTimer = null; }
    if (confirmTimer) { clearTimeout(confirmTimer); confirmTimer = null; }
  });

  // The way a second tap on square c, or Enter there, turns to; undefined where its lights run one way.
  export const otherWay = (c) => (rightOrDown() ? (S.cur.dir === "across" ? "down" : "across") : nextWay(c, S.cur.dir));

  // Every tap on the grid brings the clue into view, including one on the entry already selected: 1-across is
  // selected before you touch anything. placeHintPanel does nothing when the panel is already in view.
  export function onCellClick(c) {
    S.typedAt = null;
    S.leadPick = null;
    if (!S.jigsaw) S.pick = null;
    const from = { ...S.cur };
    if (S.cur.x === c.x && S.cur.y === c.y) {
      const other = otherWay(c);
      if (other) S.cur.dir = other;
      // Listed paths of one direction cross each other: a second tap takes the next of those through the square.
      else if (S.P.lightPaths && c.shares && c.shares[S.cur.dir]) {
        const all = c.shares[S.cur.dir];
        sharedKeep = all[(all.indexOf(sharedKeep) + 1) % all.length];
      }
    } else {
      S.cur.x = c.x; S.cur.y = c.y;
      if (!c[S.cur.dir] && !rightOrDown()) S.cur.dir = waysAt(c, "across")[0] || "down";
      noteTurn(from);
    }
    // Picking a square picks a clue and does not raise the keyboard, which would cover the question the ladder
    // asks about it. Typing starts from the letter strip. A jigsaw's square picks no clue, so tapping one is a
    // decision to type.
    if (S.jigsaw) focusKbd(); else keepKbd();
    S.hintFocus = S.jigsaw ? S.hintFocus : null;
    refreshAll();
    if (!S.jigsaw && currentEntry()) followPick();
  }
  // Only a touch screen has to be taken to the letter strip, where its keyboard is summoned. With a hardware
  // keyboard the letters go straight into the grid, so the page stays where it is. CT_PANEL_SCROLL: the test
  // harness turns the scroll on (tools/fake_dom.js).
  function followPick() {
    if (isTouchPrimary() || window.CT_PANEL_SCROLL) scrollToHintPanel();
  }

  // Picking a clue off the list. A jigsaw's clue, and an off-grid one, stays off the grid.
  export function selectEntry(e, jumpToStart) {
    if (!S.jigsaw && !e.offGrid) { moveToEntry(e, jumpToStart); return; }
    pickOffGrid(e);
    scrollToHintPanel();
  }
  // Whether the square `c` is in the diagram of the line `e`, on a page of several `diagrams`, each numbered on its own: the
  // one whose title the line's list has. The answers of its pieces are in no one place.
  function inDiagram(e, c) {
    const parts = S.P.openGrid.diagrams;
    if (!parts) return true;
    const title = S.P.offGrid.slice(0, e.number).reduce((last, o) => o.heading || last, "");
    const k = parts.findIndex((p) => p.heading === title), from = parts.slice(0, Math.max(k, 0)).reduce((n, p) => n + p.rows, 0);
    return k >= 0 && S.P.entries.slice(from, from + parts[k].rows).some((row) => cellInEntry(c.x, c.y, row));
  }
  // A line of an `openGrid` names squares by the numbers printed in them ("57", "K. 1-26"), the first where it starts:
  // those are what the grid lights, and the cursor goes to the first. So with the squares it names by the grid's edges
  // ("B7-F9", `starts` and `ends`), and of a grid in parts the lights of its name.
  export function namedSquares(e) {
    if (e && e.ownSquares) return e.ownSquares.map(({ x, y }) => S.cells[y][x]);
    if (S.P.numberedParts && !S.P.openGrid) return partSquares(e);
    if (S.P.headLetters) return headedSquares(e);
    if (e && e.ends) return e.ends.map(({ x, y }) => S.cells[y][x]);
    const labels = S.P.openGrid && e && e.offGrid && S.P.squareLabels;
    if (labels && ["edge", "sum"].includes(S.P.openGrid.way)) {
      return lineSquares(e.number - 1).map(([x, y]) => (S.cells[y] || [])[x]).filter(Boolean);
    }
    const at = !labels ? [] : (String(e.label || "").match(/\d+|[a-z]+/gi) || [])
      .flatMap((name) => S.cells.flat().filter((c) => c && labels[c.y][c.x] === name && inDiagram(e, c)));
    return at.length === 1 && rightOrDown() ? countedSquares(e, at[0]) : at;
  }
  // A page whose lines run right or down, from their numbers (openGrid `heading`) or wherever the solver puts them: its
  // entries are rows, but the cursor may go down a column as well.
  export const rightOrDown = () => ["heading", "plain", "either", "edge", "sum"].includes((S.P.openGrid || {}).way);
  // The list a line is printed in, "across" or "down"; "" for one under any other title, or none.
  function listOf(e) {
    const said = (S.P.offGrid || []).slice(0, e.number).map((o) => o.heading).filter(Boolean).pop() || "";
    return /^(across|down)$/i.test(said) ? said.toLowerCase() : "";
  }
  // Whether an answer goes on over any edge that has no bar, on a page whose bars mark every light (openGrid `barred`, `wraps`).
  const joined = () => !!(S.P.openGrid || {}).barred && !!S.P.openGrid.wraps;
  // The open squares from c on along the row or down the column, to the next printed bar or block.
  function squaresFrom(c, down, delta = 1) {
    const out = [c], bars = S.P.bars || [], wall = down ? "b+" : "r+";
    for (;;) {
      const { cols, rows } = S.P.dimensions, round = joined(), at = out[out.length - 1];
      const x = at.x + (down ? 0 : delta), y = at.y + (down ? delta : 0);
      const next = round ? S.cells[(y + rows) % rows][(x + cols) % cols] : S.cells[y] && S.cells[y][x], first = delta > 0 ? at : next;
      if (!next || next === c || wall.includes((bars[first.y] || "")[first.x] || ".")) return out;
      out.push(next);
    }
  }
  // The squares of a line from its number's square on, where the page tells them: its list says the way, and its one
  // count is of squares (not where a square may take several letters or none, nor where answers run on, "4;4").
  // Of a number with two clues in one list (openGrid `pairs`) the counts are of answers that make one shorter entry, and a
  // down answer of a `moved` page may be somewhere else: each lights its number alone.
  function countedSquares(e, start) {
    const { pairs, moved } = S.P.openGrid, list = listOf(e);
    const twin = pairs && S.P.offGrid.some((o, i) => i + 1 !== e.number && o.label === e.label && listOf({ number: i + 1 }) === list);
    if (twin || moved && list === "down") return [start];
    const count = (e.clue || {}).enumeration || "";
    const n = S.P.fullSquares || S.P.blocksToAdd || S.P.numeric || count.includes(";") ? 0 : (count.match(/\d+/g) || []).reduce((sum, d) => sum + Number(d), 0);
    const run = list ? squaresFrom(start, list === "down") : [];
    return n && run.length >= n ? run.slice(0, n) : [start];
  }
  // The column the cursor is typing down, on such a page; [] while it goes along a row, but for one that goes on over an edge.
  // A picked line's own squares, which make no light, are typed in their order too.
  export function downSquares() {
    const own = S.pick && S.pick.ownSquares ? namedSquares(S.pick) : [];
    if (own.some((sq) => sq.x === S.cur.x && sq.y === S.cur.y)) return own;
    const down = S.cur.dir === "down", c = rightOrDown() && (down || joined()) && S.cells[S.cur.y] && S.cells[S.cur.y][S.cur.x];
    return c ? [...squaresFrom(c, down, -1).reverse(), ...squaresFrom(c, down).slice(1)] : [];
  }
  // Moves the cursor `delta` squares along that column, no further than its end.
  function stepDown(delta) {
    if (stepOver(delta)) return;
    const run = downSquares(), i = run.indexOf(S.cells[S.cur.y][S.cur.x]);
    ({ x: S.cur.x, y: S.cur.y } = run[Math.min(run.length - 1, Math.max(0, i + delta))]);
  }
  // On a page whose answers go on over the edge, moves the cursor from the last square of its row or column to the first
  // (openGrid `wraps`), or to that of the next one (`runsOn`), or back; false where it does not stand at such an edge.
  function stepOver(delta) {
    const { wraps, runsOn } = S.P.openGrid || {};
    if (!rightOrDown() || !(wraps || runsOn) || joined() || Math.abs(delta) !== 1) return false;
    const down = S.cur.dir === "down", { cols, rows } = S.P.dimensions, n = down ? rows : cols, at = down ? S.cur.y : S.cur.x;
    if (at !== (delta > 0 ? n - 1 : 0)) return false;
    const lines = down ? cols : rows, was = down ? S.cur.x : S.cur.y;
    if (runsOn && !wraps && was === (delta > 0 ? lines - 1 : 0)) return false;
    const to = delta > 0 ? 0 : n - 1, line = runsOn ? (was + delta + lines) % lines : was;
    const next = down ? S.cells[to][line] : S.cells[line][to];
    if (!next) return false;
    S.cur.x = next.x; S.cur.y = next.y;
    return true;
  }
  // The squares [x, y] that line k (from 0) of an `edge` page is named by, none where the page leaves its row to the solver
  // (tools/open_grid.py edge_lines), or that a `sum` page's label cites, "8S-C" or "S1-5" (cited_squares).
  function lineSquares(k) {
    const line = S.P.offGrid[k], edges = S.P.edgeLabels || {}, { cols, rows } = S.P.dimensions;
    if (S.P.openGrid.way === "sum") {
      const names = (edges.left || {}).labels || [];
      const m = /^(?:(\d{1,2})([A-Z])-([A-Z])|([A-Z])(\d{1,2})-(\d{1,2}))$/.exec(line.label || "");
      if (!m) return [];
      const ends = (m[1] ? [m[2], m[3]].map((n) => names.indexOf(n)) : [m[5] - 1, m[6] - 1]).sort((a, b) => a - b);
      return Array.from({ length: ends[1] - ends[0] + 1 }, (_, i) => (m[1] ? [m[1] - 1, ends[0] + i] : [ends[0] + i, names.indexOf(m[4])]));
    }
    const printed = S.P.squareLabels, bars = S.P.bars;
    // a number and a letter in the first square, "1 A": the row has the one of the kind the next row prints, the column the other
    const nameIn = (u, v, across) => {
      const said = printed[v][u].split(" "), beside = across ? (printed[1] || [])[0] : printed[0][1];
      return said[said.length > 1 && !/^\d+$/.test(beside || "") ? 1 : 0];
    };
    const named = (way) => {
      const across = way === "across", [x, y, w, h] = S.P.openGrid[way] || [0, 0, cols, rows];
      const lines = Array.from({ length: across ? h : w }, (_, i) => Array.from({ length: across ? w : h }, (__, j) =>
        (across ? [x + j, y + i] : [x + i, y + j])));
      const sides = (across ? ["left", "right"] : ["top", "bottom"]).map((side) => (edges[side] || {}).labels).filter(Boolean);
      const out = [];
      lines.forEach((squares, i) => new Set(sides.map((names) => names[(across ? y : x) + i])).forEach((name) => name && out.push([name, squares])));
      lines.forEach((squares) => squares.forEach(([u, v], i) => {
        if (!printed[v][u]) return;
        const end = S.P.openGrid.whole ? -1 : squares.findIndex(([p, q], j) => j >= i && bars && (across ? "r+" : "b+").includes(bars[q][p]));
        out.push([nameIn(u, v, across), squares.slice(i, end < 0 ? undefined : end + 1)]);
      }));
      return sides.length || printed.some((row) => row.some(Boolean)) ? out : lines.map((squares, i) => [String(i + 1), squares]);
    };
    const ways = { across: named("across"), down: named("down") }, seen = new Set();
    let list = null, own = true, squares = [];
    S.P.offGrid.slice(0, k + 1).forEach((o) => {
      if (o.heading) {
        const said = new Set((o.heading.toLowerCase().match(/\b(across|rows?|down|columns?)\b/g) || []).map((w) => (/^[ar]/.test(w) ? "across" : "down")));
        list = said.size === 1 ? [...said][0] : null;
      }
      const found = (list ? [list] : ["across", "down"]).flatMap((way) =>
        ways[way].filter(([name]) => name === o.label && way !== S.P.openGrid.plain).map(([, at]) => ({ key: way + at.join(" "), at })));
      squares = found.length === 1 ? found[0].at : [];
      own = found.length === 1 && (S.P.openGrid.order !== "first" || !seen.has(found[0].key));
      if (found.length === 1) seen.add(found[0].key);
    });
    return own ? squares : [];
  }
  export function pickOffGrid(e) {
    S.hintFocus = null;
    S.pick = e;
    const [start, next] = namedSquares(e);
    if (start) { S.cur.x = start.x; S.cur.y = start.y; }
    if (start && e.ownSquares) S.cur.dir = next.x === start.x ? "down" : "across";
    else if (start && rightOrDown()) S.cur.dir = listOf(e) || (next && next.x === start.x ? "down" : "across");
    refreshAll();
  }

  function moveToEntry(e, jumpToStart) {
    S.hintFocus = null;
    S.leadPick = e.vid || null;
    if (!S.jigsaw) S.pick = null;
    sharedKeep = e.vid ? e.base : entryId(e);
    S.cur.dir = wayOf(e);
    if (jumpToStart || e.whole || !cellInEntry(S.cur.x, S.cur.y, e)) {
      // jump to first empty cell of the entry, else its start
      standOn(e, Math.max(0, walkCells(e).findIndex((c) => !c.letter)));
      turn = 1;
    }
    refreshAll();
    followPick();
  }

  export const cellAt = (e, i) => { const { x, y } = squareAt(e, i); return S.cells[y][x]; };
  // Its squares in the order the cursor walks them and the letter strip shows them.
  export const walkCells = (e) => (e.offGrid ? entryCells(e) : walkOf(e).map(({ x, y }) => S.cells[y][x]));
  export const cellInEntry = (x, y, e) => (e.cells ? e.cells.some((c) => c.x === x && c.y === y) :
    (e.direction === "across" && y === e.position.y && x >= e.position.x && x < e.position.x + e.length) ||
    (e.direction === "down" && x === e.position.x && y >= e.position.y && y < e.position.y + e.length));
  // A square two lights cross on. Two listed paths cross in one direction, which `shares` holds.
  export const crossed = (c) => waysAt(c).length > 1 || !!(S.P.lightPaths && c.shares);
  // A listed light may come to one square twice, so where the cursor last stood along it is kept.
  let walked = 0;
  function indexIn(e) {
    if (!e.cells) return e.direction === "across" ? S.cur.x - e.position.x : S.cur.y - e.position.y;
    const here = (c) => !!c && c.x === S.cur.x && c.y === S.cur.y, squares = walkOf(e);
    return here(squares[walked]) ? walked : squares.findIndex(here);
  }
  // The way typing goes round a light whose start the solver has to find (`startHidden`): clockwise, or the other way
  // once the solver's last move by hand was one square anticlockwise along it.
  let turn = 1;
  // Where the page's arrows say which lights go the other way (`anticlockwise`), each goes its own, and along a drawn path
  // (`way` "path") every light goes one way.
  const wayRound = (e) => { const back = S.P.startHidden.anticlockwise || (S.P.startHidden.way === "path" && []); return back ? (back.includes(entryId(e)) ? -1 : 1) : turn; };
  const aroundFrom = (e, i, steps) => (i + (steps * wayRound(e)) + 2 * e.length) % e.length;
  function noteTurn(from) {
    const e = S.P.startHidden && gridEntry();
    if (!e || !goesRound(e)) return;
    const squares = walkOf(e), place = (at) => squares.findIndex((c) => c.x === at.x && c.y === at.y);
    const was = place(from), is = place(S.cur);
    const ring = squaresRound(e);
    turn = was >= 0 && was < ring && (was + ring - 1) % ring === is ? -1 : 1;
  }

  // Puts the cursor on square i of entry e, facing along the light it stands in when e runs through several.
  export function standOn(e, i) {
    const c = walkOf(e)[i];
    walked = i;
    S.cur.x = c.x; S.cur.y = c.y;
    if (e.whole) { S.cur.dir = e.cells[i].direction; sharedKeep = e.cells[i].light; }
  }

  export function moveInEntry(delta) {
    if (downSquares().length) { stepDown(delta); return; }
    if (stepOver(delta)) return;
    const e = gridEntry();
    if (!e) { stepLight(delta); return; }
    if (goesRound(e)) { standOn(e, aroundFrom(e, indexIn(e), delta)); return; }
    standOn(e, Math.min(e.length - 1, Math.max(0, indexIn(e) + delta)));
  }

  export function moveSpatial(dx, dy) {
    let { x, y } = S.cur;
    const from = { x, y };
    let left = S.cells.length * S.cells[0].length;   // among cells of any shape no run of steps may go round for ever
    do {
      const { cols, rows } = S.P.dimensions;
      const next = left-- && (beside(x, y, dx, dy) || (joined() && [(x + dx + cols) % cols, (y + dy + rows) % rows]));
      if (!next) return;
      [x, y] = next;
    } while (!S.cells[y][x]);   // round a ring this comes back to the square it left at the latest
    S.cur.x = x; S.cur.y = y;
    const c = S.cells[y][x];
    const wantDir = dx !== 0 ? "across" : "down";
    if (c[wantDir] || rightOrDown()) S.cur.dir = wantDir;
    else S.cur.dir = waysAt(c, "across")[0] || "down";
    noteTurn(from);
  }
  // The same square of the next layer of a cube, or of the one before, facing through where a light runs that way.
  export function moveThrough(delta) {
    const c = layerOn(S.cur.x, S.cur.y, delta);
    if (!c) return;
    S.cur.x = c.x; S.cur.y = c.y;
    if (c.through) S.cur.dir = "through"; else if (!c[S.cur.dir]) S.cur.dir = waysAt(c, "across")[0] || "down";
  }

  // After typing, land on the next square that still needs a letter, or step one square if everything ahead is
  // filled. When the square just typed in already held a letter, go to the very next square that is not locked,
  // filled or not, so a filled word can be retyped straight through.
  export function advanceToGap(overtype) {
    const column = downSquares();
    if (column.length) {
      const next = column.slice(column.indexOf(S.cells[S.cur.y][S.cur.x]) + 1).find((c) => (overtype ? !cellConfirmed(c) : !c.letter));
      if (next) ({ x: S.cur.x, y: S.cur.y } = next); else stepDown(1);
      return;
    }
    const e = gridEntry();
    if (e && goesRound(e)) {
      const cells = walkCells(e), at = indexIn(e);
      const next = cells.slice(1).map((_, k) => aroundFrom(e, at, k + 1))
        .find((j) => (overtype ? !cellConfirmed(cells[j]) : !cells[j].letter));
      if (next === undefined) moveInEntry(1); else standOn(e, next);
      return;
    }
    const light = e ? entryCells(e) : currentLight();
    const i = e && e.whole ? indexIn(e) : light ? light.findIndex((c) => c && c.x === S.cur.x && c.y === S.cur.y) : -1;
    if (overtype && light && i >= 0) {
      const j = light.findIndex((c, k) => k > i && c && !cellConfirmed(c));
      if (j >= 0 && e) { standOn(e, j); return; }
      if (j >= 0) { S.cur.x = light[j].x; S.cur.y = light[j].y; return; }
    }
    if (!e) {
      const gap = light && light.slice(i + 1).find((c) => !c.letter);
      if (gap) { S.cur.x = gap.x; S.cur.y = gap.y; } else stepLight(1);
      return;
    }
    for (let j = i + 1; j < e.length; j++) {
      if (!cellAt(e, j).letter) { standOn(e, j); return; }
    }
    moveInEntry(1);
  }

  export function stepEntry(delta) {
    const e = gridEntry();
    const lights = S.entries.filter((g) => !g.offGrid);
    let i = lights.indexOf(e);
    i = (i + delta + lights.length) % lights.length;
    moveToEntry(lights[i], true);
  }
