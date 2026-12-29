// The newcomer's line, the reveal-a-letter escape hatch and rung order.
// Part of tools/smoke_test.js: required in order, on the harness' shared object.
"use strict";
const T = require("./harness");
const { assert, nuxLine, registry, storage } = T;
// --- the newcomer's line: the site teaches itself, once, then shuts up ---
// This harness boots with empty storage, which is exactly a first-ever visit —
// the only visit owed these lines. Asserted HERE, before anything below climbs a
// ladder, because the first rung taken is what spends the first line: run this
// any later and it passes on a site that never showed it at all.
assert(registry["welcome"].classList.contains("hidden")
       && !registry["tap-hint"].classList.contains("hidden"),
  "a first-ever visit is met by the short hint line, not a dialog over the grid");
assert(registry["nux"].classList.contains("hidden"),
  "and by nothing else: the dialog and the lines are one cursor, so only one is ever up");
assert(storage["ct:nux"] === "0",
  "the cursor is written on that first visit, not left for the next one: " + storage["ct:nux"]);
// Starting (from the intro the line's link opens) is what spends it, the way
// taking a hint spends every line after.
registry["intro-open"].onclick();
// The rung the dialog promised to point at is marked only once the dialog is
// gone, because the row was built while it was still up.
assert(!registry["welcome"].classList.contains("hidden"), "the link opens the intro");
registry["welcome-go"].onclick();
assert(registry["welcome"].classList.contains("hidden"), "the dialog goes when you start");
// A clue whose first step has a question asks it at once, so the line is about that question.
const asking = registry["hint-body"].innerHTML.includes('class="hint-step guess"');
const firstLine = asking ? /Answer this question yourself/ : /one step at a time/;
assert(!registry["nux"].classList.contains("hidden") && firstLine.test(nuxLine(registry)),
  "and hands over to the line about the first step: " + nuxLine(registry));
assert(storage["ct:nux"] === "1", "cursor moved to the ladder line: " + storage["ct:nux"]);
assert(registry["hint-rungs"].children.filter((c) => /rung-point/.test(c.className || "")).length === 1,
  "exactly one rung is pointed at, and it is the one the line means: "
  + registry["hint-rungs"].children.map((c) => c.className).join("|"));
// And the page goes dark around what the line is about: the clue words to tap when a question is up, else the
// rung. Asserted against the SAME nodes the pulse is on, because a hole somewhere else is worse than no hole.
{
  // The real node, not the shim's view of it: layout() must land on the element the app measures.
  const pointed = asking
    ? [...registry["hint-clue"].innerHTML.matchAll(/id="(gw-\d+)" class="[^"]*walk-point/g)].map((m) => registry[m[1]])
    : registry["hint-track"].children.filter((c) => /rung-point/.test(c.className || ""));
  assert(pointed.length > 0, "something is pointed at");
  const spot = registry["spotlight"];
  registry["hint-body"].layout(560, 60);   // whatever the ladder has said so far
  registry["nux"].layout(640, 50);   // the line, sitting just above the row
  pointed.forEach((el) => el.layout(700, 44));
  global.window.scrollTo({ top: 200 });
  assert(!spot.classList.contains("hidden"), "the scrim is up while the line is asking for a press");
  // The hole holds that and nothing else: not the other rungs, not the
  // steps already climbed above it, and not the line, which the spotlight says
  // for itself beside the hole rather than inside it.
  assert(spot.style.top === "694px" && spot.style.height === "56px",
    "the light covers what the line names, padded, and nothing else: "
    + spot.style.top + " / " + spot.style.height);
  // Said ONCE, by the light — and the panel's own line is left EMPTY rather than
  // merely hidden. Two nodes holding the same sentence put a stylesheet between
  // the solver and reading it twice.
  assert(firstLine.test(registry["spot-say"].textContent)
         && registry["nux"].textContent === ""
         && /in-spot/.test(registry["nux"].className || ""),
    "and the sentence is said once, by the light: " + registry["spot-say"].textContent
    + " / line: " + JSON.stringify(registry["nux"].textContent));
  // Page space, not window space: the dialog hands off with a smooth scroll, and
  // a hole that has to be redrawn on every frame of it is wrong on the frame it
  // misses — which is the one where it sits over the wrong row.
  global.window.scrollTo({ top: 260 });
  assert(spot.style.top === "694px", "the hole is welded to the page: " + spot.style.top);
  // On a wide screen the panel settles after the puzzle opens, with no scroll or resize: the next frame follows it.
  pointed.forEach((el) => el.layout(900, 44));
  global.window.requestAnimationFrame(() => {});
  assert(spot.style.top === "894px", "the hole follows what it points at: " + spot.style.top);
  pointed.forEach((el) => el.layout(0, 0));
  registry["nux"].layout(0, 0);
  registry["hint-body"].layout(0, 0);
  global.window.scrollTo({ top: 0 });
  global.window.scrolls.length = 0;
}

