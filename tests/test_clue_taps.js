/* Paul 11-08: "I want to be able to select words right off the bat without a
   click and then the definition without a click etc."

     node tests/test_clue_taps.js

   1. arrives: picking a clue asks its first free question at once, so the
      clue's words are tappable with no button tapped, and nothing is charged.
   2. once: coming back to the clue asks again; "Show me" is not undone by
      the next render.
   3. typing: the answer can still be typed while the question is up, and a clue
      solved that way keeps its "no hints" star; a solved clue is not quizzed.
   4. tour: a newcomer is asked too, on every line of it.
   5. wheel: letters and Backspace typed at the letter wheel are the wheel's.
   6. afresh: a question asked again has none of the old picks lit.
   7. behind: an open note hides the question, and "Back to" brings it back
      with its picks, as does the Pieces chip the question is about.
   8. never silent: at every step of every clue the words take taps, or the
      panel says why not and what to do. */
"use strict";
const { boot } = require("../tools/fake_dom.js");

const { plain: check, fails } = require("./_check.js");
const entryId = (e) => e.number + "-" + e.direction;
const ID = "quiptic-1396";

function open(nux = "9") {
  const d = boot({ query: "?p=" + ID, storage: { "ct:nux": nux }, expose: ["S", "annOf", "dealWheel", "renderHintPanel", "showHint"] });
  const reg = d.registry;
  const kd = d.docListeners["keydown"][0];
  return {
    reg, app: d.app,
    puz: global.window.CRYPTIC_PUZZLES[ID],
    pick: (e) => reg["clue-" + entryId(e)].listeners.click[0](),
    key: (k) => kd({ key: k, preventDefault() {}, shiftKey: false, target: reg["kbd"] }),
    asking: () => reg["hint-body"].innerHTML.includes('class="hint-step guess"'),
    tappable: () => reg["hint-clue"].classList.contains("picking") && /id="gw-\d+"/.test(reg["hint-clue"].innerHTML),
    hints: () => Number((/<strong>(\d+)<\/strong> hints?\b/.exec(reg["scorebar"].innerHTML) || [])[1]),
  };
}

// --- 1: arriving asks ---
const t = open();
const cands = t.puz.entries.filter((e) => e.annotation && e.solution && !e.offGrid && !e.linkedTo);
let e = null;
for (const c of cands) {
  t.pick(c);
  if (t.asking() && t.tappable()) { e = c; break; }
}
check(!!e, "some clue asks its question, words tappable, the moment it is picked");
const other = cands.find((c) => c !== e);
if (e && other) {
  check(t.tappable(), `arrives (${entryId(e)}): the clue's words are tappable with no extra tap`);
  check(t.hints() === 0, `arrives (${entryId(e)}): asking charged nothing (${t.hints()} hints used)`);
  check(t.reg["hint-track"].children.every((b) => !/\bopen\b/.test(b.className || "")), `arrives (${entryId(e)}): the track shows no step open`);

  // --- 2: once per arrival ---
  t.pick(other);
  t.pick(e);
  check(t.asking(), "once: coming back to the clue asks again");
  t.reg["guess-tell"].onclick();
  check(t.hints() === 1, `once: Show me opens the rung (1 hint): ${t.hints()}`);
  const up = t.asking();
  t.key(e.solution[0]);
  check(t.asking() === up, "once: a later render on the same clue keeps what is on the table");

  // --- 3: typing alongside ---
  const u = open();
  u.pick(e);
  check(u.asking(), "typing: the question is up");
  for (const ch of e.solution) u.key(ch);
  check(/clue-done clean/.test(u.reg["hint-clue"].innerHTML),
    `typing: the answer typed with the question up solves the clue with no hints (star): ${u.hints()} hints`);
  check(!u.asking(), "typing: a solved clue is not quizzed");
  u.pick(other);
  u.pick(e);
  check(!u.asking(), "typing: nor when you come back to it");
}

// --- 4: a newcomer ("ct:nux" 0 and 1) can tap the words as anyone can: the tour's lines tell them to ---
for (const line of ["0", "1"]) {
  const tour = open(line);
  tour.pick(e);
  check(tour.asking() && tour.tappable(), `tour: line ${line} asks the clue's question`);
}

