/* Google Analytics, built into site.js, which every page loads, so the site has one measurement id: a second copy of
   the snippet could keep a stale one unnoticed.
   The app also sends GA the milestones it sends to the sync Worker (sync/events.js), with hyphens turned into the
   underscores GA4 accepts. The Worker's counters are the copy that survives a blocker. Which clue, puzzle or answer
   is sent to neither.
   Nothing is sent, not even GA's own page_view, until reader.js says a person is reading (CTReader.when): only then
   is GA configured and gtag.js fetched. Without reader.js, GA stays off.
   Off in the site owner's own browsers: the app sets localStorage "ct-internal" when the sync server says the code
   is his (sync/saves.js). */
(function () {
  "use strict";
  if (!window.CTReader) return;
  var ID = "G-JX21DWG8J5";
  // Callers reach gtag only from inside CTReader.when, and this file registers with CTReader before any script that
  // counts, so the config below always goes first.
  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { window.dataLayer.push(arguments); };
  window.CTReader.when(function () {
    try { if (localStorage.getItem("ct-internal")) return; } catch (e) { /* counted */ }
    window.gtag("js", new Date());
    window.gtag("config", ID);
    var s = document.createElement("script");
    s.async = true;
    s.src = "https://www.googletagmanager.com/gtag/js?id=" + ID;
    document.head.appendChild(s);
  });
})();
