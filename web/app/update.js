import { $ } from "./dom.js";
import { store } from "./store.js";
import { pageLeaving } from "./sync.js";
import { at, homeUrl } from "./open.js";
import { served, unzipText } from "./index.js";

  /* Self-update. A Home Screen app is resumed from memory and may never navigate, so a deploy can take a long time
     to reach it. On launch, and when the app comes back to the front (at most every UPDATE_GAP_MS), it asks for a
     new sw.js and fetches the home HTML and head-live.json with cache "no-store", which sw.js lets through to the
     network. A stamped asset (?v=<hash>) this page does not have, or a changed list, means a newer version. So does
     a changed puzzle file, for the one this page drew from an unstamped address (served, in index.js).
     A reload loses nothing (progress is saved, keepView restores the view), but a solver mid-word should not see the
     grid vanish: after input in the last UPDATE_BUSY_MS a pill is shown, and the reload waits for a tap on it or
     for the app to be hidden and shown again. The reload first pushes any pending sync.
     The worker answers launches from its held copies, so the check hands it the copies it compared ("adopt" in
     sw.js) and the reload waits for that; otherwise the reloaded page would find the same update again. A page that
     finds something newer within UPDATE_LOOP_MS of its own update reload shows the pill, so it cannot loop. */
  const UPDATE_GAP_MS = 5 * 60 * 1000, UPDATE_BUSY_MS = 20 * 1000, UPDATE_LOOP_MS = 2 * 60 * 1000;
  // A worker that does not know "adopt" never answers it: the reload goes ahead after this long.
  const UPDATE_ADOPT_MS = 3000;
  const UPDATE_RELOAD_KEY = "ct:updReload";
  export function autoUpdateInit() {
    if (typeof fetch !== "function" || location.protocol === "file:") return;
    let lastCheck = 0, lastInput = 0, found = false, checking = false, adopted = Promise.resolve();
    ["keydown", "input", "pointerdown"].forEach((t) =>
      document.addEventListener(t, () => { lastInput = Date.now(); }, true));
    const stamps = (pairs) => {
      const out = new Set();
      pairs.forEach((u) => {
        try {
          const x = new URL(u, homeUrl());
          if (x.search.startsWith("?v=") && x.origin === location.origin) out.add(x.pathname + x.search);
        } catch (e) { /* skip */ }
      });
      return out;
    };
    const mine = () => stamps([...document.querySelectorAll("script[src],link[href]")]
      .map((el) => el.getAttribute("src") || el.getAttribute("href")));
    const theirs = (html) => stamps((html.match(/(?:src|href)="[^"]*\?v=[0-9a-f]+"/g) || [])
      .map((m) => m.slice(m.indexOf('"') + 1, -1)));
    // Sent as soon as the check finds newer copies, so a relaunch instead of a reload boots on them too. Resolves
    // when the worker says they are written.
    function adopt(entries) {
      const sw = navigator.serviceWorker && navigator.serviceWorker.controller;
      if (!sw || !entries.length || typeof MessageChannel !== "function") return Promise.resolve();
      return new Promise((done) => {
        const ch = new MessageChannel();
        ch.port1.onmessage = () => { ch.port1.close(); done(); };
        setTimeout(done, UPDATE_ADOPT_MS);
        sw.postMessage({ type: "adopt", entries }, [ch.port2]);
      });
    }
    function reloadNow() {
      store.session.set(UPDATE_RELOAD_KEY, Date.now());
      adopted.then(() => pageLeaving()).then(() => location.reload());
    }
    function pill() {
      if ($("update-pill")) return;
      const b = document.createElement("button");
      b.id = "update-pill";
      b.type = "button";
      b.textContent = "Updated — tap to reload";
      b.className = "update-pill";
      b.onclick = reloadNow;
      document.body.appendChild(b);
    }
    function apply(fromVisible) {
      if (!found) return;
      const recent = Date.now() - Number(store.session.get(UPDATE_RELOAD_KEY, 0) || 0) < UPDATE_LOOP_MS;
      const busy = Date.now() - lastInput < UPDATE_BUSY_MS;
      if (recent || (busy && !fromVisible)) { pill(); return; }
      reloadNow();
    }
    // The server's copy of the puzzle this page was served, when it is not the same one: a correction. A body that
    // is no puzzle (a captive portal) is not one.
    function correction() {
      const { url, text } = served;
      if (!url) return Promise.resolve(null);
      return fetch(url, { cache: "no-store" })
        .then((r) => (r.ok && !r.redirected ? r.arrayBuffer() : null))
        .then((body) => body && Promise.resolve(unzipText(body))
          .then((now) => (now !== text && now.includes("CRYPTIC_PUZZLES") ? { url, body } : null)))
        .catch(() => null);
    }
    function check() {
      if (checking || (navigator.onLine === false)) return;
      if (Date.now() - lastCheck < UPDATE_GAP_MS) return;
      lastCheck = Date.now();
      checking = true;
      if (navigator.serviceWorker) navigator.serviceWorker.getRegistration().then((r) => r && r.update()).catch(() => {});
      // The worker answers the page and its puzzle list from held copies, so both are compared with the server's.
      const liveUrl = at("puzzles/idx/head-live.json"), homeAt = at("./");
      const live = fetch(liveUrl, { cache: "no-store" })
        .then((r) => (r.ok && !r.redirected ? r.text() : ""), () => "");
      const puzzle = correction();
      fetch(homeAt, { cache: "no-store", credentials: "same-origin" })
        .then((r) => (r.ok && !r.redirected ? r.text() : ""))
        .then((html) => Promise.all([live, puzzle]).then(([text, fixed]) => {
          const now = mine();
          let newer = !!fixed;
          if (text && window.ctLiveText && text !== window.ctLiveText) newer = true;
          if (html && now.size) for (const s of theirs(html)) if (!now.has(s)) { newer = true; break; }
          if (newer && !found) {
            found = true;
            const entries = [];
            if (html) entries.push({ url: homeAt, body: html });
            if (text) entries.push({ url: liveUrl, body: text });
            if (fixed) entries.push(fixed);
            adopted = adopt(entries);
          }
          apply(false);
        }))
        .catch(() => {})
        .then(() => { checking = false; });
    }
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) return;
      // Shown again with an update already found: a safe moment to reload.
      if (found) apply(true); else check();
    });
    if (document.readyState === "complete") check();
    else window.addEventListener("load", check);
  }