// Tag-stripped text, repeated until stable so a nested "<scr<b>ipt>" cannot survive one pass.
function textOf(html) {
  let prev;
  do { prev = html; html = html.replace(/<[^>]*>/g, ""); } while (html !== prev);
  return html;
}

// --- escape hatch: reveal a letter BEFORE using any ladder hints ---
assert(registry["hint-escape"].innerHTML.includes("Reveal letter"), "escape hatch offered at level 0");
assert(registry["hx-letter"].onclick, "escape-hatch button wired");
registry["hx-letter"].onclick();
assert(/<strong>1<\/strong> hint\b/.test(registry["scorebar"].innerHTML), "a revealed letter counts as a hint in the score: " + registry["scorebar"].innerHTML);
assert(/1 hint/.test(textOf(registry["scorebar"].innerHTML)), "the score bar counts the revealed letter as a hint: " + registry["scorebar"].innerHTML);

// A question that is still open, in either of its two forms — words to point at
// or families to choose between. Keyed off the block that wraps a live question
// and nothing inside it: a graded verdict keeps the marked-up clue on the screen
// for as long as the solver stays on the clue, so "are there words here" cannot
// tell a question from an answer.
function isAsking(body) {
  return body.innerHTML.includes('class="hint-step guess"');
}

// Taking a rung is two clicks: three of them ask you to point at the words
// before they name them, so the button poses the question and "Show me"
// answers it. Everything below walks the ladder the lazy way on purpose — the
// guessing itself is tested at the end, on its own.
//
// The Pieces step is the formula line: one blank chip is current and the one
// help button ("Show me" on a piece with no question, two taps when it costs) fills just that chip. There is
// no "next piece" button, so a climb that wants the walkthrough has to settle
// every chip, which is what settleOpen does after the rung is opened.
const blankChips = () => (registry["hint-body"].innerHTML.match(/data-piece="\d+"/g) || []).length;
function pressShowMe() {
  const b = registry["guess-tell"];
  if (!b || !b.onclick || !/id="guess-tell"/.test(registry["hint-body"].innerHTML)) return false;
  b.onclick();
  confirmArmed();
  return true;
}
// Answer the question on the table with "Show me", then every blank chip of an
// open Pieces step in turn. onAsk sees each question before it is answered.
// `pieces` is whether the chips are this tap's to settle. The ladder keeps the
// next free question up after a told step (standingQuestion), and when that is
// the Pieces question its formula chips are on screen too; a climb that took
// the rung BEFORE Pieces must stop at its own answer, or it buys the building
// blocks (and the anagram ring they deal) without ever tapping them.
function settleOpen(onAsk, pieces = true) {
  for (let g = 0; g < 40; g++) {
    const asking = isAsking(registry["hint-body"]);
    if (!((pieces && blankChips()) || (g === 0 && asking))) break;
    if (asking && onAsk) onAsk();
    if (!pressShowMe()) break;
  }
}
function takeRung(btn) {
  const blocks = /building blocks/i.test(btn.textContent || "");
  btn.onclick();
  confirmArmed();
  settleOpen(null, blocks);
}
// A step that costs a hint takes a second tap: the first only arms the button
// and relabels it. This makes the second tap, on whichever button is armed
// (a rung in the row, or the help button in the panel's card), so the lazy climbs below still buy
// their rung.
const ARMED = /^Tap again · 1 hint$/;
function confirmArmed() {
  const row = registry["hint-rungs"].children.find((b) => ARMED.test(b.textContent || ""));
  if (row) return row.onclick(), true;
  if (/id="guess-tell"[^>]*arm-cost/.test(registry["hint-escape"].innerHTML + registry["hint-body"].innerHTML) && registry["guess-tell"])
    return registry["guess-tell"].onclick(), true;
  return false;
}

// A button that moves the ladder on: a numbered rung. One predicate, used by
// every climb here, so no copy of it can disagree.
const CLIMBABLE = (btn) => !!(btn && btn.onclick && !btn.disabled
  && /^\d+ · /.test(btn.textContent || ""));

