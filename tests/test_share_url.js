/* Picking a puzzle points the address bar at it, from whatever the bar said
   before; and the picker's menus are still set when you come back to it.

     node tests/test_share_url.js

   The harness's replaceState is swapped for one that resolves each URL against
   the current bar, as a browser does, so what is asserted is the address a
   reload or a share would actually open — not the string app.js passed.

   1. everyPickLands: from the site root, pick a puzzle with a write-up page,
      then one without, then the first again. Each pick leaves the bar naming
      the puzzle just picked: /puzzles/<id>/ for one with a page, the site root
      with ?p=<id> for one without — never /puzzles/<a>/?p=<b>, which reloads
      as a.
   2. throttledStillOpens: replaceState throwing (Safari's rate limit) does not
      stop the puzzle opening. Mirror: the same pick with a working
      replaceState does move the bar, so the throw really was in the path.
   3. menusKept: a paper and difficulty chosen in the picker are still chosen
      after opening a puzzle and coming back, and after a reload; the search
      box is the one thing that starts empty.
   4. bareNumberNavigates: ?p=<bare number> of a puzzle no other paper numbers
      the same is a real navigation to that puzzle's own address, keeping &c=,
      with the tab flag that sends the write-up back into the app; a shared
      number goes to the newest. Mirror: ?p=<full id> opens with no navigation.
   5. numberEndsInApp: the write-up's own <head> script then sends that tab to the app, once: a link followed to
      the write-up later shows it.
   6. anyLabel: a clue labelled "#" keeps its label in the address, with a write-up page or without; "3D" is as it was. */
"use strict";
const { execFileSync } = require("child_process");
const { boot, ROOT } = require("../tools/fake_dom.js");

const { plain: check, fails } = require("./_check.js");
const { scriptBody } = require("../tools/strip_html.js");

const HOME = "https://cryptic.paultarjan.com/";

function start(storage) {
  const d = boot({ storage });
  const h = global.window.history;
  const state = { bar: HOME, throws: false };
  h.replaceState = (_s, _t, url) => {
    if (state.throws) throw new Error("SecurityError: Attempt to use history.replaceState() more than 100 times per 10 seconds");
    state.bar = new URL(String(url), state.bar).href;
  };
  const reg = d.registry;
  // Opens the picker, searches for the puzzle's number and paper, and presses
  // the row that opens it — told apart by the tab flag pointUrlAtPuzzle sets.
  //
  // The number alone is not enough. A digits term matches every number that
  // STARTS with it, the picker lists annotated hits first, and it draws only
  // PICKER_CHUNK rows until the solver scrolls: "281" matches some 350
  // puzzles, about 290 of them annotated, so genius-281 (not annotated) was
  // never among the rows drawn and no amount of pressing them could open it.
  // The series key is in every row's haystack, so "<number> <series>" narrows
  // to the one paper; and the list is scrolled to its end (intersect() tells
  // the picker's observer its last row is on screen) so a row past the first
  // chunk is still there to press.
  //
  // Opening the picker clears its search box, so after a wrong row the search
  // is made afresh and row i of that search is the one pressed.
  const pick = (p) => {
    const search = () => {
      reg["btn-picker"].onclick();
      reg["picker-search"].value = `${p.number} ${p.series || "cryptic"}`;
      reg["picker-search"].listeners.input.forEach((f) => f());
      const list = reg["picker-list"];
      for (let n = -1; n !== list.children.length;) {
        n = list.children.length;
        if (n) global.intersect(list.children[n - 1]);
      }
      return list.children.slice();
    };
    const key = `ct:app:${p.id}`;
    global.sessionStorage.removeItem(key);
    let rows = search();
    for (let i = 0; i < rows.length; i++) {
      const btn = rows[i] && rows[i].children[0];
      if (!btn || !btn.onclick) continue;
      const n = rows.length;
      btn.onclick({ target: {} });
      if (global.sessionStorage.getItem(key)) return true;
      rows = search();
      if (rows.length !== n) break;
    }
    return false;
  };
  return { d, reg, state, pick };
}

const where = (bar) => {
  const u = new URL(bar);
  const page = u.pathname.match(/^\/puzzles\/([^/]+)\/$/);
  return page ? page[1] : (u.pathname === "/" ? u.searchParams.get("p") : null);
};

{
  const { state, pick } = start();
  const all = global.window.CRYPTIC_INDEX.puzzles;
  const withPage = all.find((p) => p.hasSolutions && p.annotated);
  const noPage = all.find((p) => !p.hasSolutions);
  if (!withPage || !noPage) {
    check(false, "the index should hold a puzzle with a page and one without");
  } else {
    for (const p of [withPage, noPage, withPage, noPage]) {
      if (!check(pick(p), `the picker opens ${p.id}`)) continue;
      check(where(state.bar) === p.id,
        `after picking ${p.id} the bar names it (bar: ${state.bar})`);
    }
    check(new URL(state.bar).pathname === "/",
      `a puzzle with no page is addressed from the site root, not from the last page (bar: ${state.bar})`);

    // 2. A throwing replaceState must not take the open down with it.
    // The app's warning about it is expected here: caught, not left among the log's passing lines.
    state.throws = true;
    const before = state.bar;
    const warn = console.warn, warned = [];
    console.warn = (...a) => warned.push(a.join(" "));
    let opened;
    try { opened = pick(withPage); } finally { console.warn = warn; }
    check(opened, `with replaceState throwing, ${withPage.id} still opens`);
    check(state.bar === before, "and the bar is left as it was");
    check(warned.some((w) => w.startsWith("address bar not updated")), "and it warns that the address bar was not updated");
    state.throws = false;
    check(pick(noPage) && where(state.bar) === noPage.id,
      `mirror: with replaceState working the same pick moves the bar to ${noPage.id}`);
  }
}

