// Two bugs Paul hit on his iPhone in the home-screen app, in a real headless
// Chromium emulating one (tools/mobile_browser.js; the fake DOM cannot scroll):
//
//   1. After opening a puzzle and coming back to Puzzles, a scroll moved the
//      page behind the list instead of the list. The panel kept its old scroll
//      (already at its end), the puzzle underneath was still scrolled, and a
//      drag that ran off the panel's end chained into the window.
//   2. Touch-scrolling the list lit up the rows: the system tap-highlight on
//      every row, and a :hover tint that sticks to touch.
//
//     node tests/test_phone_scroll.js
"use strict";
const { withPhone } = require("../tools/mobile_browser.js");
const { noted: assert, fails } = require("./_check.js");

(async () => {
  const ran = await withPhone(async ({ goto, ev, until, sleep, swipe, send }) => {
    await goto("/");
    const tab = (k) => ev(`document.querySelector('.tabbar a[data-tab=${k}]').click()`).then(() => sleep(800));
    const num = (js) => ev(js);
    const panelTop = () => num("document.getElementById('picker-panel').scrollTop");

    // ---- 2. touching the list highlights nothing
    await tab("puzzles");
    assert(await until("document.querySelectorAll('#picker-list button').length > 5"), "the list draws its rows");
    const row = await ev(`(() => {
      const b = document.querySelector('#picker-list button'), c = getComputedStyle(b);
      return { tap: c.webkitTapHighlightColor, us: c.webkitUserSelect || c.userSelect, n: document.querySelectorAll('#picker-list li').length };
    })()`);
    assert(row.n > 5, "the picker lists puzzles: " + row.n);
    assert(/, 0\)$|transparent/.test(row.tap), "a picker row paints no system tap-highlight: " + row.tap);
    assert(row.us === "none", "a drag over picker rows selects no text: " + row.us);
    // No :hover rule may reach a picker row (or a clue / archive row) on a
    // screen that cannot hover: every one belongs inside @media (hover: hover).
    const loose = await ev(`(() => {
      const out = [];
      for (const sh of document.styleSheets) for (const r of sh.cssRules) {
        if (r.type === 1 && /(#picker-list|\\.clue-list|\\.s-index)[^,{]*:hover/.test(r.selectorText)) out.push(r.selectorText);
      }
      return out;
    })()`);
    assert(loose.length === 0, "hover tint outside @media (hover: hover) sticks to touch: " + loose.join(" | "));

    // ---- 1. back to the list after a puzzle: the list scrolls, the page does not
    await swipe(200, 700, 100);                  // scroll the list to its end
    assert(await panelTop() > 0, "swiping the list moves the list: " + await panelTop());
    assert(await num("scrollY") === 0, "...and not the page behind it: " + await num("scrollY"));
    await ev("document.querySelector('#picker-list button').click()");
    // The puzzle is open: the list is gone and the page is longer than the screen.
    await until("document.getElementById('picker-panel').classList.contains('hidden') && document.documentElement.scrollHeight > innerHeight + 200");
    await sleep(500);
    await swipe(200, 700, 200);                  // read down it
    const scrolledPuzzle = await num("scrollY");
    assert(scrolledPuzzle > 0, "the puzzle page scrolls: " + scrolledPuzzle);
    // ---- 3. step 9: one clue on the phone. The selected clue sits flush on
    // top of the answer boxes (the hint panel) and, once the page scrolls past
    // it, stays at the top of the screen; the plain #clue-strip it replaced is gone.
    // Flush is where the row sits in the page, so it is measured unscrolled: the swipe above may
    // already have run past the panel's top, and there the row covers it.
    await ev("scrollTo(0, 0)"); await sleep(300);
    const flush = await ev(`(() => {
      const c = document.getElementById("hint-clue"), p = document.getElementById("hint-panel");
      return { strip: !!document.getElementById("clue-strip"), inCol: c.parentNode.classList.contains("left-col"),
               next: c.nextElementSibling && c.nextElementSibling.id, sticky: getComputedStyle(c).position,
               gap: p.getBoundingClientRect().top - c.getBoundingClientRect().bottom,
               shown: c.getClientRects().length > 0 };
    })()`);
    assert(!flush.strip, "the plain clue strip is gone");
    assert(flush.inCol, "at phone width the clue row is moved out of the hint panel into the column");
    assert(flush.next === "hint-panel", "at phone width the clue row sits right on top of the hint panel: " + flush.next);
    assert(flush.sticky === "sticky", "the clue row is sticky: " + flush.sticky);
    assert(!flush.shown || Math.abs(flush.gap) <= 1, "the clue row is flush on the answer boxes: gap " + flush.gap);
    // A sticky row stays while its column has room for it under the screen's top: how far past the
    // panel's top that is depends on the panel's height, so on the puzzle that is open. Measured,
    // scrolled and read in one turn of the page: the panel's height moves as its hints arrive, and a
    // room measured before that put the scroll past the column's end on a busy machine.
    const stuck = await ev(`(() => {
      const c = document.getElementById("hint-clue"), p = document.getElementById("hint-panel");
      const room = p.offsetHeight - c.offsetHeight;
      scrollTo({ top: p.getBoundingClientRect().top + scrollY + Math.min(60, room - 5), behavior: "instant" });
      const r = c.getBoundingClientRect();
      return { room, top: r.top, shown: r.height > 0 };
    })()`);
    assert(stuck.room > 10, "the hint panel is taller than the clue row: by " + stuck.room);
    assert(!stuck.shown || Math.abs(stuck.top) <= 1, "scrolled past it, the clue row is at the top of the screen: " + stuck.top + ", room " + stuck.room);
    await tab("puzzles");
    assert(await panelTop() === 0, "the list opens at its top, not where it was left: " + await panelTop());
    const before = await num("scrollY");
    await swipe(200, 700, 100);                  // a drag up that outruns the list
    await swipe(200, 700, 100);
    await swipe(200, 700, 100);
    assert(await num("scrollY") === before, "scrolling the list never moves the page behind it: " + before + " -> " + await num("scrollY"));
    assert(await panelTop() > 0, "the list is what moved: " + await panelTop());
    const lock = await ev("getComputedStyle(document.documentElement).overflow + ' ' + getComputedStyle(document.querySelector('#picker-panel')).overscrollBehaviorY");
    assert(lock === "hidden contain", "page locked and chaining stopped while a tab is up: " + lock);

    // The tabs still work and the lock lets go: Puzzle tab closes the panel and
    // the puzzle page scrolls again.
    await tab("puzzle");
    assert(await ev("document.getElementById('picker-panel').classList.contains('hidden')"), "the Puzzle tab closes the list");
    assert(await ev("getComputedStyle(document.documentElement).overflow") === "visible", "the page unlocks when the tab closes");
    await ev("scrollTo(0,0)");
    await swipe(200, 700, 200);
    assert(await num("scrollY") > 0, "the puzzle page scrolls again: " + await num("scrollY"));

    // An answer of 25 squares (Listener 3298) wraps inside the panel, and one that fits stays on its line. The strip
    // is built here, as patternHTML (web/app/guess.js) writes it, from an enumeration of our own: nothing of the open
    // puzzle's answer is in it. Borrowing its first word's span kept that word's margin under --w 0, and a newest
    // puzzle opening on a (5,3) answer wrapped 13 boxes that the page itself fits.
    const strip = (enumeration) => ev(`(() => {
      const box = '<button type="button" class="pat-box checked" data-i="0"></button>';
      const parts = ${JSON.stringify(enumeration)}.split(/([,’-])/);
      let html = "", n = 0, w = 0;
      for (let i = 0; i < parts.length; i += 2) {
        const sep = parts[i + 1];
        n += +parts[i];
        const brk = sep ? (sep === "," ? " brk-space" : " brk-tight") : "";
        html += '<span class="pat-word' + brk + '">' + box.repeat(+parts[i]) + "</span>";
        if (sep) { w++; if (sep !== ",") html += '<span class="pat-sep" aria-hidden="true">' + sep + "</span>"; }
      }
      const host = document.getElementById("hint-pattern");
      host.innerHTML = '<span class="pat-boxes" role="img" style="--n:' + n + ";--w:" + w + '">' + html + "</span>";
      const at = [...host.querySelectorAll(".pat-box")].map((b) => b.getBoundingClientRect());
      return { boxes: at.length, lines: new Set(at.map((r) => Math.round(r.top))).size,
               right: Math.max(...at.map((r) => r.right)),
               page: document.documentElement.scrollWidth, wide: document.documentElement.clientWidth };
    })()`);
    const long = await strip("25");
    assert(long.boxes === 25 && long.lines > 1 && long.right <= long.wide && long.page <= long.wide,
           "a 25-square answer wraps: " + JSON.stringify(long));
    for (const shape of ["13", "5,8", "5,3,5", "3-4,6", "6’7"]) {
      const fits = await strip(shape);
      assert(fits.boxes === 13 && fits.lines === 1 && fits.right <= fits.wide,
             `a 13-square (${shape}) is one line: ` + JSON.stringify(fits));
    }

    // ---- 4. a tablet: the row sits right above the hint panel, not above the
    // tall grid, and does not float: static, in flow, the head of the hint card.
    await send("Emulation.setDeviceMetricsOverride", { width: 820, height: 1180, deviceScaleFactor: 2, mobile: true });
    await goto("/");
    await ev("document.querySelector('#picker-list button') && document.querySelector('#picker-list button').click()");
    await until("document.getElementById('hint-clue').classList.contains('near-panel')");
    await sleep(500);
    const tab820 = await ev(`(() => {
      const c = document.getElementById("hint-clue");
      return { before: c.nextElementSibling && c.nextElementSibling.id, near: c.classList.contains("near-panel"),
               inCol: c.parentNode.classList.contains("left-col"), pos: getComputedStyle(c).position };
    })()`);
    assert(tab820.inCol && tab820.near, "at tablet width the clue row is in the column, marked near-panel");
    assert(tab820.before === "hint-panel", "at tablet width the clue row sits right before the hint panel: " + tab820.before);
    assert(tab820.pos === "static", "at tablet width the clue row does not float: " + tab820.pos);
  });
  if (ran === false) return;     // no Chromium here: said so, not failed
  if (fails.length) { fails.forEach((f) => console.error("FAIL:", f)); process.exit(1); }
  console.log("ok: phone scroll");
})().catch((e) => { fails.forEach((f) => console.error("FAIL:", f)); console.error(e); process.exit(1); });
