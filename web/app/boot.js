import { S } from "./state.js";
import { $, CLUE_PHONE_MQ, clueNearPanel, PIN_CLUE_MQ } from "./dom.js";
import { beacon, SYNC_ENDPOINT } from "./count.js";
import { store } from "./store.js";
import { resumeTiming } from "./clock.js";
import { BY_ID, canonicalId, INDEX, IS_ID } from "./ids.js";
import {
  fetchServed, listFull, loadForLink, loadPuzzle, loadStartedPuzzles, migrateSavedIds
} from "./index.js";
import { pauseTiming } from "./progress.js";
import { bindWelcome } from "./newcomer.js";
import { pageLeaving, syncOn, syncPull } from "./sync.js";
import { bindNotify, refreshNotify } from "./notify.js";
import { keyboardUp } from "./select.js";
import { toggleStats } from "./stats.js";
import { bindPicker, bindPickerSearch, renderPicker, showPanel } from "./picker.js";
import { adoptRow, openPuzzle, pointUrlAtPuzzle, shareUrl, showApp } from "./open.js";
import { offlineInit } from "./offline.js";
import { autoUpdateInit } from "./update.js";
import { bindSync, bindSyncPanel } from "./syncpanel.js";
import { bindMenu } from "./menu.js";
import { bindReset } from "./reset.js";
import { bindKeys } from "./keys.js";

  // ---------- boot ----------

  // Feedback about the site goes down the same route as a bad-hint report, with no clue and rung "site";
  // tools/reports.py reads both.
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
        // Show the error itself: this box is the only place the sender hears back.
        msg.textContent = "Couldn’t send — please try again (error: " + ((err && err.message) || String(err)) + ").";
      });
    };
    $("fb-send").onclick = send;
    note.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && (ev.metaKey || ev.ctrlKey)) send();
    });
  }

  // Wherever the page scrolls (PIN_CLUE_MQ) the selected clue sits outside the panel, right above it: sticky on a
  // phone, static on a tablet. Otherwise it is the panel's first child. Its words are found by id (gw-N), so
  // moving the node loses nothing. The guards are for the tests' fake DOM.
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
  // --vv-top is how far the visible area starts inside the layout viewport. iOS pans the visual viewport while the
  // soft keyboard is up, but position: sticky follows the layout viewport, so the phone's pinned row needs it.
  //
  // It is 0 with no keyboard: while the keys go away, iOS slides offsetTop back over many events that each land a
  // frame late, and copying them makes the row jitter. A pinch-zoom pan should not move the row either.
  //
  // Written once per frame, not per event: a keyboard change fires resize and scroll separately, and writing
  // between them paints a half-updated viewport.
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
    // Coming back to a tab is when another device's work may be waiting.
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) { pauseTiming(); pageLeaving(); return; }
      resumeTiming();
      if (syncOn()) syncPull();
    });
    // pagehide covers the closes where visibilitychange never fires (iOS swipe-away, bfcache).
    window.addEventListener("pagehide", () => pageLeaving());
    // A desktop tab stays visible behind another window, so blur and focus pause the clock too.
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
    // #stats is the stats page as a link, which a toast points at.
    if (location.hash === "#stats") toggleStats(true);
    bindWelcome();
    bindPicker();
    bindSync();
    bindNotify();
    bindSyncPanel();
    bindLeaving();
    bindPickerSearch();
    bindMenu();
    bindReset();
    bindKeys();
    // Partial index: draw the puzzle the URL (or the last one) names from its own file now, and run the rest of
    // the boot after. loadShards fetches the other rows as they are needed.
    if (INDEX.partial) {
      fastOpen(bootWithIndex);
    } else {
      bootWithIndex();
    }
    if (new URLSearchParams(location.search).get("src") === "push") beacon("push-open");
  }

  let idxLinkDone = false;
  function bootWithIndex() {
    // A link that names a puzzle by anything but its id may need rows this list does not hold yet: fetch them,
    // then boot.
    const linked = new URLSearchParams(location.search).get("p");
    // A canonical id fastOpen has already drawn has its row in BY_ID, made from the puzzle's own file.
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
    // ?p= wins over the remembered puzzle: the answer pages under /puzzles/ link in that way. Saves move to the
    // current ids first, so an older spelling keeps its progress.
    migrateSavedIds();
    const askedRaw = new URLSearchParams(location.search).get("p");
    const asked = askedRaw ? canonicalId(askedRaw) : null;
    // ?p= with a bare number or an old id is a real navigation to the puzzle's own address (shareUrl): rewriting
    // only the address bar would leave the old URL for crawlers to index apart from the puzzle. ct:go makes the
    // write-up's <head> go on to the app, once, and ct:app on a reload or back/forward (app_return in
    // tools/page_puzzle.py); a crawler has neither and stays on the write-up.
    if (asked && asked !== askedRaw && BY_ID[asked] && location.replace) {
      const c = new URLSearchParams(location.search).get("c");
      store.session.set(`ct:app:${asked}`, 1); // no storage: the write-up shows
      store.session.set(`ct:go:${asked}`, 1);
      location.replace(shareUrl(asked, c));
      return;
    }
    const last = store.get("ct:last", null);
    const firstAnnotated = (INDEX.puzzles.find((p) => p.annotated) || INDEX.puzzles[0]).id;
    // Decided off the index: the puzzle files are not loaded yet.
    const want = (asked && BY_ID[asked]) ? asked : (last && BY_ID[last]) ? last : firstAnnotated;
    loadPuzzle(want, () => showFirst(want, asked));
  }

  // The wanted puzzle's file has answered: draw it, or say it could not be had.
  function showFirst(want, asked) {
    if (!window.CRYPTIC_PUZZLES[want]) { sayNotLoaded(want); return; }
    if (fast.id === want) {
      // Already on screen, with a row made from its own file. The real row may know more (tags, style): adoptRow
      // redraws what it feeds.
      if (asked) pointUrlAtPuzzle(want);
      adoptRow(BY_ID[want]);
    } else {
      openPuzzle(want, !!asked);
    }
    afterFirstPaint();
  }

  function sayNotLoaded(want) {
    // Say which one and why. Falling back to some other puzzle would hide a broken deploy.
    $("puzzle-title").textContent =
      `Could not load puzzle ${want}. You may be offline, or the site can’t be reached. `;
    const retry = document.createElement("button");
    retry.className = "ghost small";
    retry.textContent = "Retry";
    retry.onclick = () => location.reload();
    $("puzzle-title").appendChild(retry);
    showApp();
  }

  // The update check, begun once: after the first puzzle is drawn, or at the first uncaught error if that comes
  // sooner. A page from a cache can name a stamp of app.js no cache holds, and the server answers any stamp with its
  // newest app.js: that one may ask for an element the older page lacks, and throw before it draws. The check finds
  // the server's page newer and reloads onto it.
  let updating = false;
  function startUpdates() {
    if (updating) return;
    updating = true;
    autoUpdateInit();
  }

  function afterFirstPaint() {
    // All of this waits until the grid is on screen, because it is network work. If the pull brings anything new,
    // sync.js redraws. The started puzzles are only needed by the picker.
    if (syncOn()) syncPull();
    refreshNotify();
    offlineInit();
    startUpdates();
    loadStartedPuzzles(() => {
      if (!$("picker-panel").classList.contains("hidden")) renderPicker();
    });
  }

  // The puzzle the address names (?p=), or else the one played last, drawn from its own file before the rest of
  // the list has arrived. `fast.id` is set only when it was drawn; any miss (an old spelling of an id, a reprint,
  // offline with nothing cached) leaves the normal boot to open it. sw.js answers this from a held copy at once;
  // the update check (update.js) swaps in a corrected one.
  const fast = { id: null };
  function fastOpen(done) {
    const raw = new URLSearchParams(location.search).get("p") || store.get("ct:last", null);
    if (!raw || !/^[A-Za-z0-9_.-]+$/.test(raw) || !window.fetch || location.hash) return done();
    fetchServed(raw)
      .then((puz) => {
        if (!puz) return;
        BY_ID[raw] = { id: raw, number: puz.number, series: puz.series, name: puz.name, file: raw + ".js",
          ...(puz.setter ? { setter: puz.setter } : {}),
          ...(puz.date ? { date: puz.date } : {}), ...(puz.year ? { year: puz.year } : {}),
          // The build's own verdict (puzzle_is_annotated in tools/puzzle_io.py), never re-derived here.
          annotated: puz.annotated === true, unlisted: false };
        fast.id = raw;
        openPuzzle(raw, false);
      })
      .catch(() => { fast.id = null; delete window.CRYPTIC_PUZZLES[raw]; })
      .then(done);
  }

  window.addEventListener("error", startUpdates);
  window.addEventListener("unhandledrejection", startUpdates);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