// 3. The menus survive opening a puzzle, and a reload.
{
  const { d, reg, pick } = start();
  reg["btn-picker"].onclick();
  const values = (id) => [...reg[id].innerHTML.matchAll(/<option value="([^"]+)"/g)].map((m) => m[1]);
  const paper = values("picker-paper")[0];
  const band = values("picker-band")[0];
  if (check(paper && band, "both menus offer something to choose")) {
    reg["picker-paper"].value = paper;
    reg["picker-paper"].listeners.change.forEach((f) => f());
    reg["picker-band"].value = band;
    reg["picker-band"].listeners.change.forEach((f) => f());
    const some = global.window.CRYPTIC_INDEX.puzzles.find((p) => p.annotated);
    pick(some);
    reg["btn-picker"].onclick();
    check(reg["picker-paper"].value === paper && reg["picker-band"].value === band,
      `back in the picker after opening ${some.id}, the menus still say ${paper} / ${band}`);
    check(reg["picker-search"].value === "", "the search box starts empty");

    const again = start(Object.assign({}, d.storage)).reg;
    again["btn-picker"].onclick();
    check(again["picker-paper"].value === paper && again["picker-band"].value === band,
      "after a reload the menus still say what they were set to");
    // Mirror: setting them back to "all" is remembered too.
    again["picker-paper"].value = "";
    again["picker-paper"].listeners.change.forEach((f) => f());
    again["btn-picker"].onclick(); again["btn-picker"].onclick();
    check(again["picker-paper"].value === "", "choosing the all-papers option is remembered as all");
  }
}

// 4. A bare number navigates to its puzzle's own address.
{
  const all = global.window.CRYPTIC_INDEX.puzzles;
  const count = {};
  all.forEach((p) => { count[p.number] = (count[p.number] || 0) + 1; });
  const unique = all.find((p) => p.hasSolutions && count[p.number] === 1);
  const shared = all.find((p) => count[p.number] > 1);
  const bootOn = (query) => {
    const d = boot({ query });
    return { replaced: global.location.replaced, session: global.sessionStorage, d };
  };
  if (check(unique && shared, "the index holds a unique and a shared number")) {
    const u = bootOn(`?p=${unique.number}&c=3D`);
    check(u.replaced && new URL(u.replaced).pathname === `/puzzles/${unique.id}/`
      && new URL(u.replaced).searchParams.get("c") === "3D",
      `?p=${unique.number}&c=3D navigates to /puzzles/${unique.id}/?c=3D (got ${u.replaced})`);
    check(u.session.getItem(`ct:app:${unique.id}`) === "1",
      "with the flag that sends the write-up back into the app");
    const head = scriptBody(execFileSync("python3", ["-c",
      "import sys; sys.path.insert(0, 'tools'); import page_puzzle; print(page_puzzle.app_return(sys.argv[1]))", unique.id],
      { cwd: ROOT, encoding: "utf8" }));
    // A browser calls the navigation location.replace makes "navigate", as it does a followed link.
    const land = (session) => {
      let to = null;
      new Function("sessionStorage", "location", "performance", head)(session,
        { search: "?c=3D", replace: (url) => { to = url; } }, { getEntriesByType: () => [{ type: "navigate" }] });
      return to;
    };
    const first = land(u.session), later = land(u.session);
    check(first === `../../?p=${unique.id}&c=3D`, `the write-up it lands on goes on to the app (went to ${first})`);
    check(later === null, `and only that once: a followed link shows the write-up (went to ${later})`);
    const newest = all.find((p) => p.number === shared.number);
    const s = bootOn(`?p=${shared.number}`);
    check(s.replaced && s.replaced.includes(encodeURIComponent(newest.id)),
      `?p=${shared.number}, shared, navigates to the newest, ${newest.id} (got ${s.replaced})`);
    const f = bootOn(`?p=${unique.id}`);
    check(!f.replaced, `mirror: ?p=${unique.id} opens in place (navigated to ${f.replaced})`);
  }
}

// 6. A clue's label survives the address, whatever sign it is.
{
  const { shareUrl } = boot({ expose: ["shareUrl"] }).app;
  const id = global.window.CRYPTIC_INDEX.puzzles.find((p) => p.hasSolutions && !p.unlisted).id;
  for (const p of [id, "no-such-puzzle"]) for (const ref of ["#", "&", "3D"]) {
    const url = new URL(shareUrl(p, ref), HOME);
    check(url.searchParams.get("c") === ref && !url.hash, `${p}'s clue ${ref} is in its address (got ${url})`);
  }
  check(shareUrl(id, "3D").endsWith("c=3D"), "a plain label is written plainly");
}

if (fails.length) { console.log(`${fails.length} failure(s)`); process.exit(1); }
console.log("all share-url checks passed");
