/* A page that comes back is where it was left: same puzzle, same clue, same
   place on the page. The self-update reloads the page when the app is brought
   back to the front, and iOS reloads a Home Screen app whose page it dropped
   while away; the app opened from the Home Screen keeps the site root in the
   bar, so the address names neither the puzzle nor the clue.

     node tests/test_resume_view.js

   Each boot shares localStorage and sessionStorage with the one before, as a
   reload of the same tab does.

   1. reload: launched at the site root on the last puzzle, a clue other than
      the first picked and the page scrolled, then hidden. The next boot opens
      the same puzzle on that clue and scrolls to the same offset.
   2. linkWins: a boot whose link names another clue of that puzzle opens
      that clue and does not scroll to the kept offset.
   3. otherPuzzle: a boot on a link to another puzzle opens it on its first
      clue and does not scroll to the kept offset.
   4. noBrowserRestore: index.html turns the browser's scroll restoration
      off, which would clamp the offset to the boot placeholder's bottom. */
"use strict";
const fs = require("fs");
const path = require("path");
const { boot, ROOT } = require("../tools/fake_dom.js");

let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; };
const entryId = (e) => e.number + "-" + e.direction;
const tag = (e) => e.number + (e.direction === "across" ? "A" : "D");
const ID = "quiptic-1396";
const Y = 2345;

const storage = { "ct:nux": "9", "ct:last": JSON.stringify(ID) };
const session = {};
const active = (d, e) => d.registry["clue-" + entryId(e)].classList.contains("active");

// --- 1: reload ---
let d = boot({ storage, session });
const puz = global.window.CRYPTIC_PUZZLES[ID];
const lights = puz.entries.filter((e) => !e.offGrid && !e.linkedTo);
const first = lights[0];
const picked = lights.find((e) => e.direction === "down" && e.number !== first.number) || lights[lights.length - 1];
const other = lights.find((e) => e !== picked && e !== first);
d.registry["clue-" + entryId(picked)].listeners.click[0]();
check(active(d, picked), `reload: ${tag(picked)} is picked before leaving`);
global.window.pageYOffset = Y;
d.document.hidden = true;
(d.docListeners.visibilitychange || []).forEach((f) => f());
d.stop();

d = boot({ storage, session });
check(active(d, picked), `reload: the reloaded page opens ${ID} on ${tag(picked)}`);
check(!active(d, first), `reload: not on the first clue ${tag(first)}`);
check(global.window.pageYOffset === Y, `reload: scrolled back to ${Y} (at ${global.window.pageYOffset})`);
d.stop();

// --- 2: a link naming another clue wins ---
d = boot({ storage, session, query: `?p=${ID}&c=${tag(other)}` });
check(active(d, other), `linkWins: the link's clue ${tag(other)} is open`);
check(global.window.scrolls.indexOf(Y) < 0, "linkWins: the kept offset is not applied");
d.stop();

// --- 3: a link to another puzzle wins ---
const otherId = global.window.CRYPTIC_INDEX.puzzles.find((p) => p.id !== ID && p.annotated).id;
d = boot({ storage, session, query: `?p=${otherId}` });
const otherPuz = global.window.CRYPTIC_PUZZLES[otherId];
// The app lists across before down, whatever order the file stores them in.
const DIR_ORDER = { across: 0, down: 1 };
const otherFirst = otherPuz && otherPuz.entries.filter((e) => !e.offGrid && e.direction in DIR_ORDER)
  .sort((a, b) => DIR_ORDER[a.direction] - DIR_ORDER[b.direction] || a.number - b.number)[0];
check(!!otherFirst && active(d, otherFirst), `otherPuzzle: ${otherId} opens on its first clue`);
check(global.window.scrolls.indexOf(Y) < 0, "otherPuzzle: the kept offset is not applied");
d.stop();

// --- 4: the browser's own restoration is off ---
const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const head = html.slice(0, html.indexOf("</head>"));
check(/history\.scrollRestoration\s*=\s*"manual"/.test(head),
  "noBrowserRestore: index.html's head sets history.scrollRestoration to manual");

if (failures) { console.log(failures + " failure(s)"); process.exit(1); }
console.log("all passed");
