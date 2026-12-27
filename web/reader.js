/* Is a person reading this page? The one gate every count on the site waits on.
   GA (analytics.js), the KV counters the app sends to the sync Worker, and the answers-page beacons in landing.js all
   go through CTReader.when(fn). Nothing reports before it passes.
   What a page has to show, none of it identifying anyone:
   1. No automation tell: navigator.webdriver, a user agent that names itself, or an empty navigator.languages. A page
      with any of them never passes.
   2. The reader's attention: the page is visible AND the document has focus. A headless browser's page normally has
      no focus unless its driver emulates it.
   3. One of two things while attentive:
      - a trusted gesture (pointerdown, keydown, touchstart, wheel). Input injected through the devtools protocol is
        trusted too, so the gesture alone is not enough and must land on a focused page. Focus is checked again after
        the gesture's default action has run, because a click is what focuses the page;
      - or DWELL_MS of continuous attention, for someone who reads without touching anything. Losing focus or
        visibility restarts the clock.
   A driver that emulates focus and sends input gets through; that is accepted.
   Loaded by every page as the start of site.js, ahead of analytics.js. The file served must not have a name a blocker
   drops, because the KV counters are meant to survive one. Without CTReader every caller counts nothing. */
(function () {
  "use strict";
  var DWELL_MS = 3000;
  var GESTURES = ["pointerdown", "keydown", "touchstart", "wheel"];
  var AUTOMATION_UA = /bot|crawl|spider|slurp|headless|phantom|lighthouse|puppeteer|playwright|selenium|python|curl|wget|httpclient|facebookexternalhit|preview|monitor/i;

  function automated() {
    try {
      return !!(navigator.webdriver || AUTOMATION_UA.test(navigator.userAgent || "") ||
                (navigator.languages && navigator.languages.length === 0));
    } catch (e) { return true; }
  }

  function attentive() {
    try { return document.visibilityState === "visible" && document.hasFocus(); }
    catch (e) { return false; }
  }

  var passed = false;
  var waiting = [];
  var dwell = null;
  var gone = automated();

  function run(fn) { try { fn(); } catch (e) { /* a count is never worth an exception */ } }

  function pass() {
    if (passed || gone) return;
    passed = true;
    stopDwell();
    GESTURES.forEach(function (t) { window.removeEventListener(t, onGesture, true); });
    window.removeEventListener("focus", watch);
    window.removeEventListener("blur", watch);
    document.removeEventListener("visibilitychange", watch);
    waiting.splice(0).forEach(run);
  }

  function stopDwell() { if (dwell) { clearTimeout(dwell); dwell = null; } }

  function watch() {
    if (!attentive()) { stopDwell(); return; }
    if (dwell) return;
    dwell = setTimeout(function () {
      dwell = null;
      if (attentive()) pass(); else watch();
    }, DWELL_MS);
  }

  function onGesture(e) {
    if (passed || !e || e.isTrusted !== true) return;
    if (attentive()) { pass(); return; }
    setTimeout(function () { if (attentive()) pass(); }, 0);
  }

  if (!gone) {
    GESTURES.forEach(function (t) { window.addEventListener(t, onGesture, true); });
    window.addEventListener("focus", watch);
    window.addEventListener("blur", watch);
    document.addEventListener("visibilitychange", watch);
    watch();
  }

  window.CTReader = {
    // fn runs once, as soon as the page is known to have a reader (at once if it already has), or never.
    when: function (fn) {
      if (gone) return;
      if (passed) run(fn); else waiting.push(fn);
    },
    passed: function () { return passed; },
  };
})();