// --- 5: Backspace typed at the wheel is the wheel's (tests/test_letter_wheel.js has what it does) ---
{
  const w = open();
  const { S, annOf, dealWheel, renderHintPanel, showHint } = w.app;
  const whole = cands.find((c) => { w.pick(c); return dealWheel(S.byId[entryId(c)], annOf(c)); });
  if (check(whole, "wheel: some clue is a whole-answer anagram with a wheel")) {
    // The Letters tab is there once the clue type is known, and in front with no question on the table.
    showHint(S.byId[entryId(whole)], "type");
    S.guessing = null;
    const type = (key) => w.reg["ana-kbd"].listeners.keydown[0]({ key, preventDefault() {} });
    const tiles = () => { renderHintPanel(); return (w.reg["hint-body"].innerHTML.match(/class="ana-tile/g) || []).length; };
    ["a", "b", "c"].forEach(type);
    check(tiles() === 3, `wheel: letters typed at it are tiles: ${tiles()}`);
    type("Backspace");
    check(tiles() === 2, `wheel: and Backspace takes the last one off: ${tiles()}`);
  }
}

// --- 6, 7, 8: a clue whose words stop taking taps says so (a reader, 12-29: "I couldn't tap anymore") ---
{
  const v = open();
  const body = () => v.reg["hint-body"].innerHTML;
  const firstWord = () => v.reg["gw-" + /id="gw-(\d+)"/.exec(v.reg["hint-clue"].innerHTML)[1]];
  const tab = (re) => v.reg["hint-track"].children.find((b) => re.test(b.className || ""));
  // "" or what is wrong: no taps to give and nothing said.
  const silent = () => (v.tappable() || /id="gc-0"|class="ana-|Nothing to tap in the clue|That\u2019s every step|id="hint-back"/.test(body())
    ? "" : JSON.stringify(v.app.S.guessing));

  // A tap colours the word in place, so the question asked again must rewrite the line or the word stays lit.
  v.pick(e);
  firstWord().onclick();
  check(v.app.S.guessing.picked.length === 1 && /\bon\b/.test(firstWord().className), "afresh: a tapped word is picked and lit");
  const line = v.reg["hint-clue"], writes = line.writes;
  tab(/\bcur\b/).onclick();
  check(!v.app.S.guessing.picked.length && line.writes > writes && !/class="gw on"/.test(line.innerHTML),
    `afresh: the step tapped again draws its words unlit (${line.writes - writes} writes)`);

  const quiet = [], met = { card: 0, note: 0, chip: 0, done: 0 };
  for (const c of cands) {
    v.pick(c);
    for (let n = 0; n < 20; n++) {
      if (silent()) quiet.push(`${entryId(c)} step ${n}: ${silent()}`);
      if (/Nothing to tap in the clue/.test(body())) met.card++;
      if (/That\u2019s every step/.test(body())) met.done++;
      const note = v.tappable() && tab(/\bopen\b/);
      if (note) {
        firstWord().onclick();
        const picked = v.app.S.guessing.picked.join(), { rung, step } = v.app.S.guessing;
        note.onclick();
        if (v.tappable() || silent()) quiet.push(`${entryId(c)} step ${n}: behind its note`);
        else {
          v.reg["hint-back"].onclick();
          if (!v.tappable() || v.app.S.guessing.picked.join() !== picked) quiet.push(`${entryId(c)} step ${n}: Back to`);
          met.note++;
        }
        const pieces = rung === "blocks" && v.reg["hint-track"].children.find((b) => /\bopen\b.*\bblk\b/.test(b.className || ""));
        if (pieces) {
          pieces.onclick();
          v.reg["hint-body"].listeners.click[0]({ target: { dataset: { piece: String(step) } } });
          if (!v.tappable()) quiet.push(`${entryId(c)} step ${n}: its chip`);
          met.chip++;
        }
        if (v.app.S.guessing.picked.length) v.app.S.guessing.picked.slice().forEach((i) => v.reg["gw-" + i].onclick());
      }
      if (!/id="guess-tell"/.test(body())) break;
      v.reg["guess-tell"].onclick();
    }
  }
  check(!quiet.length, `never silent: ${quiet.length} steps take no taps and say nothing: ${quiet.slice(0, 5).join("; ")}`);
  check(Object.values(met).every((n) => n > 0), `never silent: every case was met: ${JSON.stringify(met)}`);
}

console.log(fails.length ? `${fails.length} FAILURE(S)` : "all passed");
process.exit(fails.length ? 1 : 0);
