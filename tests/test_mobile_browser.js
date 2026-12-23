// The browser harness itself (tools/mobile_browser.js):
//
//   1. Two scripts running at once each drive their own Chromium. When the harness picked the
//      debugging port with Math.random, two that drew the same number drove one page between them:
//      one's "go offline and load" put an error page under the other, and both failed (run 51429520745).
//   2. goto() throws when the app never draws, with what the page held: it used to carry on.
//   3. The page's navigations and errors are kept for a red script to print.
//
//     node tests/test_mobile_browser.js
"use strict";
const { withPhone } = require("../tools/mobile_browser.js");
const fails = [];
const assert = (ok, msg) => { if (!ok) fails.push(msg); };

// Two bodies meet here before either goes on; one that never comes is a failure of its own.
function meeting() {
  let here = 0, open;
  const both = new Promise((r) => { open = r; });
  return () => { if (++here === 2) open(); return both; };
}

(async () => {
  // Whatever number the harness draws, both draw it.
  const random = Math.random;
  Math.random = () => 0.5;
  const up = meeting(), loaded = meeting(), read = meeting();
  const ran = await Promise.all([0, 1].map((i) => withPhone(async ({ send, ev, until, site }) => {
    await up();
    await send("Page.navigate", { url: `${site}/style.css?${i}` });
    await until("document.readyState === 'complete'");
    await loaded();
    const at = await ev("location.href");
    assert(at === `${site}/style.css?${i}`, `each script drives its own page: ${i} went to ${site} and is at ${at}`);
    await read();
  })));
  Math.random = random;
  if (ran.includes(false)) return;     // no Chromium here: said so, not failed

  await withPhone(async ({ goto, ev, network, site, story }) => {
    const thrown = (p, ms) => goto(p, ms).then(() => "", (e) => e.message);
    const plain = await thrown("/style.css", 1500);
    assert(/no tab bar in 1\.5s/.test(plain) && plain.includes(`complete, at ${site}/style.css`) && plain.includes("its body starting: <pre"),
      `goto says what is there instead of the app: ${JSON.stringify(plain)}`);
    await ev("console.error('said by the page')");
    await network(false);
    const dead = await thrown("/");
    assert(/net::ERR_/.test(dead), `goto says why a page could not load at all: ${JSON.stringify(dead)}`);
    const told = story();
    for (const want of [`navigated to ${site}/style.css`, "console.error: said by the page", `navigated to an error page, for ${site}/`]) {
      assert(told.includes(want), `the page's story has "${want}":\n${told}`);
    }
  });
  if (fails.length) { fails.forEach((f) => console.error("FAIL:", f)); process.exit(1); }
  console.log("ok: mobile browser");
})().catch((e) => { fails.forEach((f) => console.error("FAIL:", f)); console.error(e); process.exit(1); });
