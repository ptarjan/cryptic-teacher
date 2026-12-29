/* The clue a search visitor came for, on a /puzzles/<id>/ answers page (tools/page_puzzle.py, puzzle_page).
   Most visitors from a search engine typed one clue. Google may send them with a text fragment (#:~:text=<the clue>):
   the browser scrolls to those words before any script runs and strips the fragment from location, so the only trace
   is the scroll position. The other way in is a per-clue anchor such as #12-across: every clue is an
   <article id="<number>-<direction>">. Either way the clue is marked, and its row's "Try with hints" fills in
   (site.css).
   Most search clicks carry no fragment, and the referrer is only the engine's origin, so the words searched for never
   reach the page. Those visitors get a small "find your clue" box at the top, which marks the clue they type a few
   words of (or "5 down"). A visitor from our own pages, or one who reloaded or scrolled first, does not get it.
   A visitor from outside who has never opened the solver also gets links to the lesson and to easier puzzles.
   iOS Safari can apply the fragment scroll after load, so the check runs again on any scroll the reader did not make in
   the first few seconds. A missing referrer still counts as a search visit: in-app browsers and some privacy settings
   send none.
   Two events, both on sync/events.js's list: "clue-landed" when a clue was marked, "clue-hint" when any row's Try with
   hints was followed. They go to GA and the sync Worker as the app's beacon() does, once reader.js says a person is
   reading, and never from the site owner's own browsers (localStorage ct-internal). */
