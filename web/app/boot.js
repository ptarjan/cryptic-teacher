import { S } from "./state.js";
import { $, CLUE_PHONE_MQ, clueNearPanel, PIN_CLUE_MQ } from "./dom.js";
import { beacon, SYNC_ENDPOINT } from "./count.js";
import { store } from "./store.js";
import { resumeTiming } from "./clock.js";
import { BY_ID, canonicalId, INDEX, IS_ID } from "./ids.js";
import {
  fetchWithin, listFull, loadForLink, loadPuzzle, loadStartedPuzzles, migrateSavedIds, unzipText
} from "./index.js";
import { pauseTiming } from "./progress.js";
import { bindWelcome } from "./newcomer.js";
import { pageLeaving, syncOn, syncPull } from "./sync.js";
import { bindNotify, refreshNotify } from "./notify.js";
import { keyboardUp } from "./select.js";
import { toggleStats } from "./stats.js";
import { bindPicker, bindPickerSearch, renderPicker, showPanel } from "./picker.js";
import { adoptRow, at, openPuzzle, pointUrlAtPuzzle, shareUrl, showApp } from "./open.js";
import { offlineInit } from "./offline.js";
import { autoUpdateInit } from "./update.js";
import { bindSync, bindSyncPanel } from "./syncpanel.js";
import { bindMenu } from "./menu.js";
import { bindReset } from "./reset.js";
import { bindKeys } from "./keys.js";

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

  function bindClueRow() {
    placeClueRow();
    if (window.matchMedia) {
      const mq = matchMedia(PIN_CLUE_MQ);
      if (mq.addEventListener) mq.addEventListener("change", placeClueRow);
      const phone = matchMedia(CLUE_PHONE_MQ);
      if (phone.addEventListener) phone.addEventListener("change", placeClueRow);
    }
  }

  function bindLeaving() {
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
  }

  // Every listener of the page, once, in this order; then the first puzzle.
  function boot() {
    bindFeedback();
    bindClueRow();
    trackVisualViewport();
    $("btn-stats").onclick = () => { if (toggleStats()) beacon("stats"); };
    $("btn-stats-close").onclick = () => toggleStats(false);
    // #stats is the stats page as a link, which is what a toast points at.
    if (location.hash === "#stats") toggleStats(true);
    bindWelcome();
    // The lesson is /learn/ — a page, reached by a plain link in the header,
    // because it is a document you read end to end.
    bindPicker();
    bindSync();
    bindNotify();
    bindSyncPanel();
    bindLeaving();
    bindPickerSearch();
    bindMenu();
    bindReset();
    bindKeys();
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
  }

  let idxLinkDone = false;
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
    loadPuzzle(want, () => showFirst(want, asked));
  }

  // The wanted puzzle's file has answered: draw it, or say it could not be had.
  function showFirst(want, asked) {
    if (!window.CRYPTIC_PUZZLES[want]) { sayNotLoaded(want); return; }
    if (fast.id === want) {
      // Already on screen from its own file, with a row made from that file.
      // The real row may know more (tags, style): adoptRow redraws what it feeds.
      if (asked) pointUrlAtPuzzle(want);
      adoptRow(BY_ID[want]);
    } else {
      openPuzzle(want, !!asked);
    }
    afterFirstPaint();
  }

  function sayNotLoaded(want) {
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
  }

  function afterFirstPaint() {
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
