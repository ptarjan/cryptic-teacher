/* Which of its two pages the main address is, the home page or the solver: the script in index.html's <head> that
   decides before the first paint (#ct-front).

     node tests/test_home_page.js

   A new visitor at the bare address gets the home page; someone with a saved grid or a sync code gets their puzzle;
   a link that names something to open gets it, for anyone; #home is the home page, for anyone. Crossing between the
   two without a page load (a tap on the title, Back) reloads. The home page starts no solver, and every way to it is
   the one address. The puzzle it hands a newcomer is tests/test_home_start.py's. */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { plain: check, fails } = require("./_check.js");

const ROOT = path.join(__dirname, "..");
const HOME = "https://cryptic.paultarjan.com/#home";
const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const script = (id) => new RegExp(`<script id="${id}"[^>]*>([\\s\\S]*?)</script>`).exec(html)[1];

// The head script on a page at `address`, in a browser holding `saved` (null: one that refuses storage).
function open(address, saved = {}) {
  const url = new URL(address, "https://cryptic.paultarjan.com/");
  const classes = new Set(), listeners = {};
  let reloads = 0;
  const location = { hash: url.hash, search: url.search, reload() { reloads++; } };
  const ctx = {
    location, history: { scrollRestoration: "auto" }, navigator: {}, setTimeout() {},
    document: { documentElement: { classList: { add: (...c) => c.forEach((x) => classes.add(x)), remove: (c) => classes.delete(c) } } },
    addEventListener: (type, f) => { listeners[type] = f; },
  };
  Object.defineProperty(ctx, "localStorage", { get() {
    if (!saved) throw new Error("storage refused");
    const keys = Object.keys(saved);
    return { length: keys.length, key: (i) => keys[i] };
  } });
  ctx.window = ctx;
  vm.runInNewContext(script("ct-front"), ctx);
  return { ctx, classes, home: ctx.ctHome, reloads: () => reloads,
    goTo(hash) { location.hash = hash; listeners.hashchange(); } };
}

const SOLVER = { "ct:cryptic-30201": "{}", "ct:last": '"cryptic-30201"' };

// A new visitor.
const first = open("/");
check(first.home && !first.classes.has("ct-solve") && !first.classes.has("ct-boot"), "a new visitor at / gets the home page");
check(!first.classes.has("ct-regular"), "with no puzzle to go back to");
check(first.ctx.history.scrollRestoration === "auto", "and Back returns them to where they were on it");
check(open("/?utm_source=x&gclid=1").home, "a campaign tag on the address changes nothing");
check(open("/", null).home, "a browser that refuses storage gets the home page");
check(open("/", { "ct:last": '"cyclops-840"', "ct:nux": "1", "ct:seen": "{}" }).home,
  "someone who only looked at a puzzle gets the home page");

// A returning solver.
const back = open("/", SOLVER);
check(!back.home && back.classes.has("ct-solve") && back.classes.has("ct-boot"), "a returning solver at / goes straight to the solver");
check(!open("/", { "ct:30089": "{}" }).home, "so does one whose saves have the old bare numbers");
check(!open("/", { "ct:sync": '"ABCD2345"' }).home, "and one who has only a sync code on this device");

// A link that names something, for anyone.
for (const saved of [{}, SOLVER])
  for (const to of ["/?p=cryptic-30201", "/?p=cryptic-30201&c=5A", "/?sync=ABCD2345", "/?src=push", "/#picker", "/#stats"])
    check(!open(to, saved).home, `${to} opens the solver for ${saved === SOLVER ? "a returning solver" : "a new visitor"}`);

// #home, for anyone.
const chosen = open("/#home", SOLVER);
check(chosen.home && chosen.classes.has("ct-regular"), "#home is the home page for a returning solver, with the way back to their puzzle");
check(open("/#home").home && open("/?p=cryptic-30201#home", SOLVER).home, "and for a new visitor, and over a puzzle's address");

// Crossing without a page load.
back.goTo("#home");
check(back.reloads() === 1, "the title tapped at a returning solver's / loads the home page");
chosen.goTo("");
check(chosen.reloads() === 1, "and Back from it loads their puzzle");
first.goTo("#picker");
check(first.reloads() === 1, "the app's Library tab on the home page loads the solver");
const solving = open("/?p=cryptic-30201");
solving.goTo("#picker");
solving.goTo("");
check(solving.reloads() === 0, "the solver's own panels reload nothing");

// No key the app keeps for itself reads as a solved grid; a sync code is meant to.
const reserved = /SYNC_RESERVED = \{([^}]*)\}/.exec(fs.readFileSync(path.join(ROOT, "web/app/count.js"), "utf8"))[1]
  .split(",").map((pair) => pair.split(":")[0].trim().replace(/"/g, ""));
check(reserved.length > 5 && reserved.every((k) => open("/", { ["ct:" + k]: "1" }).home === (k !== "sync")),
  "none of the app's own keys is taken for a solved puzzle: " + reserved.join(", "));

// The home page starts no solver, not even when the network comes back.
{
  let asked = 0;
  const listeners = {};
  const ctx = { ctHome: true, ctIdx: {}, fetch() { asked++; return Promise.resolve({ ok: false }); }, setTimeout() {}, clearTimeout() {},
    document: { querySelectorAll: () => [] }, addEventListener: (type, f) => { listeners[type] = f; } };
  ctx.window = ctx;
  vm.runInNewContext(script("ct-boot"), ctx);
  listeners.online();
  check(asked === 0, "the home page asks for no puzzle list");
}

// A newcomer seeing the home page is counted once ever, by name only, where the app sends its own counts.
{
  const seen = (saved, { home = true, regular = false } = {}) => {
    const sent = [];
    const ctx = { ctHome: home, CTReader: { when: (f) => f() }, Blob: class { constructor(parts) { this.parts = parts; } },
      navigator: { sendBeacon: (url, blob) => { sent.push(url + " " + blob.parts.join("")); return true; } },
      document: { documentElement: { classList: { contains: () => regular } } },
      localStorage: { getItem: (k) => (k in saved ? saved[k] : null), setItem: (k, v) => { saved[k] = v; } } };
    ctx.window = ctx;
    vm.runInNewContext(script("ct-arrive"), ctx);
    return sent;
  };
  const server = /SYNC_ENDPOINT = "([^"]+)"/.exec(fs.readFileSync(path.join(ROOT, "web/app/count.js"), "utf8"))[1];
  const browser = {};
  check(seen(browser).join() === server + "/e home-seen", "a newcomer on the home page is counted");
  check(seen(browser).length === 0, "and not a second time");
  check(!seen({}, { regular: true }).length && !seen({ "ct:nux": "null" }).length, "nor is someone who has been here before");
  check(!seen({ "ct-internal": "1" }).length && !seen({}, { home: false }).length, "nor our own devices, nor the solver's page");
}

// Its words are in the page as served, and the title and the first-visit box lead to it.
const front = /<main id="front">([\s\S]*?)<\/main>/.exec(html)[1];
check(/How the hints work/.test(front) && !/class="[^"]*\bhidden\b/.test(front), "the home page's words need no script");
check(html.indexOf('id="ct-front"') < html.indexOf('src="site.js"'), "the choice is made before site.js draws the tab bar");
check((/<h1><a [^>]*href="([^"]*)"/.exec(html) || [])[1] === HOME, "the solver's title links the home page");
check(/id="tap-hint"[\s\S]*?<\/div>/.exec(html)[0].includes(`href="${HOME}"`), "so does the first-visit box");

process.exit(fails.length ? 1 : 0);
