/* One hint reveals exactly one piece; the last piece is never sold on Pieces.

     node tests/test_pieces_economy.js

   Paul: the Pieces tab "sometimes gives away the answer a lot and other times
   costs me a hint". The rule, on timesquick-3468:

   1. single (10A THAI, = sounds like TIE): one piece, and it is the one that
      would complete the answer, so Pieces opens free on its shape alone: its
      chip stays blank, a line says the last piece is the Solution's, and
      nothing on Pieces is for sale.
   2. charade (7A CHILDISH = CHI + L + DISH): "Just tell me" on a piece shows
      that piece and costs one hint; pointing at the next piece's words is free;
      the third piece is then held back for the Solution, blank, with no paid
      button. */
"use strict";
const { boot } = require("../tools/fake_dom.js");

const ID = "timesquick-3468";
const entryId = (e) => e.number + "-" + e.direction;
let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; return !!ok; };

function open() {
  const d = boot({ query: "?p=" + ID, storage: { "ct:nux": "9" }, twoTap: true });
  const reg = d.registry;
  const puz = global.window.CRYPTIC_PUZZLES[ID];
  const row = () => reg["hint-rungs"].children;
  const body = () => reg["hint-body"].innerHTML;
  const asking = () => body().includes('class="hint-step guess"') && !body().includes("data-nonask");
  const hints = () => Number((/<strong>(\d+)<\/strong> hints?\b/.exec(reg["scorebar"].innerHTML) || [])[1]);
  const blocksBtn = () => row().find((b) => b.onclick && !b.disabled && /building blocks/i.test(b.textContent || ""));
  const formula = () => (body().match(/<div class="formula">[\s\S]*?<\/div>/g) || []).pop() || "";
  const got = () => (formula().match(/formula-chip got"/g) || []).length;
  const held = () => (formula().match(/formula-chip last"/g) || []).length;
  const onSale = () => /aria-label="(Show me|Just tell me): Pieces"/.test(body());
  const lastLine = () => body().includes("Last piece: that's the Solution.");
  // Two taps on the help button: arm, then take.
  const tell = () => { reg["guess-tell"].onclick(); if (reg["guess-tell"]) reg["guess-tell"].onclick(); };
  return { d, reg, puz, row, body, asking, hints, blocksBtn, formula, got, held, onSale, lastLine, tell };
}

// Up to the Pieces step, buying each spotting step outright.
function climb(t, e) {
  t.reg["clue-" + entryId(e)].listeners.click[0]();
  for (let guard = 0; guard < 8 && !t.blocksBtn(); guard++) {
    const b = t.row().find((x) => x.onclick && !x.disabled && /^\d+ · /.test(x.textContent || ""));
    if (!b) return false;
    b.onclick();
    if (t.asking() || /id="guess-tell"/.test(t.body())) t.tell();
  }
  return !!t.blocksBtn();
}

const find = (t, answer) => t.puz.entries.find((e) => String(e.solution).replace(/[^A-Z]/g, "") === answer);

// --- 1: THAI ---
{
  const t = open();
  const e = find(t, "THAI");
  if (check(e && climb(t, e), "single: THAI's Pieces step is reachable")) {
    const before = t.hints();
    t.blocksBtn().onclick();
    check(!t.asking(), "single: THAI asks no piece question (its one piece is the Solution's)");
    check(t.hints() === before, `single: opening Pieces on THAI costs nothing (${before} -> ${t.hints()})`);
    check(t.got() === 0 && t.held() === 1, `single: THAI's one chip stays blank and held (${t.got()} got, ${t.held()} held)`);
    check(t.lastLine(), "single: THAI's Pieces says the last piece is the Solution");
    check(!t.onSale(), "single: nothing on THAI's Pieces is for sale");
    check(!/class="gives">TIE</.test(t.body()), "single: TIE is not shown on Pieces");
  }
}

// --- 2: CHILDISH ---
{
  const t = open();
  const e = find(t, "CHILDISH");
  if (check(e && climb(t, e), "charade: CHILDISH's Pieces step is reachable")) {
    const h0 = t.hints();
    t.blocksBtn().onclick();
    check(t.asking() && t.held() === 0, "charade: CHILDISH asks for its first piece, nothing held yet");
    check(t.hints() === h0, "charade: asking costs nothing");
    t.tell();
    check(t.hints() === h0 + 1 && t.got() === 1 && /class="gives">CHI</.test(t.body()),
      `charade: Just tell me shows CHI and only CHI for one hint (${h0} -> ${t.hints()}, ${t.got()} chips)`);
    // The next question names the letters it asks for ("Which words give L?"),
    // so the notes are read without it.
    const notes = t.body().replace(/<div class="hint-pending"[\s\S]*$/, "");
    check(!/class="gives">L</.test(notes) && !/class="gives">DISH</.test(t.body()),
      "charade: nothing comes along with CHI");
    // The next piece, "left" -> L, pointed at: free.
    check(t.asking(), "charade: the next piece is asked");
    const words = String(e.clue.text).split(/\s+/);
    const left = words.indexOf("left");
    if (t.reg["gw-" + left]) t.reg["gw-" + left].onclick();
    t.reg["guess-tell"].onclick();
    check(t.hints() === h0 + 1 && t.got() === 2,
      `charade: pointing at "left" earns L free (${t.hints()} hints, ${t.got()} chips)`);
    check(t.held() === 1 && t.lastLine(), "charade: DISH is held back, blank, and named the Solution's");
    check(!t.onSale() && !t.asking(), "charade: no question and no paid button left on Pieces");
    check(!/class="gives">DISH</.test(t.body().replace(/<div class="(hint-step guess|help-next)"[\s\S]*$/, "")),
      "charade: DISH is not shown on Pieces");
  }
}

console.log(failures ? `${failures} FAILURE(S)` : "all passed");
process.exit(failures ? 1 : 0);
