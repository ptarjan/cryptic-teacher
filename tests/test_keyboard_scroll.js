/* Paul 10-30: "Dropping the keyboard all the time might be wrong. Sometimes I'm
   slightly adjusting around the clue solve section." A small scroll keeps the
   soft keyboard up; a real scroll still puts it away.

     node tests/test_keyboard_scroll.js */
"use strict";
const { page } = require("./_page.js");
const { plain: check, fails } = require("./_check.js");
page();
const win = Object.assign(global.window, { innerHeight: 1000, visualViewport: { addEventListener() {} } });
const onScroll = [];
global.document.addEventListener = (type, fn) => { if (type === "scroll") onScroll.push(fn); };

(async () => {
  const { movePage } = await import("../web/app/typing.js");
  const scrollTo = (y) => { win.pageYOffset = y; onScroll.forEach((f) => f()); };
  let timers = [];
  global.setTimeout = (fn) => timers.push(fn);
  global.clearTimeout = () => {};

  // The page at its top with the answer input focused; `up`: the keyboard shows.
  function focused(up = true, touch = 5) {
    const el = { id: "kbd", blurred: false, blur() { this.blurred = true; } };
    global.document.activeElement = null;
    win.visualViewport.height = 600;
    global.navigator.maxTouchPoints = 5;
    scrollTo(0);   // with nothing focused, which forgets where the last run began
    win.visualViewport.height = up ? 600 : 1000;
    global.navigator.maxTouchPoints = touch;
    global.document.activeElement = el;
    scrollTo(0);
    return el;
  }
  function run(places, up, touch) {
    const el = focused(up, touch);
    places.forEach(scrollTo);
    return el.blurred;
  }
  check(!run([10, 30, 60, 90]), "a small adjustment (90px in ticks) keeps the keyboard");
  check(!run([40, 0, 50]), "a bounce keeps the keyboard");
  check(run([50, 100, 150, 200]), "a real scroll (200px) still drops the keyboard");
  // A touchscreen laptop has touch points but no soft keyboard: the wheel must not blur.
  check(!run([50, 100, 150, 200], false), "touch points but no keyboard up (touchscreen laptop): a real scroll keeps focus");
  check(!run([50, 100, 150, 200], true, 0), "no touch screen at all: a real scroll keeps focus");

  // movePage: every app-initiated scroll is marked as the app's own, honours
  // reduced motion, and the guard ends on scrollend where the browser has it.
  function move(reduced, hasScrollend) {
    const el = focused(), calls = [], ends = [];
    timers = [];
    win.matchMedia = () => ({ matches: reduced });
    win.addEventListener = (type, fn) => { if (type === "scrollend") ends.push(fn); };
    if (hasScrollend) win.onscrollend = null;
    movePage({ scrollIntoView: (o) => calls.push(o) }, { block: "center" });
    scrollTo(500);
    return { el, calls, ends };
  }
  let m = move(false, false);
  check(m.calls[0].behavior === "smooth" && m.calls[0].block === "center", "movePage scrolls smoothly");
  check(!m.el.blurred, "an app scroll never drops the keyboard");
  check(m.ends.length === 0 && timers.length === 1, "no scrollend listener where the browser lacks it (the timer is the guard)");
  timers[0]();
  scrollTo(900);
  check(m.el.blurred, "after the timer a real scroll drops the keyboard again");
  m = move(true, true);
  check(m.calls[0].behavior === "auto", "reduced motion gets an instant jump");
  check(m.ends.length === 1 && !m.el.blurred, "scrollend ends the guard where it exists");
  m.ends[0]();
  scrollTo(900);
  check(m.el.blurred, "after scrollend a real scroll drops the keyboard again");
  process.exit(fails.length ? 1 : 0);
})();
