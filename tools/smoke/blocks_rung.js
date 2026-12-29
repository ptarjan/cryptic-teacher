// Pointing at words, the blocks rung and runs of words.
// Part of tools/smoke_test.js: required in order, on the harness' shared object.
"use strict";
const T = require("./harness");
const { APP_BLOCKS, ROOT, assert, clueText, defTexts, dismissNext, docListeners, entryId, ev, fs,
  isAsking, kd, panelHTML, path, pickerRowFor, piecesTold, registry, settledWords, shape, storage, stripTags } = T;
// --- point at the words before the rung names them ---
// Three rungs ask first and tell second. Two things have to hold and they pull
// apart: the rung must still arrive whatever you answer (this is a lesson, not
// a gate), and answering it correctly must actually cost nothing, or the
// discount is decoration.
{
  const puzzles = global.window.CRYPTIC_PUZZLES;
  // A clue whose definition is the opening words of the clue, so the test can
  // name the right buttons without owning a second copy of the matcher.
  let found = null;
  // It is solved by typing below, so the clue needs a light of its own: a jigsaw's
  // clue does not say which light it fills, and typing after picking it goes to
  // whichever square is selected.
  const jigsaws = new Set(global.CRYPTIC_INDEX.puzzles.concat(global.CRYPTIC_INDEX.unlisted || [])
    .filter((p) => (p.tags || []).some((t) => t === "jigsaw" || t === "numbered-jigsaw")).map((p) => p.id));
  for (const id of Object.keys(puzzles).sort()) {
    if (jigsaws.has(id)) continue;
    for (const e of puzzles[id].entries || []) {
      if (!e.solution || e.solution.length !== e.length) continue;
      const defs = defTexts(e.annotation);
      const def = defs[0];
      if (!def || !clueText(e).startsWith(def)) continue;
      // Whole words, and one definition: a double definition asks for both
      // halves at once and the opening words are then only part of the answer.
      if (defs.length > 1 || !/\s/.test(clueText(e)[def.length] || "")) continue;
      const words = def.trim().split(/\s+/).length;
      // Not the whole clue: guessAsk refuses a question whose answer is
      // everything, and rightly. The enumeration is not a word on offer.
      const offered = clueText(e).replace(/\s*\([^()]*\)\s*$/, "");
      if (words >= offered.split(/\s+/).length) continue;
      found = { id, e, words };
      break;
    }
    if (found) break;
  }
  assert(found, "some clue defines with its opening words");

  const openIt = () => {
    registry["btn-picker"].onclick();
    const li = pickerRowFor(found.id);
    assert(li, "picker finds the puzzle to guess on");
    li.children[0].onclick();
    registry["reset-puzzle"].onclick();
    registry["clue-" + entryId(found.e)].listeners.click[0]();
  };
  const defBtn = () => registry["hint-rungs"].children.find(
    (b) => /definition/i.test(b.textContent || "") && !b.disabled);

  openIt();
  // The clue must not resize the moment tapping starts: at rest every word is
  // already its own .gw box (an inert one — see .gw.still), so tapping only
  // ever recolours borders that were already taking up the room. Pin the
  // BOX COUNT, not a class name, because a
  // clue that renders as plain flowing text at rest and as N bordered chips
  // once tapping starts passes a "contains guess-clue" check just fine while
  // still reflowing under the solver.
  // The worded count "(7, two words)" stays in the text and is not a box
  // (app.js clueTokens).
  const wordCount = (clue) =>
    (clue.replace(/\(\s*\d{1,2}\s*,\s*(two|three|four|five|six|seven|eight|[2-8])\s+words\s*\)\s*$/i, "")
      .match(/\S+/g) || []).length;
  const boxCount = (html) => (html.match(/class="gw/g) || []).length;
  const restingHTML = registry["hint-clue"].innerHTML;
  const restingBoxes = boxCount(restingHTML);
  assert(restingBoxes === wordCount(clueText(found.e)),
    "every word of the clue is boxed even when nothing is being asked: " + restingHTML);
  const btn = defBtn();
  assert(btn, "the definition rung is offered: " + registry["hint-rungs"].innerHTML);
  btn.onclick();
  assert(boxCount(registry["hint-clue"].innerHTML) === restingBoxes,
    "and tapping neither adds nor removes a single box, only recolours them: "
      + `${restingBoxes} at rest, ${boxCount(registry["hint-clue"].innerHTML)} tapping`);
  let html = panelHTML();
  // "guess-clue" alone does not tell asking apart from resting — the clue's
  // words are chip-wrapped in both states, so the box never resizes
  // switching between them (see .gw.still in web/app.css). "ask" is the class
  // that only the actually-asking form carries.
  assert(html.includes("guess-clue ask"), "the definition rung asks before it tells: " + html);
  // A handed-over step is a note (#hint-note-<key>); the question carries the
  // same "2 · Where is the definition?" label but is no note.
  assert(!/id="hint-note-/.test(html),
    "the rung is not handed over while the question is still open: " + html);
  // One clue on the screen, and it is the real one: the words are targets where
  // they are read, not in a second copy in the body.
  assert(/id="gw-\d+"/.test(registry["hint-clue"].innerHTML),
    "the clue's own words are the targets: " + registry["hint-clue"].innerHTML);
  assert(!/id="gw-\d+"/.test(registry["hint-body"].innerHTML),
    "and there is no second copy of the clue to point at instead: "
      + registry["hint-body"].innerHTML);
  assert(!registry["hint-clue"].innerHTML.includes('mark class="def"'),
    "nor is the answer given away by the highlight: " + registry["hint-clue"].innerHTML);
  assert(registry["hint-rungs"].innerHTML === "",
    "the other rungs are not offered as a way around the question: " + registry["hint-rungs"].innerHTML);

  // One button, two jobs, in the question card: nothing picked is Just tell me
  // (paid, so it arms and asks twice); a word picked is Lock in (free, so no
  // data-arm); unpicked, Just tell me again.
  {
    const bar = () => panelHTML();
    assert(!/guess-check|Check my answer/.test(bar() + panelHTML()),
      "Check my answer is gone: " + bar());
    assert(/id="guess-tell"[^>]*data-arm[^>]*>Just tell me\b/.test(bar()),
      "with nothing picked the help button is Just tell me and arms: " + bar());
    registry["gw-0"].onclick();
    assert(/id="guess-tell"[^>]*>Lock in /.test(bar()) && !/id="guess-tell"[^>]*data-arm/.test(bar()),
      "picking a word turns it to Lock in, with no data-arm: " + bar());
    registry["gw-0"].onclick();
    assert(/id="guess-tell"[^>]*data-arm[^>]*>Just tell me\b/.test(bar()),
      "and unpicking the word turns it back to Just tell me: " + bar());
  }

  // Right: exactly the words, nothing else.
  for (let i = 0; i < found.words; i++) registry["gw-" + i].onclick();
  {
    const bar = panelHTML();
    assert(/id="guess-tell"[^>]*>Lock in /.test(bar) && !/id="guess-tell"[^>]*data-arm/.test(bar),
      "with words picked the one help button reads Lock in and is free (no data-arm): " + bar);
  }
  registry["guess-tell"].onclick();
  // A right answer goes straight on to the next question (when there is one), and
  // the words just graded stay on the clue as settled (.gw.known) words wearing
  // the step's own highlight: they are no longer buttons, the others still are.
  const graded = panelHTML();
  assert(graded.includes("guess-verdict right"), "a correct guess is told so: " + graded);
  if (graded.includes("guess-clue ask")) {
    const settled = settledWords(registry["hint-clue"].innerHTML);
    assert(settled.filter((w) => w.i < found.words).length === found.words,
      `${found.id}: every word of a right answer is marked right on the clue itself: ${graded}`);
    // Any other settled word was given by the step now asked: a piece before the
    // one in question whose letters the clue prints as they are ("a" for A) is
    // free (pieceFree), so there is nothing to ask about its words.
    const piece = /pick-blocks/.test(graded) ? +(/\((\d+) of \d+\)/.exec(graded) || [0, 1])[1] : 1;
    const given = APP_BLOCKS.buildingBlocks(found.e.annotation).slice(0, piece - 1)
      .flatMap((b) => (b.clueFragment || "").match(/[A-Za-z0-9]+/g) || []);
    const stray = settled.filter((w) => w.i >= found.words
      && !(w.text.match(/[A-Za-z0-9]+/g) || []).some((x) => given.includes(x)));
    assert(!stray.length, `${found.id}: and no word that nothing has named is: `
      + `${stray.map((w) => w.text).join(", ")}: ${graded}`);
    for (let i = 0; i < found.words; i++) {
      assert(!graded.includes(`id="gw-${i}"`),
        `and the graded words stop being buttons rather than stopping taps: ${graded}`);
    }
  } else {
    assert(registry["hint-clue"].innerHTML.includes('mark class="def"'),
      `every word of a right answer is marked right on the clue itself: ${graded}`);
  }
  dismissNext();
  html = panelHTML();
  assert(html.includes("guess-verdict right"), "a correct guess is told so: " + html);
  assert(!/class="gw[^"]*(spare|missed)"/.test(html),
    "and nothing is marked wrong: " + html);
  // The marked clue is not an animation, and the rung is not on a delay. Both
  // arrive on the tap and both are still there afterwards: "it flashes too fast
  // for me to read" was a reading deadline nobody asked for.
  assert(html.includes("hint-step"), "the rung opens on the same tap: " + html);
  assert(!/id="gw-\d+"/.test(html),
    "and the graded words stop being buttons rather than stopping taps: " + html);
  global.flushTimers(10000);
  assert(panelHTML() === html,
    "nothing is on a timer: the verdict and its marked clue stay put: "
      + registry["hint-body"].innerHTML);
  assert(registry["hint-clue"].innerHTML.includes('mark class="def"'),
    "the definition is highlighted once the rung is up");
  // And it is highlighted as one band. The picker prints the clue a word at a
  // time, so a run arrives as a piece per word and a piece per space; the pieces
  // may differ only at the run's two ENDS, which is what web/app.css rounds off.
  // An unmarked character anywhere between the first piece and the last is a
  // gap the band cannot cross.
  {
    const lit = registry["hint-clue"].innerHTML;
    const run = lit.match(/<mark class="def"[^>]*>[\s\S]*?<\/mark>/g) || [];
    const edges = (p) => ((p.match(/data-edge="([^"]*)"/) || [, ""])[1]).split(" ").filter(Boolean);
    assert(run.length && edges(run[0]).includes("start")
           && edges(run[run.length - 1]).includes("end"),
      "the definition's first and last pieces are the ends of the run: " + lit);
    assert(run.slice(1, -1).every((p) => !edges(p).length),
      "and no piece inside it claims to be an end — those are the beads: " + lit);
    const whole = lit.slice(lit.indexOf(run[0]),
      lit.lastIndexOf(run[run.length - 1]) + run[run.length - 1].length);
    const bare = stripTags(whole.replace(/<mark class="def"[^>]*>[\s\S]*?<\/mark>/g, ""), "");
    assert(bare === "",
      "and the spaces between its words are marked too, so the band is unbroken: "
        + JSON.stringify(bare));
  }
  assert(/\b0<\/strong> hints?\b/.test(registry["scorebar"].innerHTML),
    "a rung you earned costs nothing: " + registry["scorebar"].innerHTML);

  // Wrong: every word in the clue is never the answer to any of these.
  openIt();
  defBtn().onclick();
  const words = (panelHTML().match(/id="gw-\d+"/g) || []).length;
  assert(words > found.words, "the clue offers more words than the definition uses");
  for (let i = 0; i < words; i++) registry["gw-" + i].onclick();
  assert(!/id="guess-tell"[^>]*data-arm/.test(registry["hint-body"].innerHTML),
    "a Lock in never arms, even a wrong one: " + registry["hint-body"].innerHTML);
  registry["guess-tell"].onclick();
  html = panelHTML();
  assert(!/guess-verdict|guess-result/.test(html + registry["hint-clue"].innerHTML),
    "a wrong Lock in has no verdict, no miss marks and no red: " + html);
  assert(!/class="gw[^"]*(spare|missed)"/.test(html + registry["hint-clue"].innerHTML),
    "and no word is marked wrong: " + html);
  assert(html.includes("guess-clue ask") && /step-result miss">Not quite/.test(html),
    "the same question stays up with one plain Not quite line, never a gate to the answer: " + html);
  assert(!/id="hint-note-definition"/.test(html),
    "and the step is not opened by a wrong answer: " + html);
  assert(/\b1<\/strong> hints?\b/.test(registry["scorebar"].innerHTML),
    "a wrong Lock in counts as asking: the step costs its one hint now: " + registry["scorebar"].innerHTML);
  // The words just tried stay picked, so the button still reads Lock in: taking
  // the picks off makes it Just tell me again.
  assert(/id="guess-tell"[^>]*aria-label="Lock in /.test(registry["hint-body"].innerHTML),
    "the wrong words stay picked and the button still offers to lock them in");
  assert(/step-miss[^>]*>Not quite[^<]*change your picks/.test(registry["hint-body"].innerHTML),
    "while picks are kept the miss line tells them to change the picks: " + registry["hint-body"].innerHTML);
  for (let i = 0; i < words; i++) registry["gw-" + i].onclick();
  assert(/id="guess-tell"[^>]*aria-label="Just tell me: /.test(registry["hint-body"].innerHTML),
    "with the picks taken off the button is Just tell me: " + registry["hint-body"].innerHTML);
  assert(!/id="guess-tell"[^>]*>[^<]*1 hint/.test(registry["hint-body"].innerHTML),
    "and it carries no price, the miss having paid the step: " + registry["hint-body"].innerHTML);
  assert(/step-miss[^>]*>Not quite[^<]*try again, or tap/.test(registry["hint-body"].innerHTML),
    "and the miss line then says to tap Just tell me: " + registry["hint-body"].innerHTML);
  registry["guess-tell"].onclick();
  assert(registry["hint-body"].innerHTML.includes("hint-step"), "Just tell me then opens the step it asked about");
  assert(/\b1<\/strong> hints?\b/.test(registry["scorebar"].innerHTML),
    "adding nothing to the miss: the step is 1 hint in all, the same as Show me: " + registry["scorebar"].innerHTML);
  html = panelHTML();
  assert(registry["hint-clue"].innerHTML.includes('mark class="def"'),
    "its words are highlighted in the clue as the step's own highlights");
  global.flushTimers(10000);
  assert(panelHTML() === html,
    "and it is left on screen to be read: " + registry["hint-body"].innerHTML);

  // And the escape hatch out of the question itself.
  openIt();
  defBtn().onclick();
  assert(panelHTML().includes("guess-clue ask"), "asked again");
  registry["guess-tell"].onclick();
  assert(registry["hint-body"].innerHTML.includes("hint-step"), "“Just tell me” tells you");
  assert(!registry["hint-body"].innerHTML.includes("guess-verdict"),
    "declining to guess is not graded");
  assert(/\b1<\/strong> hints?\b/.test(registry["scorebar"].innerHTML),
    "and costs what the rung has always cost: " + registry["scorebar"].innerHTML);

  // And the other way out: you stop hunting for the definition because you have
  // just written the answer into the grid. Leaving the question up would be the
  // site quizzing you on a clue you had already beaten, so it comes down. The
  // rung is NOT handed over (Paul 11-20: a solver who used no clues is not given
  // one on solving); it stays openable by choice. Quietly: one clue coming out
  // gets no announcement, only the finished grid does.
  openIt();
  defBtn().onclick();
  assert(panelHTML().includes("guess-clue ask"), "asked a third time");
  // Typed, not clicked square by square: a click on a crossing cell can pick
  // the other entry, and moving to another clue abandons the guess by design.
  // The solver being described here never left the clue.
  for (let i = 0; i < found.e.length; i++) kd(ev(found.e.solution[i]));
  html = registry["hint-body"].innerHTML;
  assert(!isAsking(registry["hint-body"]),
    `solving the clue takes the question away (${found.id} ${entryId(found.e)}): ` + html);
  assert(!html.includes("hint-step"),
    "and does not hand over the rung it was asking about: " + html);
  assert(html.indexOf("class=\"paper\"") < 0,
    "and throws no paper at a single clue: " + html);
}

// --- the blocks rung pays out one piece at a time, and never takes anything back ---
// A charade's assembly is "read the pieces in order", so a rung that hands over
// every piece at once is not a hint, it is the answer — and 78% of annotated
// clues are built from more than one piece. Each piece is its own question and
// its own reveal, and whether to go on to the next one is the solver's call.
// One hint, one piece, however the pieces before it came out.
//
// And, same screen: opening a new hint must not delete the previous verdict or
// empty the rung buttons, or the panel collapses under the solver at the moment
// a new question appears below.
{
  const puzzles = global.window.CRYPTIC_PUZZLES;
  const escHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  // Exactly how the rung renders a piece's letters, so "is piece 2 on screen"
  // is a question about the markup and not about whether one answer's letters
  // happen to appear inside another's.
  const givesSpan = (s) => `<span class="gives">${escHtml(s)}</span>`;
  const tokensOf = (clue) => {
    const body = String(clue || "").replace(/\s*\([^()]*\)\s*$/, "");
    const out = [];
    const re = /\S+/g;
    let m;
    while ((m = re.exec(body))) out.push({ i: m.index, text: m[0] });
    return out;
  };
  // The test only takes on fragments it can locate WITHOUT a copy of the app's
  // matcher: exactly one occurrence, on whole-word boundaries. Anything fuzzier
  // is a candidate skipped, not a wrong answer submitted.
  const spanTokens = (clue, frag) => {
    const at = clue.indexOf(frag);
    if (at < 0 || clue.indexOf(frag, at + 1) >= 0) return null;
    const hit = tokensOf(clue).map((t, n) => ({ t, n }))
      .filter(({ t }) => t.i < at + frag.length && at < t.i + t.text.length);
    if (!hit.length) return null;
    const first = hit[0].t, last = hit[hit.length - 1].t;
    if (first.i !== at || last.i + last.text.length !== at + frag.length) return null;
    return hit.map(({ n }) => n);
  };

  const openClue = (id, e) => {
    registry["btn-picker"].onclick();
    const li = pickerRowFor(id);
    if (!li) return false;
    li.children[0].onclick();
    registry["reset-puzzle"].onclick();
    registry["clue-" + entryId(e)].listeners.click[0]();
    return true;
  };
  const rungs = () => registry["hint-rungs"].children;
  const rung = (re) => rungs().find((b) => re.test(b.textContent || "") && !b.disabled);
  // A step chosen on the track with no question in it draws a "Show me" card
  // panel under the same marker; it is not a question to point at.
  const asking = () => isAsking(registry["hint-body"])
    && !registry["hint-body"].innerHTML.includes("data-nonask");
  // Climb to the named rung, taking whatever is offered and declining every
  // question on the way, so the blocks rung is reached with the tier-0 rungs up.
  const climbTo = (re) => {
    for (let i = 0; i < 8; i++) {
      const want = rung(re);
      if (want) return want;
      const b = rungs().find((x) => !x.disabled);
      if (!b) return null;
      b.onclick();
      if (asking()) registry["guess-tell"].onclick();
    }
    return null;
  };
  const bare = (t) => String(t || "").replace(/[^A-Za-z]/g, "").toUpperCase();
  // The pieces the formula's blank chips stand for: every building block
  // that names words in the clue and shows letters that are not those same
  // words. What a block shows is the app's own blockLetters (APP_BLOCKS).
  const { blockLetters, buildingBlocks } = APP_BLOCKS;
  const pairsOf = (e) => {
    const a = e.annotation;
    if (!a || a.redo) return [];  // a clue flagged for redo has no blocks rung
    return buildingBlocks(a).map((b) => ({ ...b, gives: blockLetters(a, b) }))
      .filter((b) => b.clueFragment && b.gives && bare(b.clueFragment) !== bare(b.gives));
  };

  let walked = null, tried = 0;
  for (const id of Object.keys(puzzles).sort()) {
    for (const e of puzzles[id].entries || []) {
      if (walked || tried > 30) break;
      const a = e.annotation;
      // Pieces are ALL the blocks, in clue order — the same list the rung draws
      // and the same one the questions are numbered off. A clue whose first two
      // pieces give the same letters cannot answer "is piece 2 on screen yet",
      // so it is skipped rather than guessed at.
      const bl = (a && !a.redo && a.blocks) || [];  // a redo clue has no blocks rung
      if (bl.length < 2) continue;
      // The growth check below locks in the right definition (the only thing
      // that leaves a verdict to lose), so the clue needs one in its own words,
      // a single run of whole words: not one its puzzle's preamble supplies.
      if (a.definedByPreamble || !(a.definitions || []).length) continue;
      const defs = defTexts(a);
      const defSpan = defs.length === 1 ? spanTokens(clueText(e), defs[0]) : null;
      if (!defSpan) continue;
      if (!bl[0].gives || !bl[1].gives || bl[0].gives === bl[1].gives) continue;
      if (!bl[0].clueFragment || !bl[1].clueFragment) continue;
      const spans = bl.map((b) => b.clueFragment ? spanTokens(clueText(e), b.clueFragment) : null);
      if (spans.slice(0, 2).some((s) => !s)) continue;
      // The pieces with a question: the app leaves out any
      // fragment that IS its own letters, because there is nothing to ask.
      const pairs = pairsOf(e);
      if (pairs.length < 2) continue;
      // Two pieces giving the same chunk are graded right either way round, so
      // "did this row get its own chip" is not a question about that clue.
      tried++;
      if (!openClue(id, e)) continue;
      const blocks = climbTo(/building blocks/i);
      if (!blocks) continue;
      // Whatever the climb cost is the baseline: the blocks rung must add
      // nothing to it while its own question is still open, and nothing to it at
      // all if every piece asked for is answered right.
      const paid = registry["scorebar"].innerHTML;
      blocks.onclick();
      if (!asking()) continue;
      walked = { id, e, bl, paid, pairs, defSpan };
    }
    if (walked) break;
  }
  assert(walked, "somewhere in the corpus the blocks rung asks a piece question "
    + `(tried ${tried} clues with two or more locatable pieces)`);
  if (!walked) throw new Error("the blocks rung asks nothing — see the FAIL above");

  // One piece at a time, the formula line is the question: its blank chips are
  // buttons, nothing is matched, and a right pick settles that piece for free.
  // The current chip is the first piece not already out, so it is not piece 0
  // when the clue hands that piece over in its own words (a lone "A", "I").
  let html = panelHTML();
  assert(/class="formula-chip cur" data-piece="\d+"/.test(html) && !/gm-slot|gm-chip/.test(html),
    "the Pieces question is the formula's blank chips, with no matching form: " + html);
  {
    const bar = registry["hint-body"].innerHTML;
    assert(/id="guess-tell"[^>]*data-arm[^>]*>Just tell me/.test(bar),
      "with nothing picked the help button is Just tell me and arms: " + bar);
    assert(!/id="guess-tell"/.test(registry["hint-escape"].innerHTML),
      "and the help bar no longer holds it: " + registry["hint-escape"].innerHTML);
  }
  const first = walked.pairs[0];
  const toks = spanTokens(clueText(walked.e), first.clueFragment);
  toks.forEach((n) => registry["gw-" + n].onclick());
  {
    const bar = registry["hint-body"].innerHTML;
    assert(/id="guess-tell"[^>]*>Lock in \u201C[^<]+\u201D</.test(bar) && !/id="guess-tell"[^>]*data-arm/.test(bar),
      "words picked read Lock in with the pick named, free: " + bar);
  }
  registry["guess-tell"].onclick();
  dismissNext();
  html = panelHTML();
  assert(html.includes(givesSpan(first.gives)),
    `${first.gives} is shown once its words are locked in: ` + html);
  assert(registry["scorebar"].innerHTML === walked.paid,
    "nothing was bought — the pick was right: " + registry["scorebar"].innerHTML);

  // --- the panel only ever grows ---
  // A graded verdict on one rung, then a different rung asked for. Both the
  // verdict and the ladder must still be there: deleting either one moves every
  // word on the screen at the moment the solver is being asked to read.
  assert(openClue(walked.id, walked.e), "reopen the clue for the growth check");
  const def = rung(/definition/i);
  assert(def, "the definition rung is offered: " + registry["hint-rungs"].innerHTML);
  def.onclick();
  assert(asking(), "and asks before telling: " + registry["hint-body"].innerHTML);
  // Deliberately right, so there is a verdict to lose: only a right Lock in
  // leaves one (a wrong one opens the step with no verdict at all).
  walked.defSpan.forEach((n) => registry["gw-" + n].onclick());
  registry["guess-tell"].onclick();
  assert(registry["hint-body"].innerHTML.includes("guess-verdict right"), "graded");
  // On to a rung that poses its own question, since that is the moment the old
  // verdict could be swept away to make room for the new one.
  let before = "";
  for (let i = 0; i < 5 && !asking(); i++) {
    const another = rungs().find((b) => !b.disabled);
    assert(another, "another rung is still on offer: " + rungs().length);
    before = registry["hint-body"].innerHTML;
    another.onclick();
  }
  assert(asking(), "a second question gets asked: " + registry["hint-body"].innerHTML);
  const after = registry["hint-body"].innerHTML;
  assert(after.includes("guess-verdict"),
    "asking for a new hint does not delete the verdict you were reading: " + after);
  // One thing does go: the verdict's graded copy of the clue (verdictHTML's
  // `quiet`), because the clue line above is now the tapping surface for the new
  // question and two copies of the same words is a duplicate. A long clue's copy is longer than the question that replaces it,
  // so the growth is measured without it.
  const kept = (h) => h.replace(/<p class="guess-clue mk[^"]*">[\s\S]*?<\/p>/g, "");
  assert(kept(after).length >= kept(before).length,
    `the panel only ever grows (${walked.id} ${entryId(walked.e)}): `
      + kept(before).length + " -> " + kept(after).length
      + "\nbefore: " + before + "\nafter: " + after);
  // The ladder stays reachable while a question stands, so a solver who simply
  // picked the wrong rung is not cornered. Switching abandons the question; it never answers
  // it, so nothing is earned by leaving.
  assert(rungs().some((b) => !b.disabled),
    "and another rung can still be taken while the question stands: "
      + registry["hint-rungs"].innerHTML);
  {
    const other = rungs().find((b) => !b.disabled);
    const label = other.textContent;
    const before2 = registry["hint-body"].innerHTML;
    // The standing question is swapped for the new one, not kept: a choice or
    // pairs question draws its options in the panel, a tap-in-the-clue question
    // draws none there, so the question's own size may fall across a switch. What
    // must not shrink is everything settled above it (verdicts, rungs), and the
    // question always goes last in the body. Text, not markup: the switch moves
    // the hint-focus wrapper from the verdict to the new question and drops the
    // verdict's "fresh" class, ~33 characters of tags with nothing taken away
    // (run 41158582032).
    // Tags stripped to a fixed point (one pass can leave a tag the strip itself
    // joined up: code-scanning alert 54).
    const untag = (h) => { let was; do { was = h; h = h.replace(/<[^>]*>/g, ""); } while (h !== was); return h; };
    const settled = (h) => untag(kept(h).replace(/(<div id="hint-focus">)?<div class="hint-step guess"[\s\S]*$/, ""));
    const grew = settled(before2).length;
    other.onclick();
    const after2 = registry["hint-body"].innerHTML;
    assert(settled(after2).length >= grew, "the panel still only grows across a switch: " + label
      + " (" + grew + " -> " + settled(after2).length + ")\nbefore: " + before2 + "\nafter: " + after2);
    // The rung the solver walked away from was never answered, so nothing new
    // may be marked as worked out on the way past.
    const won = (h) => (h.match(/hint-step won/g) || []).length;
    assert(won(after2) === won(before2),
      `an abandoned question earns nothing: ${won(before2)} -> ${won(after2)} on ${label}`);
    assert(registry["hint-rungs"].children.length > 0,
      "and the ladder row is still there after the switch");
  }
}

// --- a save with the blocks rung shown and no count reveals nothing extra ---
// A save can have "blocks" in hintsShown with no count to say how far it got —
// one from before the rung was paced, or one a sync merge damaged. piecesShown()
// cannot tell them apart and must not act as if it can: either way, the right
// read is that nothing beyond what is already implied has been shown.
{
  const puzzles = global.window.CRYPTIC_PUZZLES;
  let target = null;
  for (const id of Object.keys(puzzles).sort()) {
    for (const e of puzzles[id].entries || []) {
      const a = e.annotation;
      if (!a || a.redo) continue;  // a clue flagged for redo has no blocks rung to show
      if ((a.blocks || []).length >= 2 && (a.blocks || []).some((b) => b.gives)) {
        target = { id, e };
        break;
      }
    }
    if (target) break;
  }
  if (shape("a multi-piece blocks rung to damage", target)) {
    const { id, e } = target;
    const key = "ct:" + id;
    const kept = storage[key];
    // hintsShown says the rung was opened; blocksAt says nothing at all.
    storage[key] = JSON.stringify({ hintsShown: { [entryId(e)]: ["blocks"] }, updated: Date.now() });

    registry["btn-picker"].onclick();
    const li = pickerRowFor(id);
    assert(li, `the picker can reopen puzzle ${puzzles[id].number} to reload the damaged save`);
    if (li) {
      li.children[0].onclick();
      registry["clue-" + entryId(e)].listeners.click[0]();
      const html = registry["hint-body"].innerHTML;
      // The question standing on the first piece names its own letters in its
      // prompt ("Which words give the N-letter piece?"): that is the ask, not a piece handed
      // over. Nothing else on the panel may carry a piece, bar one the clue has no
      // words for (a letter supplied or dropped): it is free with the rung
      // (pieceFree), having nothing to point at, and its line names no words.
      const wordless = APP_BLOCKS.buildingBlocks(e.annotation).filter((b) => b.gives && !b.clueFragment).length;
      assert(piecesTold(html).free <= wordless && !piecesTold(html).sold,
        `${id} ${entryId(e)}: a rung shown with no blocksAt count reveals no pieces on reload, not every piece: `
          + html.slice(0, 3000));
    }

    if (kept === undefined) delete storage[key]; else storage[key] = kept;
  }
}

// --- a run of words is one gesture, and a settled word is not a choice ---
// Two things asked for on the same screen. Dragging across the words picks
// the run under the finger, because a definition IS a run and four taps is four
// chances to be interrupted. And a word an earlier rung already named cannot be
// offered as an answer to the next one: it is on the screen as fact, so letting
// it be picked means marking someone wrong for reading.
{
  const puzzles = global.window.CRYPTIC_PUZZLES;
  // Definition at the front, indicators somewhere else, so the test can name the
  // definition's buttons without a second copy of the span matcher.
  let found = null;
  for (const id of Object.keys(puzzles).sort()) {
    for (const e of puzzles[id].entries || []) {
      const a = e.annotation;
      const defs = defTexts(a);
      if (defs.length !== 1 || !(a.indicators || []).length) continue;
      const def = defs[0];
      if (!clueText(e).startsWith(def) || !/\s/.test(clueText(e)[def.length] || "")) continue;
      const words = def.trim().split(/\s+/).length;
      const all = clueText(e).replace(/\s*\([^()]*\)\s*$/, "").split(/\s+/).length;
      // Two words at least, or there is no run to drag across; and never the
      // whole clue, which guessAsk refuses to make a question of.
      if (words < 2 || words >= all) continue;
      if ((a.indicators || []).some((t) => def.includes(t.text))) continue;
      found = { id, e, words, all };
      break;
    }
    if (found) break;
  }
  assert(found, "some clue opens with a two-word definition and has an indicator");

  const open = () => {
    registry["btn-picker"].onclick();
    const li = pickerRowFor(found.id);
    assert(li, "picker finds the puzzle to drag on");
    li.children[0].onclick();
    registry["reset-puzzle"].onclick();
    registry["clue-" + entryId(found.e)].listeners.click[0]();
  };
  const rung = (re) => registry["hint-rungs"].children.find(
    (b) => re.test(b.textContent || "") && !b.disabled);
  const fire = (type, ev) => (docListeners[type] || []).forEach((f) => f(ev));
  // The harness lays the words out one x apart on y=0 — see elementFromPoint.
  const dragAcross = (from, to) => {
    registry["gw-" + from].listeners.pointerdown[0]({});
    fire("pointermove", { clientX: to, clientY: 0 });
    fire("pointerup", {});
  };
  const onNow = () => (panelHTML().match(/class="gw on"/g) || []).length;

  // Drag the definition's run in one gesture.
  open();
  rung(/definition/i).onclick();
  dragAcross(0, found.words - 1);
  assert(onNow() === found.words,
    `a drag picks every word it crossed and no others: ${registry["hint-body"].innerHTML}`);
  assert(registry["hint-body"].innerHTML.includes(">Lock in \u201C"), "and turns the help button to Lock in");
  registry["guess-tell"].onclick();
  assert(registry["hint-body"].innerHTML.includes("guess-verdict right"),
    "so the run can be the whole answer: " + registry["hint-body"].innerHTML);

  // A tap is still a tap: pointerdown and pointerup on the same word must toggle
  // rather than be swallowed as the tail of a drag.
  open();
  rung(/definition/i).onclick();
  registry["gw-0"].listeners.pointerdown[0]({});
  fire("pointermove", { clientX: 0, clientY: 0 });
  fire("pointerup", {});
  registry["gw-0"].onclick();
  // Read off the elements, not the panel's HTML. A tap repaints the words where
  // they stand and rebuilds nothing, so the string the panel was last built from
  // still describes the moment before the tap. In a browser the class attribute
  // and innerHTML are one fact; in this DOM they are two, and the class is the
  // one a tap writes.
  assert(registry["gw-0"].classList.contains("on")
         && !registry["gw-1"].classList.contains("on")
         && registry["hint-body"].innerHTML.includes(">Lock in \u201C"),
    "a tap that never left the word still toggles it, and only it: "
    + registry["gw-0"].className + " / " + registry["gw-1"].className
    + " / button: " + registry["hint-body"].innerHTML);

  // Settled words: take the definition, then be asked about the indicators.
  open();
  rung(/definition/i).onclick();
  registry["guess-tell"].onclick();
  const ind = rung(/indicator/i);
  assert(ind, "the indicators rung is offered next: " + registry["hint-rungs"].innerHTML);
  ind.onclick();
  const html = registry["hint-body"].innerHTML;
  if (html.includes("guess-clue")) {
    const asked = html.slice(html.indexOf("guess-clue"));
    assert((asked.match(/class="gw known"/g) || []).length === found.words,
      "every word the definition rung named is marked as already known: " + asked);
    for (let i = 0; i < found.words; i++) {
      assert(!asked.includes(`id="gw-${i}"`),
        `and word ${i} is not a button to be marked wrong for: ` + asked);
    }
    assert(/id="gw-\d+"/.test(asked), "while the rest of the clue is still in play: " + asked);
  } else {
    // Legitimate: with the definition settled, what was left may BE the answer,
    // and a question answerable by elimination is not asked at all.
    assert(html.includes("hint-step"), "or the question is dropped, not broken: " + html);
  }
}