// Every button in the ladder row, by label. The row is real elements, so its
// innerHTML says nothing about what is on screen — an assertion against that
// string passes on a row that shows something else.
const btnNames = () => registry["hint-rungs"].children.map((b) => b.textContent).join(" | ");

// --- pick a rung out of order, but not out of tier ---
// Two rules pull against each other and both have to hold. Free choice WITHIN a
// tier: taking any offered rung reveals that rung and nothing else, so wanting
// the indicators doesn't hand you the definition on the way. No choice ACROSS
// tiers: the building blocks and the walkthrough restate the early rungs while
// giving away the answer, so they stay disabled until the early ones are up.
// Lose either half and this is no longer a teaching ladder.
{
  const buttons = registry["hint-rungs"].children;
  const open = buttons.filter((b) => !b.disabled);
  const locked = buttons.filter((b) => b.disabled);
  assert(open.length >= 2, "the first tier offers a choice, not a single next step: " + open.length);
  assert(/^\d+ · /.test(open[0].textContent), "rungs read as their own question: " + open[0].textContent);
  assert(!(open[0].className || "").includes("ghost"),
    "the recommended rung leads, and says so by being the one solid button");
  assert(locked.length >= 1, "later rungs are locked from cold, not free for the taking");
  assert(/walkthrough/i.test(locked[locked.length - 1].textContent),
    "the walkthrough is never one click from cold: " + locked[locked.length - 1].textContent);
  // The load-bearing one. Checking only that SOME button is disabled is not
  // enough: an app that offers every rung AND redundantly lists the late ones
  // as disabled would satisfy that. What must hold is that no late
  // rung is clickable yet.
  assert(!open.some((b) => /walkthrough|building blocks|what each half means/i.test(b.textContent)),
    "a late rung is offered from cold: " + open.map((b) => b.textContent).join(" | "));
  const last = open[open.length - 1];
  const wanted = last.textContent;                 // e.g. "3 · Spot the indicator words"
  takeRung(last);
  const shown = registry["hint-body"].innerHTML;
  assert(shown.includes("hint-step"), "the chosen rung is revealed");
  const stepCount = (shown.match(/class="hint-step"/g) || []).length;
  assert(stepCount === 1, `choosing rung "${wanted}" revealed ${stepCount} rungs, not just the one`);
  // out of order without renumbering: the rung keeps its ladder number
  assert(shown.includes(wanted.split(" · ")[0] + " · "), "rung keeps its ladder number: " + shown.slice(0, 120));
  // the definition highlight is the giveaway that a rung leaked: it lights up on
  // the definition rung and nowhere else. Keyed off the rung's LABEL, not its
  // number — where that rung lands depends on which rungs the clue has.
  const lit = registry["hint-clue"].innerHTML.includes('mark class="def"');
  assert(lit === wanted.includes("Where is the definition?"),
    `definition highlight should appear only for the definition rung (took "${wanted}", lit=${lit})`);
}
// --- ...and the newcomer's line is spent by doing what it asked ---
// The rung above was this browser's first, which is the moment the first line
// was asking for. Both halves matter: it has to GO (a nudge that outlives its
// own advice is furniture), and the next one has to arrive in its place,
// because the cursor is the only thing keeping exactly one of them on screen.
// Deliberately after the cold-ladder block rather than before it — everything
// in there is asserted against a ladder nobody has climbed.
// The ladder line is the one exception to "a line is spent by the first thing
// that answers it". It is about a ROW of buttons, and one press has taught what
// one button does, so it rewords itself and the light moves down the ladder.
// While the next free question stands (standingQuestion keeps one up after a
// step), the line is the one that says the question costs nothing; otherwise
// it is the reworded ladder line.
assert(!/one step at a time/.test(nuxLine(registry))
       && (isAsking(registry["hint-body"]) ? /Answer this question yourself/ : /That step is open/).test(nuxLine(registry)),
  "one rung rewords the ladder line rather than spending it: " + nuxLine(registry));
assert(storage["ct:nux"] === "1",
  "and the cursor stays on it for the rest of the walk: " + storage["ct:nux"]);

registry["reset-puzzle"].onclick();   // back to a clean slate for the in-order walk

Object.assign(T, { ARMED, CLIMBABLE, btnNames, confirmArmed, isAsking, settleOpen, takeRung });
