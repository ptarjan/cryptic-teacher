/* What a badge means, said when it is tapped: a phone shows no title on hover.
   A rating badge inside a puzzle's row goes to the page that explains it, because a row is one link and can hold no
   other. Any other badge with a title shows that sentence under it until the next tap, scroll or Escape. The app's
   picker rows send their rating badges on themselves (web/app/picker.js). Tested by tests/test_tips.js. */
(function () {
  "use strict";
  var doc = document, script = doc.currentScript;
  var root = "/", tip = null;
  try { root = new URL("./", script.src).pathname; } catch (e) { /* stays "/" */ }

  function close() {
    if (tip && tip.parentNode) tip.parentNode.removeChild(tip);
    tip = null;
  }
  // The page of a rating badge in a row, or "".
  function pageOf(badge) {
    if (!badge.closest("a")) return "";
    var c = badge.classList, word = badge.textContent.trim().toLowerCase();
    if (c.contains("unrated")) return root + "difficulty/#unrated";
    if (c.contains("diff")) return root + "difficulty/" + encodeURIComponent(word) + "/";
    if (c.contains("joy")) return root + "enjoyment/" + encodeURIComponent(word) + "/";
    return "";
  }
  function show(badge) {
    tip = doc.createElement("div");
    tip.className = "badge-tip";
    tip.setAttribute("role", "status");
    tip.textContent = badge.title;
    doc.body.appendChild(tip);
    var at = badge.getBoundingClientRect(), edge = doc.documentElement.clientWidth - tip.offsetWidth - 12;
    var below = at.bottom + 6, above = at.top - tip.offsetHeight - 6;
    tip.style.left = Math.max(12, Math.min(at.left, edge)) + "px";
    tip.style.top = (below + tip.offsetHeight > window.innerHeight && above > 0 ? above : below) + "px";
  }

  doc.addEventListener("click", function (ev) {
    var said = tip && tip.textContent;
    close();
    var badge = ev.target && ev.target.closest && ev.target.closest(".badge");
    // A badge that is itself a link or a button already does something.
    if (!badge || /^(A|BUTTON)$/.test(badge.tagName) || badge.classList.contains("series")) return;
    if (badge.closest("#picker-list") && /\b(diff|joy|unrated)\b/.test(badge.className)) return;
    var page = pageOf(badge);
    if (!page && !badge.title) return;
    ev.preventDefault();
    ev.stopPropagation();
    if (page) location.href = page;
    else if (said !== badge.title) show(badge);
  }, true);
  doc.addEventListener("keydown", function (ev) { if (ev.key === "Escape") close(); });
  window.addEventListener("scroll", close, { passive: true, capture: true });
})();