(function () {
  "use strict";
  var script = document.currentScript;
  var pid = script && script.getAttribute("data-p");
  if (!pid || !window.addEventListener) return;
  // The same address as SYNC_ENDPOINT in web/app/count.js; tests/test_clue_landing.js holds the two together.
  var SYNC_ENDPOINT = "https://cryptic-teacher-sync.curly-unit-b9e0.workers.dev";
  var SEARCH = /(^|\.)(google|bing|duckduckgo|ecosia|yahoo|qwant|startpage|brave|yandex|baidu|kagi)\.[a-z.]+$/;

  function beacon(name) {
    if (window.CTReader) window.CTReader.when(function () { send(name); });
  }
  function send(name) {
    try { if (localStorage.getItem("ct-internal")) return; } catch (e) { /* counted */ }
    // transport_type beacon: the click that sends this leaves the page at once, which cancels gtag's default transport.
    try { if (window.gtag) window.gtag("event", name.replace(/-/g, "_"), { transport_type: "beacon" }); } catch (e) { /* never worth throwing */ }
    try {
      if (navigator.sendBeacon)
        navigator.sendBeacon(SYNC_ENDPOINT + "/e", new Blob([name], { type: "text/plain" }));
    } catch (e) { /* never worth throwing */ }
  }

  // Every row's Try with hints (clue_html in tools/page_puzzle.py), the landed clue's too.
  if (document.addEventListener) document.addEventListener("click", function (ev) {
    var t = ev.target, a = t && t.closest && t.closest(".s-list h3 + p > a");
    if (a) beacon("clue-hint");
  });

  function clues() {
    return Array.prototype.slice.call(document.querySelectorAll(".s-list article[id]"));
  }

  // Not a reload or back/forward: those restore a scroll the reader made.
  function freshNavigation() {
    try {
      var n = performance.getEntriesByType("navigation")[0];
      return !n || n.type === "navigate";
    } catch (e) { return true; }
  }

  function fromSearch() {
    try { return SEARCH.test(new URL(document.referrer).hostname); } catch (e) { return false; }
  }

  // The clue the browser scrolled a text fragment to: it centres the matched words in the viewport.
  function scrolledTo() {
    if (!(window.scrollY > 0)) return null;
    var mid = window.innerHeight / 2, best = null, dist = Infinity;
    clues().forEach(function (a) {
      var r = a.getBoundingClientRect();
      var d = r.top <= mid && r.bottom >= mid ? 0 : Math.min(Math.abs(r.top - mid), Math.abs(r.bottom - mid));
      if (d < dist) { dist = d; best = a; }
    });
    return dist <= mid ? best : null;
  }

  function byHash() {
    var id = "";
    try { id = decodeURIComponent(location.hash.slice(1)); } catch (e) { return null; }
    if (!/^\d+-(across|down)$/.test(id)) return null;
    var a = document.getElementById(id);
    return a && a.tagName === "ARTICLE" ? a : null;
  }

  function mark(a, how) {
    if (!a || a.getAttribute("data-landed")) return;
    a.setAttribute("data-landed", how);
    a.className = (a.className ? a.className + " " : "") + "s-landed";
    beacon("clue-landed");
  }

  var touched = false;
  ["wheel", "touchstart", "keydown", "mousedown"].forEach(function (t) {
    window.addEventListener(t, function () { touched = true; }, { once: true, passive: true });
  });

  // From another site, or with no referrer.
  function fromOutside() {
    if (!document.referrer) return true;
    try { return new URL(document.referrer).host !== location.host; } catch (e) { return true; }
  }

  var landed = false;
  function check() {
    if (landed) return;
    var a = byHash();
    if (a) { landed = true; return mark(a, "hash"); }
    if (touched || !freshNavigation() || !(fromSearch() || !document.referrer)) return;
    a = scrolledTo();
    if (a) { landed = true; mark(a, "fragment"); }
  }

  function norm(t) { return (" " + t.toLowerCase().replace(/[^a-z0-9]+/g, " ") + " "); }

  // The clues containing the most of the words typed, if at least half; "5 down", "5d" or "5" go straight to that
  // number.
  function matches(q) {
    var all = clues(), n = /^\s*(\d+)\s*([ad])?/i.exec(q);
    if (n && /^\s*\d+\s*(a|d|across|down)?\s*$/i.test(q))
      return all.filter(function (a) {
        return a.id.split("-")[0] === n[1] && (!n[2] || a.id.split("-")[1][0] === n[2].toLowerCase());
      });
    var words = norm(q).trim().split(" ").filter(Boolean);
    if (!words.length) return [];
    var scored = all.map(function (a) {
      var c = a.querySelector("h3"), t = norm(c ? c.textContent : "");
      return { a: a, n: words.filter(function (w) { return t.indexOf(w) >= 0; }).length };
    });
    var top = Math.max.apply(null, scored.map(function (s) { return s.n; }));
    if (top < Math.max(1, Math.ceil(words.length / 2))) return [];
    return scored.filter(function (s) { return s.n === top; }).map(function (s) { return s.a; });
  }

  // The fallback for a search visit with no fragment: ask which clue was searched for.
  function offerFind() {
    if (landed || document.querySelector(".s-find") || !freshNavigation() || !fromOutside() ||
        !(fromSearch() || !document.referrer) || window.scrollY > 0 || !clues().length) return;
    // Under the page's main button, which is what the page is for.
    var anchor = document.querySelector(".s-cta") || document.querySelector(".s-facts") || document.querySelector("main h1");
    if (!anchor) return;
    var form = document.createElement("form");
    form.className = "s-find";
    form.setAttribute("role", "search");
    var label = document.createElement("label");
    label.textContent = "Looking for one clue? ";
    var input = document.createElement("input");
    input.type = "search";
    input.placeholder = "a few words of it, or 5 down";
    input.setAttribute("enterkeyhint", "search");
    label.appendChild(input);
    var go = document.createElement("button");
    go.type = "submit";
    go.textContent = "Find";
    var said = document.createElement("span");
    said.className = "s-find-said";
    said.setAttribute("aria-live", "polite");
    form.appendChild(label);
    form.appendChild(go);
    form.appendChild(said);
    var last = "", at = 0;
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var q = input.value, found = matches(q);
      if (!found.length) { said.textContent = " No clue here with those words."; return; }
      at = q === last ? (at + 1) % found.length : 0;
      last = q;
      said.textContent = found.length > 1 ? " " + (at + 1) + " of " + found.length + " (Find again for the next)" : "";
      var a = found[at];
      clues().forEach(function (c) {
        if (c !== a && c.getAttribute("data-landed") === "find") {
          c.removeAttribute("data-landed");
          c.className = c.className.replace(/\s*\bs-landed\b/, "");
        }
      });
      mark(a, "find");
      landed = true;
      input.blur();
      a.scrollIntoView({ block: "start", behavior: "smooth" });
    });
    anchor.parentNode.insertBefore(form, anchor.nextSibling);
  }

  // Someone from outside who has never opened the solver: what to do if this puzzle is too hard, or cryptics are new.
  // Not once the reader has scrolled, which adding a line above would move.
  function welcome() {
    var cta = document.querySelector(".s-cta");
    try { if (localStorage.getItem("ct:seen")) return; } catch (e) { /* no storage: a first visit */ }
    if (!cta || !fromOutside() || window.scrollY > 0) return;
    var p = document.createElement("p");
    p.className = "s-new";
    [["learn/", "New to cryptics? See how clues work"], ["difficulty/gentle/", "Easier puzzles"]].forEach(function (l, i) {
      var a = document.createElement("a");
      a.href = new URL(l[0], script.src).href;
      a.textContent = l[1];
      if (i) p.appendChild(document.createTextNode(" \u00b7 "));
      p.appendChild(a);
    });
    cta.parentNode.insertBefore(p, cta.nextSibling);
  }

  // The fragment scroll happens as the document finishes loading (later on iOS Safari): look once it has had its
  // frame, then on any scroll the reader did not make during the next few seconds.
  function start() {
    setTimeout(function () {
      check();
      offerFind();
      welcome();
      var t = null, stop = Date.now() + 4000;
      function onScroll() {
        if (landed || touched || Date.now() > stop) return window.removeEventListener("scroll", onScroll);
        clearTimeout(t);
        t = setTimeout(check, 150);
      }
      window.addEventListener("scroll", onScroll, { passive: true });
    }, 150);
  }
  if (document.readyState === "complete") start();
  else window.addEventListener("load", start);
  window.addEventListener("hashchange", function () { mark(byHash(), "hash"); });
})();
