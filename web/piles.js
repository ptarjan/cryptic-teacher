/* /progress/: when each pile was last worked on. The page is built a few times a
   day, so the times come from a small file pushed every five minutes
   (tools/pile_track.py), named by #piles-age, and are read again as it moves.
   With no answer the page keeps what it was built with. */
(function () {
  "use strict";
  var age = document.getElementById("piles-age"), live = null;
  if (!age || !window.fetch) return;

  function ago(t) {
    var min = Math.max(Math.round((Date.now() / 1000 - t) / 60), 0);
    if (min < 1) return "just now";
    if (min < 60) return min + " min ago";
    if (min < 36 * 60) return Math.round(min / 60) + " h ago";
    return Math.round(min / 1440) + " days ago";
  }

  function clock(t) {
    var at = new Date(t * 1000), day = at.toDateString() === new Date().toDateString() ? "" : at.toLocaleDateString([], { day: "numeric", month: "short" }) + " ";
    return day + at.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function said(pile) {
    var out = [];
    if (pile.is === "wait") out.push("waits until " + clock(pile.until));
    if (pile.is === "turn") out.push("waits its turn");
    // When the last work on it finished a puzzle, that alone is said.
    if (pile.work && pile.work - (pile.done || 0) >= 60) out.push("worked on " + ago(pile.work));
    else if (!pile.done && pile.is === "dark") out.push("no record of the work yet");
    else if (!pile.done && pile.is === "idle") out.push("no work seen yet");
    if (pile.done) out.push("finished one " + ago(pile.done));
    if (pile.today > 1) out.push(pile.today.toLocaleString() + " in a day");
    return out.map(function (s) { return " \u00b7 " + s; }).join("");
  }

  function draw() {
    if (!live) return;
    var old = Date.now() / 1000 - live.at > 1800;
    age.textContent = old ? " The live times stopped " + ago(live.at) + "." : " Times are from " + ago(live.at) + ".";
    document.querySelectorAll(".live[data-pile]").forEach(function (el) {
      var at = el.getAttribute("data-pile").split("/"), pile = (live.piles[at[0]] || {})[at[1]];
      if (pile) el.textContent = said(pile);
    });
  }

  function read() {
    if (document.hidden) return;
    fetch(age.getAttribute("data-from")).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (got) { if (got && got.piles) { live = got; draw(); } }).catch(function () {});
  }

  read();
  setInterval(draw, 60000);
  setInterval(read, 300000);
})();
