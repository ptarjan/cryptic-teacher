import { S } from "./state.js";
import { $, CLUE_PHONE_MQ, clueNearPanel, PIN_CLUE_MQ } from "./dom.js";
import { hasSymbols, letterOf, squareChars, squareKey } from "./text.js";
import { beacon, SYNC_ENDPOINT } from "./count.js";
import { stateKey, store } from "./store.js";
import { hintSave, loadHints } from "./hints.js";
import { resumeTiming } from "./clock.js";
import { annOf, entryKey, gridPrint } from "./entry.js";
import { pieceOut } from "./pieces.js";
import { BY_ID, canonicalId, INDEX, IS_ID } from "./ids.js";
import {
  fetchWithin, listFull, loadAllNow, loadAllSoon, loadForLink, loadForQuery, loadPuzzle, loadStartedPuzzles,
  migrateSavedIds, unzipText
} from "./index.js";
import { pauseTiming, saveState } from "./progress.js";
import { bindWelcome, nuxTyped } from "./newcomer.js";
import { endPaper, paper, paperable, paperHides, setOnPaper, togglePaper, verifyPaper } from "./paper.js";
import {
  copySyncCode, downloadProgress, joinCode, newSyncCode, pageLeaving, readProgressFile, renderSyncPanel, startScan,
  stopScan, syncNote, syncOn, syncPull, syncPush, syncPushSoon
} from "./sync.js";
import {
  NOTIFY_AFTER_KEY, notifyAvailable, notifyNote, notifyWanted, refreshNotify, renderNotifyPanel, saveNotify
} from "./notify.js";
import { applyPrinted, currentLight, forEachCell } from "./model.js";
import { cellAt, clueIsPinned, currentEntry, gridEntry, keyboardUp, scrollToHintPanel } from "./select.js";
import { backspace, clearCell, focusKbd, keepKbd, onKey, softKeyInput, typeLetter } from "./typing.js";
import { entryCells, groupSolved } from "./check.js";
import { rulesOpen, rungAvailable } from "./steps.js";
import { ladderFor } from "./ladder.js";
import { addRingLetter, forgetWheels, ring, ringBackspace } from "./wheel.js";
import { focusHint, guessAsk } from "./ask.js";
import { renderHintPanel } from "./panel.js";
import { toggleStats } from "./stats.js";
import { SERIES_BADGE } from "./badges.js";
import { applyRoute, PICKER_MENUS, renderPicker, showPanel, togglePicker } from "./picker.js";
import { adoptRow, at, openPuzzle, pointUrlAtPuzzle, refreshAll, setAddress, shareUrl, showApp } from "./open.js";
import { offlineInit } from "./offline.js";
import { autoUpdateInit } from "./update.js";

  // ---------- boot ----------

  // Feedback about the site itself, filed down the same pipe as a bad-hint
  // report with no clue attached and rung "site" — tools/reports.py is the queue
  // for both, and one queue is exactly why this does not get a route of its own.
  // Wired once at boot, not per render: it is a header panel like sync and
  // notify, nothing redraws it, and it has to be reachable when the complaint IS
  // the page.
  function bindFeedback() {
    const note = $("fb-note"), msg = $("fb-msg");
    if (!note) return;
    $("btn-feedback").onclick = () => { if (showPanel("fb-panel")) { note.focus(); beacon("feedback"); } };
    $("btn-feedback-close").onclick = () => showPanel("fb-panel", false);
    const send = () => {
      const text = (note.value || "").trim();
      if (!text) return;
      msg.textContent = "Sending…";
      fetch(SYNC_ENDPOINT.replace(/\/$/, "") + "/r", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ puzzle: S.P && S.P.id, clue: "", rung: "site", note: text }),
      }).then((r) => {
        if (!r.ok) throw new Error("HTTP " + r.status);
        note.value = "";
        msg.textContent = "Thank you — sent. A person reads every note.";
      }).catch((err) => {
        // The error itself, never "see the log": this box is the only place the
        // sender will ever hear anything back about it.
        msg.textContent = "Couldn’t send — please try again (error: " + ((err && err.message) || String(err)) + ").";
      });
    };
    $("fb-send").onclick = send;
    note.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && (ev.metaKey || ev.ctrlKey)) send();
    });
  }

  // Step 9: wherever the page scrolls the selected clue lives outside the panel, right on top of the answer boxes it
  // is the clue for. On a phone it is sticky there: in flow it sits flush on the typing box, and once the page scrolls
  // past it, it sticks to the top of the visible area. On a tablet it stays put; wider, it is the panel's first
  // child as it always was. The words are found by id (gw-N), so
  // moving the node loses nothing. Fake DOM elements have no parentNode, hence
  // the guards.
  function placeClueRow() {
    const clue = $("hint-clue"), panel = $("hint-panel"), grid = $("grid-wrap");
    if (!clue || !panel || !grid || !window.matchMedia) return;
    const pinned = matchMedia(PIN_CLUE_MQ).matches;
    const nearPanel = clueNearPanel();
    const col = grid.parentNode;
    clue.classList.toggle("near-panel", nearPanel);
    if (pinned) {
      if (col && panel.parentNode === col && clue.nextSibling !== panel) col.insertBefore(clue, panel);
    } else if (clue.parentNode !== panel) panel.insertBefore(clue, panel.firstChild);
  }
  // iOS pans the visual viewport inside the layout viewport while the soft
  // keyboard is up; position: sticky follows the layout viewport, so the phone's
  // pinned row is told where the visible top is (--vv-top: how far the visible
  // area starts inside the layout viewport).
  //
  // Only while the keyboard is up. That pan is the one thing --vv-top is for, and
  // when the keys go away iOS slides offsetTop back to 0 over the dismissal
  // animation, firing a string of scroll/resize events whose values each land a
  // frame after Safari has already painted the page at the new position. Copying
  // them made the row trail the page down and back: the flash and the jitter
  // Paul saw on dismissing the keyboard. With no keyboard the row belongs at the
  // layout top, so the value is 0 as soon as the keyboard is gone, and the
  // animation never reaches it. (A pinch-zoom pan is the other source of a
  // non-zero offsetTop, and the row should not chase that either.)
  //
  // Written once per frame from the state at that frame, not once per event: a
  // keyboard change fires resize and scroll separately, and writing between them
  // paints one frame from a half-updated viewport.
  function trackVisualViewport() {
    const vv = window.visualViewport;
    const root = document.documentElement;
    if (!vv || !vv.addEventListener || !root || !root.style) return;
    let queued = false, last = null;
    const write = () => {
      queued = false;
      const top = keyboardUp() ? Math.max(0, Math.round(vv.offsetTop || 0)) : 0;
      if (top === last) return;
      last = top;
      root.style.setProperty("--vv-top", top + "px");
    };
    const queue = () => {
      if (queued) return;
      if (typeof requestAnimationFrame !== "function") { write(); return; }
      queued = true;
      requestAnimationFrame(write);
    };
    vv.addEventListener("scroll", queue);
    vv.addEventListener("resize", queue);
    write();
  }

  function boot() {
    bindFeedback();
    placeClueRow();
    if (window.matchMedia) {
      const mq = matchMedia(PIN_CLUE_MQ);
      if (mq.addEventListener) mq.addEventListener("change", placeClueRow);
      const phone = matchMedia(CLUE_PHONE_MQ);
      if (phone.addEventListener) phone.addEventListener("change", placeClueRow);
    }
    trackVisualViewport();
    $("btn-stats").onclick = () => { if (toggleStats()) beacon("stats"); };
    $("btn-stats-close").onclick = () => toggleStats(false);
    // #stats is the stats page as a link, which is what a toast points at.
    if (location.hash === "#stats") toggleStats(true);
    bindWelcome();
    // The lesson is /learn/ — a page, reached by a plain link in the header,
    // because it is a document you read end to end.
    $("btn-picker").onclick = () => { if (togglePicker()) beacon("picker"); };
    $("btn-picker-close").onclick = () => togglePicker(false);
    // #picker opens it, as #stats does the stats: the home-screen app's
    // Puzzles tab (appnav.js) links here from pages that are not the app.
    if (location.hash === "#picker") togglePicker(true);
    window.addEventListener("popstate", applyRoute);
    window.addEventListener("hashchange", applyRoute);

    // ---- sync ----
    // The button is only offered if there is somewhere to sync to. A control
    // that explains it cannot work is worse than no control.
    if (!SYNC_ENDPOINT) $("btn-sync").classList.add("hidden");
    $("btn-sync").onclick = () => {
      if (showPanel("sync-panel")) { renderSyncPanel(); if (syncOn()) syncPull(); beacon("sync"); }
    };
    $("btn-sync-close").onclick = () => showPanel("sync-panel", false);

    /* Arriving from a scan. The code is filled in and the panel opened, but
       joining is still a press: a link is a thing anyone can send you, and a
       silent join would pour a stranger's crosswords into these ones. The
       parameter is dropped from the address bar either way, so a bookmark or a
       shared link is of the site and not of somebody's grids. */
    const params = new URLSearchParams(location.search);
    const scanned = (params.get("sync") || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (scanned.length === 8) {
      params.delete("sync");
      const rest = params.toString();
      setAddress(location.pathname + (rest ? "?" + rest : ""));
      showPanel("sync-panel", true);
      const already = store.get("ct:sync", null) === scanned;
      if (!already) $("sync-join-code").value = scanned;
      renderSyncPanel();
      syncNote(already ? "Already syncing with this code."
                       : "Code scanned — press “Use this code” to sync with it.");
    }

    // ---- notifications ----
    if (!notifyAvailable()) $("btn-notify").classList.add("hidden");
    $("btn-notify").onclick = () => {
      if (showPanel("notify-panel")) { renderNotifyPanel(); notifyNote(""); beacon("notify"); }
    };
    $("btn-notify-close").onclick = () => showPanel("notify-panel", false);
    // Bound to the list and not to the boxes, because renderNotifyPanel() throws
    // the boxes away and builds new ones after every save.
    $("notify-list").addEventListener("change", (ev) => {
      const box = ev.target;
      const series = box && box.dataset ? box.dataset.series : null;
      if (!series) return;
      const on = new Set(notifyWanted());
      if (box.checked) on.add(series); else on.delete(series);
      // Ordered off SERIES_BADGE, so what goes on the wire does not depend on
      // which box was tapped first.
      saveNotify(Object.keys(SERIES_BADGE).filter((s) => on.has(s)));
    });
    /* The time is stored first and asserted second, so a browser with no papers
       ticked still remembers it — saveNotify([]) is the unsubscribe, and running
       it here would turn "not before eight" into "never". */
    $("notify-after").addEventListener("change", (ev) => {
      const value = (ev.target && ev.target.value) || "";
      if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(value)) { renderNotifyPanel(); return; }
      store.set(NOTIFY_AFTER_KEY, value);
      const series = notifyWanted();
      if (!series.length) { notifyNote("Time saved — now tick a series to get notifications."); return; }
      saveNotify(series);
    });
    $("sync-start").onclick = () => {
      store.set("ct:sync", newSyncCode());
      renderSyncPanel();
      syncNote("Uploading…");
      syncPush();
    };
    $("sync-copy").onclick = copySyncCode;
    $("sync-download").onclick = downloadProgress;
    $("sync-restore").onclick = () => $("sync-file").click();
    $("sync-file").onchange = (ev) => {
      readProgressFile(ev.target.files && ev.target.files[0]);
      ev.target.value = ""; // so choosing the same file again still fires
    };
    $("sync-join").onclick = () => joinCode($("sync-join-code").value);
    // A browser with no camera to offer is not shown a button that asks for one.
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia)
      $("sync-scan").classList.add("hidden");
    $("sync-scan").onclick = startScan;
    $("sync-scan-stop").onclick = () => stopScan("");
    $("sync-stop").onclick = () => {
      // Local progress is deliberately left alone. Stopping sync means "don't
      // send my crosswords anywhere any more", not "throw away my crosswords".
      store.del("ct:sync");
      renderSyncPanel();
    };
    // Coming back to a tab is exactly when the other machine's work is waiting,
    // and it is the cheapest possible moment to ask.
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) { pauseTiming(); pageLeaving(); return; }
      resumeTiming();
      if (syncOn()) syncPull();
    });
    // pagehide covers the closes where visibilitychange never fires (iOS swipe-away, bfcache).
    window.addEventListener("pagehide", () => pageLeaving());
    // A desktop tab stays visible behind another window, so hidden is only half
    // of "in front of you"; focus is the other half.
    window.addEventListener("blur", pauseTiming);
    window.addEventListener("focus", resumeTiming);
    // Typing is the whole navigation model once the list outgrows a screen, so
    // the box is focused on open and Enter takes the top row — number in, puzzle
    // open, no mouse. Escape gets you back out; the global key handler ignores
    // inputs, so it has to be handled here.
    // Rows the list does not hold yet are asked for as the query needs them (loadForQuery).
    $("picker-search").addEventListener("input", () => {
      renderPicker();
      loadForQuery(($("picker-search").value || "").trim().toLowerCase());
    });
    $("picker-search").addEventListener("focus", loadAllSoon);
    PICKER_MENUS.forEach((id) => {
      $(id).addEventListener("focus", loadAllNow);
      $(id).addEventListener("mousedown", loadAllNow);
    });
    const keepMenus = () => {
      store.set("ct:picker", { paper: $("picker-paper").value || "", band: $("picker-band").value || "",
                               joy: $("picker-joy").value || "", tag: $("picker-tag").value || "" });
      renderPicker();
      loadForQuery(($("picker-search").value || "").trim().toLowerCase());
    };
    PICKER_MENUS.forEach((id) => $(id).addEventListener("change", keepMenus));
    $("picker-search").addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") { togglePicker(false); focusKbd(); return; }
      if (ev.key !== "Enter") return;
      const first = $("picker-list").children[0];
      const btn = first && first.children[0];
      if (btn && btn.onclick) btn.onclick();
    });

    // The menu on the title row holds paper mode's switch, clear word and reset
    // puzzle. It is closed by a second tap on its button, a tap anywhere else,
    // Escape, or choosing something in it (a menu that stays open over the grid
    // after "clear word" is in the way of the next word).
    function toggleMenu(open) {
      $("puzzle-menu").classList.toggle("hidden", !open);
      $("menu-btn").setAttribute("aria-expanded", open ? "true" : "false");
    }
    $("menu-btn").onclick = (ev) => {
      if (ev.stopPropagation) ev.stopPropagation();
      toggleMenu($("puzzle-menu").classList.contains("hidden"));
    };
    $("puzzle-menu").addEventListener("click", (ev) => {
      if (ev.stopPropagation) ev.stopPropagation();
      const t = ev.target;
      if (t && t.tagName === "BUTTON") toggleMenu(false);
    });
    document.addEventListener("click", () => toggleMenu(false));
    // Escape is heard on the menu and its button, not on the document: the
    // document's keydown is the typing handler, and focus is in the menu only
    // when it was reached by keyboard.
    const menuEsc = (ev) => { if (ev.key === "Escape") { toggleMenu(false); $("menu-btn").focus(); } };
    $("menu-btn").addEventListener("keydown", menuEsc);
    $("puzzle-menu").addEventListener("keydown", menuEsc);
    $("paper-done").onclick = () => { if (paperHides()) verifyPaper(); };
    $("paper-reveal").onclick = () => { if (paperHides()) endPaper(); };
    $("paper-toggle").onchange = () => togglePaper($("paper-toggle").checked);
    $("clear-entry").onclick = () => {
      const e = gridEntry();
      const light = !e && currentLight();
      if (light) light.forEach(clearCell);
      if (light) { refreshAll(); saveState(); }
      if (!e) return;
      entryCells(e).forEach((c) => { if (!c.printed) { c.letter = ""; c.wrong = false; c.revealed = false; } });
      refreshAll(); saveState();
    };
    $("reset-puzzle").onclick = () => {
      if (!confirm("Clear every letter and every hint you have used on this puzzle? This can’t be undone.")) return;
      // Deleting the save is not enough once there is a second device: an empty
      // slot reads as "never played this", so the other machine would hand the
      // whole grid back on the next pull. The reset is recorded as a moment
      // instead, and merge.js drops everything either side knew before it.
      const now = Date.now();
      // The clock goes with it. "Clear the grid and all hint history" means a
      // fresh attempt, and an attempt that starts on a grid you have already
      // solved once is not a time anything should be averaging. A save still
      // waiting goes too: written after this, it would start the new clock.
      clearTimeout(S.saveTimer);
      S.saveTimer = null;
      loadHints(null);
      store.set(stateKey(), Object.assign({ grid: gridPrint(S.P), letters: {}, letterAt: {} }, hintSave(),
                                          { timing: {}, clearedAt: now, updated: now }));
      forEachCell((c) => { c.letter = ""; c.wrong = false; c.revealed = false; });
      S.entries.forEach((e) => { if (e.offGrid) { e.typed = ""; e.revealed = false; } });
      applyPrinted();
      S.timing = {};
      // The wheel is dealt once per clue per attempt: a fresh attempt starts
      // every clue's letters over and deals them again.
      forgetWheels();
      if (paper.on && paperable()) setOnPaper(S.P.id, true);
      refreshAll();
      syncPushSoon();
    };

    document.addEventListener("keydown", (ev) => {
      if (ev.target && (ev.target.tagName === "INPUT" && ev.target.id !== "kbd" || ev.target.tagName === "TEXTAREA")) return;
      // A select owns every key while it has focus, open or closed. Where the
      // page draws the open list (appearance: base-select), focus sits on an
      // <option>, so arrows and Enter would otherwise steer the grid instead.
      if (ev.target && ev.target.closest && ev.target.closest("select")) return;
      // A symbol may need Alt (a Mac's Option-3 is #) or AltGr (Ctrl+Alt: €).
      if (ev.metaKey || ((ev.ctrlKey || ev.altKey) && !(hasSymbols() && ev.altKey && squareKey(ev.key)))) return;
      nuxTyped(ev);
      // Tab, Enter and Space belong to whatever control has focus. onKey swallows
      // all three on behalf of the grid, so forwarding them from a focused button
      // makes the page keyboard-dead: Tab never moves on and Enter flips the
      // grid's direction instead of pressing the button under the cursor.
      const el = document.activeElement;
      const onControl = el && el.id !== "kbd" &&
        (el.tagName === "BUTTON" || el.tagName === "A" || el.tagName === "SELECT");
      if (onControl && (ev.key === "Tab" || ev.key === "Enter" || ev.key === " ")) return;
      onKey(ev);
    });
    // mobile soft keyboards often only fire `input`
    $("kbd").addEventListener("input", (ev) => {
      // Value is deliberately kept (see softKeyInput in typing.js).
      softKeyInput(ev, (c) => { const v = squareChars(c); if (v) typeLetter(v[v.length - 1]); }, backspace);
    });

    // The anagram ring's own hidden input, wired once here rather than inside
    // renderHintPanel(): #ana-kbd is a static element (see index.html) that
    // survives every ring redraw, so it only ever needs one set of listeners,
    // the same way #kbd's are wired once for the life of the page.
    $("ana-kbd").addEventListener("keydown", (ev) => {
      const k = ev.key;
      if (/^[a-zA-Z]$/.test(k)) { addRingLetter(k.toUpperCase()); ev.preventDefault(); }
      else if (k === "Backspace") { ringBackspace(); ev.preventDefault(); }
      // Anything else (Tab, Escape, arrows...) is left alone — this is a real
      // input and those keys already do the right thing on one.
    });
    // Same mobile fallback as #kbd: some on-screen keyboards report every key
    // as "Unidentified" and only the resulting `input` event is trustworthy.
    $("ana-kbd").addEventListener("input", (ev) => {
      softKeyInput(ev, (c) => { const v = letterOf(c); if (v) addRingLetter(v[v.length - 1]); }, ringBackspace);
    });
    // Losing focus has to redraw too, or the outline wheelHTML() drew off
    // activeElement would sit there until some unrelated render happened to
    // clear it.
    $("ana-kbd").addEventListener("blur", () => { if (ring) renderHintPanel(); });

    // THE ONE PLACE THAT SUMMONS A KEYBOARD: the letter strip, the row of boxes
    // for the answer. Tapping the squares you are about to fill in is the only
    // tap on the page that says "I am going to type" — everything else on the
    // way to an answer is reading and choosing.
    //
    // On mousedown, because iOS only opens the keyboard for a focus() inside the
    // gesture and this strip re-renders itself on the way through: by the time a
    // click handler's focus() ran, the box that was tapped would have been thrown
    // away with the rest of the strip's innerHTML, leaving a moved cursor and no
    // keyboard.
    //
    // Summoning a keyboard is a viewport change like any other, and what it
    // covers is the clue sitting directly above the strip that was tapped.
    // placeHintPanel already corrects for a keyboard that arrives
    // a beat late — its watch window exists for exactly that — so this tap only
    // needs to arm it, the way picking a square does.
    //
    // Only on the tap that RAISES the keyboard. The strip is also how you steer,
    // and re-placing the panel under every steer would move the clue on each box
    // you touched. Nothing is newly covered by a keyboard
    // that was already up, so there is nothing to correct for.
    $("hint-pattern").addEventListener("mousedown", () => {
      const up = document.activeElement === $("kbd");
      focusKbd();
      // On a phone the clue row is pinned, not part of the panel's travel.
      if (!up) scrollToHintPanel(clueIsPinned() ? "hint-pattern" : "hint-clue", "hint-panel", "hint-pattern");
    });

    // Everything else keeps a keyboard and never raises one. Picking a square is
    // how you pick a CLUE, and the ladder answers a new clue with a
    // question you answer by tapping, so tapping the grid is not a decision to
    // type. The hint buttons, the clue lists and the grid share this rule, so
    // the strip is the only exception and the strip is where typing starts.
    //
    // Bound to the containers, not the buttons, because refreshAll() throws the
    // buttons away and rebuilds them on every render. The mousedown listener
    // runs before the default focus transfer, so activeElement still says
    // whether the keyboard was up when the finger landed.
    ["grid", "clues-across", "clues-down", "clues-unclued", "clues-offgrid", "hint-track", "hint-next", "hint-escape", "hint-body", "hint-clue"].forEach((id) =>
      $(id).addEventListener("mousedown", keepKbd));

    // Bound here for the same reason, and to the list rather than to a row: the
    // rows are rebuilt with every puzzle, and the second click of the double-tap
    // accident lands on a different row from the first — see clueTapIsAnAccident.
    ["clues-across", "clues-down", "clues-unclued", "clues-offgrid"].forEach((id) =>
      $(id).addEventListener("touchstart", () => { S.clueTouchAt = Date.now(); },
                             { passive: true }));

    // The letter strip is also how you steer: tap a box to put the cursor on
    // that square of the current entry.
    // A rule chip on a rung opens or closes that rung's general rule.
    $("hint-body").addEventListener("click", (ev) => {
      const data = (ev.target && ev.target.dataset) || {};
      const rung = data.rule;
      const e = currentEntry();
      // A blank chip in the Pieces formula only makes that piece the current
      // one: its question (point at the words that give it) goes up if it has
      // one, and "Show me" then acts on it alone. A tap never spends.
      if (data.piece !== undefined && e) {
        const i = Number(data.piece);
        const ann = annOf(e);
        if (!ann || !Number.isInteger(i) || pieceOut(e, i) || groupSolved(e)) return;
        if (!rungAvailable(e, ladderFor(e), "blocks")) return;
        const key = entryKey(e);
        S.helpOn = { key, rung: "blocks", step: i };
        S.guessing = guessAsk(e, "blocks", i)
          ? { key, rung: "blocks", step: i, picked: [] } : null;
        if (S.guessing) focusHint("guess");
        refreshAll();
        return;
      }
      if (!rung || !e) return;
      const k = entryKey(e) + "|" + rung;
      if (!rulesOpen.delete(k)) rulesOpen.add(k);
      renderHintPanel();
    });

    $("hint-pattern").addEventListener("click", (ev) => {
      const box = ev.target && ev.target.dataset ? ev.target : null;
      const idx = box ? Number(box.dataset.i) : NaN;
      const e = currentEntry();
      if (!e || e.offGrid || !Number.isInteger(idx)) return;
      const c = cellAt(e, Math.max(0, Math.min(e.length - 1, idx)));
      S.cur.x = c.x; S.cur.y = c.y;
      // Focus first: refreshAll() rebuilds this strip and removes the node the
      // click is still travelling through.
      focusKbd(); refreshAll();
    });

    let idxLinkDone = false;
    // Partial index: draw the puzzle the URL (or the last one) names from its
    // own file now, and run the rest of the boot once the full index is in.
    if (INDEX.partial) {
      // The newest rows are here already: draw from them, and loadShards
      // fetches the rest as it is needed.
      fastOpen(bootWithIndex);
    } else {
      bootWithIndex();
    }

    if (new URLSearchParams(location.search).get("src") === "push") beacon("push-open");
    function bootWithIndex() {
    // A link that names a puzzle by anything but its id needs rows this list
    // may not hold yet: fetch them (one series for a series-date alias, all
    // for a bare number), then boot as ever.
    const linked = new URLSearchParams(location.search).get("p");
    // A canonical id fastOpen has already drawn (BY_ID holds its row, made
    // from the puzzle's own file) opens as it is; the shards fill in later.
    if (linked && !listFull() && !IS_ID[linked] && !BY_ID[linked] && !idxLinkDone) {
      idxLinkDone = true;
      loadForLink(linked, bootWithIndex);
      return;
    }
    if (!INDEX.puzzles.length) {
      $("puzzle-title").textContent = "No puzzles found — run tools/fetch_puzzle.py first.";
      showApp();
      return;
    }
    // ?p=30072 wins over the remembered puzzle: the static answer pages under
    // /puzzles/<n>/ link in that way, and dropping someone on last night's
    // puzzle instead of the one they clicked would be baffling.
    // Links that name a puzzle by an older spelling of its id must keep
    // opening the puzzle they named.
    migrateSavedIds();
    const askedRaw = new URLSearchParams(location.search).get("p");
    const asked = askedRaw ? canonicalId(askedRaw) : null;
    // ?p=4098, a bare number or an old book id, names a puzzle by a spelling
    // that is not its id, and rewriting only the bar leaves the old URL a page
    // of its own for crawlers to index apart from the puzzle.
    // So it is a real navigation, to the address picking that puzzle gives
    // (shareUrl), with the tab flag the write-up's <head> sends back into the
    // app (app_return in tools/build_seo_pages.py). A crawler carries no flag
    // and stays on the write-up.
    if (asked && asked !== askedRaw && BY_ID[asked] && location.replace) {
      const c = new URLSearchParams(location.search).get("c");
      store.session.set(`ct:app:${asked}`, 1); // no storage: the write-up shows
      location.replace(shareUrl(asked, c ? encodeURIComponent(c) : null));
      return;
    }
    const last = store.get("ct:last", null);
    const firstAnnotated = (INDEX.puzzles.find((p) => p.annotated) || INDEX.puzzles[0]).id;
    // Decided off the INDEX, which is already here, rather than off the loaded
    // files, which are not: this is the id whose file we are about to go and get.
    const want = (asked && BY_ID[asked]) ? asked : (last && BY_ID[last]) ? last : firstAnnotated;
    loadPuzzle(want, () => {
      if (!window.CRYPTIC_PUZZLES[want]) {
        // Say which one and why. The alternative — falling back to some other
        // puzzle — hides a broken deploy behind a crossword nobody asked for.
        $("puzzle-title").textContent =
          `Could not load puzzle ${want}. You may be offline, or the site can’t be reached. `;
        const retry = document.createElement("button");
        retry.className = "ghost small";
        retry.textContent = "Retry";
        retry.onclick = () => location.reload();
        $("puzzle-title").appendChild(retry);
        showApp();
        return;
      }
      if (fast.id === want) {
        // Already on screen from its own file, with a row made from that file.
        // The real row may know more (tags, style): adoptRow redraws what it feeds.
        if (asked) pointUrlAtPuzzle(want);
        adoptRow(BY_ID[want]);
      } else {
        openPuzzle(want, !!asked);
      }
      // Everything below is after the first paint on purpose. The pull is a
      // network round trip and the solver should be looking at yesterday's
      // letters while it happens, not a blank page; if it brings anything new,
      // applyEnvelope redraws. The started puzzles are only needed by the
      // picker, which is shut.
      if (syncOn()) syncPull();
      // Same reasoning: a round trip that keeps the Worker's copy of this
      // device alive, run behind a grid that is already on screen.
      refreshNotify();
      offlineInit();
      autoUpdateInit();
      loadStartedPuzzles(() => {
        if (!$("picker-panel").classList.contains("hidden")) renderPicker();
      });
    });
    }
  }

  // The puzzle the address names (?p=), or else the one played last, drawn
  // from its own file before the rest of the list has arrived. `fast.id` is
  // set only when it was drawn; any miss (an old spelling of an id, a reprint,
  // offline with nothing cached) leaves the normal boot to open it. The
  // unversioned .gz is what sw.js serves network-first, cache when offline.
  const fast = { id: null };
  function fastOpen(done) {
    const raw = new URLSearchParams(location.search).get("p") || store.get("ct:last", null);
    if (!raw || !/^[A-Za-z0-9_.-]+$/.test(raw) || !window.fetch || location.hash) return done();
    fetchWithin(at("puzzles/" + raw + ".js.gz"), { cache: "no-cache" })
      .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.arrayBuffer(); })
      .then(unzipText)
      .then((text) => {
        new Function("window", text)(window);
        const puz = window.CRYPTIC_PUZZLES[raw];
        if (!puz) return;
        BY_ID[raw] = { id: raw, number: puz.number, series: puz.series, name: puz.name, file: raw + ".js",
          ...(puz.setter ? { setter: puz.setter } : {}),
          ...(puz.date ? { date: puz.date } : {}), ...(puz.year ? { year: puz.year } : {}),
          // The build's own verdict (fetch_puzzle.puzzle_is_annotated), never re-derived here.
          annotated: puz.annotated === true, unlisted: false };
        fast.id = raw;
        openPuzzle(raw, false);
      })
      .catch(() => { fast.id = null; delete window.CRYPTIC_PUZZLES[raw]; })
      .then(done);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
