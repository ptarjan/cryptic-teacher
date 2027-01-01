/* The type rung's formula skeleton adds up, on every annotated clue.

   formulaOf (app.js) draws the answer as chips joined by operations:
   "definition (5) = hidden in as written 9 + as written 4". Each chip carries
   its letter count, so the line is arithmetic a solver can check, and Paul
   reported one that was not: a 9 and a 4 "added" to make a 5, the operation
   that takes letters out dropped. This evaluates every clue's formula as
   arithmetic over letter counts — what each operation can do to the count of
   what it is applied to — and fails on any whose answer length it cannot reach.

   An operation that keeps the count (anagram, reversal) keeps it; one that
   picks letters out (hidden, first letter, a cut of "some letters") gives
   anything from one letter to all of them; a sound, a swap or an unnamed
   operation could give any count, so it never fails a clue. A chip with no
   count (its piece gives nothing) makes the line unknowable, and it is skipped.

   Usage: node tests/test_formula_math.js [--list] [--out redo.json]
   (--list prints every failure; --out writes the bad-data clues as re-annotation rows)

   CT_FORMULA_PASSES=file (tests.yml): the shims whose every formula added up, by the md5 of
   their bytes, under a key of the code that says so (the modules of the app this file runs, appCode(),
   and this file: keyed on all of the app, each app push checked all ~104,000 again). One in
   it is counted, not read clue by clue again; one with a fault of either kind never is. */
"use strict";
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");

const ROOT = path.join(__dirname, "..");
const { app } = require("./_app.js");

// The app's own formulaOf and the helpers it calls, once `ready`. The puzzle open in the app is S.P there: what a
// square may hold (hasSymbols, squareChars) is asked of it.
const appFormula = {};
const ready = (async () => {
  const { S } = await app("state"), { formulaOf, builtLetters } = await app("formula"), { buildingBlocks, letterCount } = await app("blocks");
  Object.assign(appFormula, { formulaOf, builtLetters, buildingBlocks, letterCount, open: (puzzle) => { S.P = puzzle; } });
})();
// The modules that is: formula.js and every one it imports.
function appCode(file = "formula.js", seen = new Map()) {
  if (seen.has(file)) return seen;
  const text = fs.readFileSync(path.join(ROOT, "web", "app", file), "utf8");
  seen.set(file, text);
  for (const m of text.matchAll(/ from "\.\/(\w+\.js)"/g)) appCode(m[1], seen);
  return seen;
}

// The answer a clue's tree builds: the app's own rule (builtLetters in formula.js).
const built = (ann) => appFormula.builtLetters(ann);
const INF = Infinity;
// What an operation word does to the letter count [lo, hi] of what follows it.
const KEEP = new Set(["anagram of", "reversal of", "cycled", "moved letters of", "palindrome of"]);
const PICK_WORDS = new Set(["hidden in", "middle of", "outer letters of",
  "alternate letters of", "regular letters of", "selection from"]);
// A first or last pick says its count: "first letter of", "first letters of", "last 2 letters of",
// "first half of"; or, with none it can truthfully say, "some letters of".
const PICK = { has: (w) => PICK_WORDS.has(w) || w === "some letters of"
  || /^(?:first|last)(?:(?: \d+)? letters?| half) of$/.test(w) };
const opRange = (word, [lo, hi]) => {
  if (KEEP.has(word)) return [lo, hi];
  if (PICK.has(word)) return [Math.min(1, lo), hi];
  return [0, INF];
};
// The letters a cut phrase ("− last letter", "− 2 from the front and 1 from the back") takes.
const cutRange = (s) => {
  if (/some letters/.test(s)) return [1, INF];
  const m = /^− (\d+) from the front and (\d+) from the back$/.exec(s);
  if (m) return [+m[1] + +m[2], +m[1] + +m[2]];
  if (/^− first and last letters$/.test(s)) return [2, 2];
  const n = /^− (?:(\d+) )?[a-z ]*letters?$/.exec(s);
  if (n) return n[1] ? [+n[1], +n[1]] : [1, 1];
  return null;
};
// A letter the clue gives no words to: "letter", or "lost letter" where the answer loses it (lostParts).
const TERM_LETTERS = /^(?:(\d+) )?(?:lost )?letters?$/;

// The type rung's picture of a formula: a word told only once its chips are
// out (formulaOf's `when`) reads as its blank, and an empty blank is nothing.
const blank = (parts) => parts.map((p) => (p && typeof p === "object" ? p.hide : p)).filter((p) => p !== "");
const SEPS = ["(", ")", "+", "−", "inside", "with", "for", "moved", "and"];

// [lo, hi] for a formula's parts, or null when a chip has no count. An
// operation word applies to the one term after it (a chip, or a bracket), the
// way a function binds tighter than "+": "A + anagram of ( B + C )".
function evaluate(parts, counts) {
  parts = blank(parts);
  let i = 0;
  const seq = () => {
    let acc = term();
    if (!acc) return null;
    while (i < parts.length && parts[i] !== ")") {
      const sep = parts[i];
      if (typeof sep === "string" && sep.startsWith("− ")) {
        i++;
        const c = cutRange(sep);
        if (!c) return null;
        acc = [Math.max(0, acc[0] - c[1]), acc[1] - c[0]];
        continue;
      }
      i++;
      const b = term();
      if (!b) return null;
      // "A with B moved": B's letters are A's own, so the count stays A's.
      if (sep === "with" && parts[i] === "moved") { i++; continue; }
      // "A with B for C": C's letters out, B's in.
      if (sep === "with" && parts[i] === "for") {
        i++;
        const c = term();
        if (!c) return null;
        acc = [Math.max(0, acc[0] + b[0] - c[1]), acc[1] + b[1] - c[0]];
        continue;
      }
      if (sep === "+" || sep === "inside" || sep === "and") acc = [acc[0] + b[0], acc[1] + b[1]];
      else if (sep === "−") acc = [Math.max(0, acc[0] - b[1]), acc[1] - b[0]];
      else return null;
    }
    return acc;
  };
  const term = () => {
    const t = parts[i++];
    if (typeof t === "number") return counts[t] ? [counts[t], counts[t]] : null;
    if (t === "(") {
      const r = seq();
      if (parts[i++] !== ")") return null;
      return r;
    }
    const m = typeof t === "string" && TERM_LETTERS.exec(t);
    if (m) return [m[1] ? +m[1] : 1, m[1] ? +m[1] : 1];
    if (typeof t !== "string" || SEPS.includes(t) || t.startsWith("− ")) return null;
    // "made from A and B": pieces with no operation to say how, any count at all.
    if (t === "made from") return seq() && [0, INF];
    const acc = term();
    if (!acc) return null;
    // A pick from a pick ("middle of middle of selection 2", a word stripped twice): the chip
    // counts the innermost pick's letters, which the outer pick does not bound.
    if (PICK.has(t) && acc.picked) return Object.assign([Math.min(1, acc[0]), INF], { picked: true });
    const got = opRange(t, acc);
    return PICK.has(t) ? Object.assign([...got], { picked: true }) : got;
  };
  const r = seq();
  return i === parts.length ? r : null;
}

// The words of a formula as the rung prints them, for messages.
const formulaText = (f) => `${f.lead} ${blank(f.parts).map((p) => (typeof p === "number" ? f.chips[p] : p)).join(" ")}`;

// Why a clue's formula does not add up, or null when it does (or cannot be told).
function mathFault(ann) {
  if (!ann || !ann.answer) return null;
  const blocks = appFormula.buildingBlocks(ann);
  if (!blocks.length) return null;
  const f = appFormula.formulaOf(ann, blocks);
  const counts = blocks.map((b) => appFormula.letterCount(b.gives));
  if (counts.some((n) => !n)) return null;
  const want = appFormula.letterCount(built(ann));
  // A word masked because it is the answer ("inside" for LOOK INSIDE) is no
  // operation this can read; the line is left untold rather than called wrong.
  if (blank(f.parts).some((p) => typeof p === "string" && p.includes("\u2026"))) return null;
  const r = evaluate(f.parts, counts);
  if (!r) return { text: formulaText(f), why: "unreadable" };
  if (want < r[0] || want > r[1]) return { text: formulaText(f), why: `${r[0]}..${r[1]}` };
  return null;
}

// Every puzzle the app can open, as the app gets it: the generated shims
// (puzzles/<id>.js, built by fetch_puzzle.py --reindex) hold each clue's view,
// blocks included, which the stored puzzle files do not.
function* shims(slice) {
  const dir = path.join(ROOT, "puzzles");
  const all = fs.readdirSync(dir).filter((n) => /^[a-z0-9]+-[^/]*\.js$/i.test(n));
  // slice [i, n]: this process takes every n-th shim from i (every shim when absent).
  const names = slice ? all.filter((_, k) => k % slice[1] === slice[0]) : all;
  if (!all.length) throw new Error("no puzzle shims in puzzles/: run python3 tools/fetch_puzzle.py --reindex");
  for (const n of names) {
    const src = fs.readFileSync(path.join(dir, n));
    // Only an annotated clue (blocks) or a "Put together" line (assembly.pieces) is checked below:
    // a shim holding neither cannot fail, so it is not evaluated.
    if (src.includes("blocks") || src.includes("pieces")) yield src;
  }
}
function puzzlesOf(src) {
  const window = { CRYPTIC_PUZZLES: {} };
  new Function("window", src.toString("utf8"))(window);
  return Object.values(window.CRYPTIC_PUZZLES);
}

// The standing passes: { key, passed: { md5 of a shim: its clues with blocks } }, none when the code moved.
const PASSES = process.env.CT_FORMULA_PASSES;
const md5 = (x) => crypto.createHash("md5").update(x).digest("hex");
const passKey = () => md5([...appCode().values()].join("\0") + "\0" + fs.readFileSync(__filename, "utf8"));
function readPasses(file, key) {
  try {
    const held = JSON.parse(fs.readFileSync(file, "utf8"));
    if (held.key === key) return new Map(Object.entries(held.passed));
  } catch (e) { /* none yet, or cut off: every shim is checked */ }
  return new Map();
}

// Whether a tree holds a step filed without being checked (`unchecked`): its
// pieces need not make the answer at all, so its formula cannot add up. Those
// are the annotation's fault, listed for re-annotation, not the formula's.
const unchecked = (n) => !!n && (!!n.unchecked || (n.parts || []).some(unchecked));

// The letter count [lo, hi] the wordplay tree itself can give, read off the
// tree and the blocks, not the formula. When it cannot reach the answer's
// length the tree does not build the answer (a themed grid that adds a letter
// to every answer, a misread grid answer): bad data for re-annotation, which
// no formula can make add up, so it is reported and never fails the check.
const SELECTS = new Set(["first", "last", "middle", "outer", "alternate", "regular", "nth", "hidden"]);
const SUMS = new Set(["charade", "container", "anagram", "reversal", "cycling", "palindrome"]);
function treeRange(n, blocks) {
  const count = (s) => appFormula.letterCount(s);
  if (!n) return [0, INF];
  if (!n.op) {
    if (typeof n.gives === "string") return [count(n.gives), count(n.gives)];
    return "words" in n ? [count(n.words), count(n.words)] : [0, INF];
  }
  if (typeof n.gives === "string") return [count(n.gives), count(n.gives)];
  const parts = n.parts || [];
  const kids = parts.map((p) => treeRange(p, blocks));
  const sum = (ks) => ks.reduce((t, k) => [t[0] + k[0], t[1] + k[1]], [0, 0]);
  if (SUMS.has(n.op)) return sum(kids);
  if (n.op === "move") return kids[0] || [0, INF];
  if ((n.op === "deletion" || n.op === "composite") && kids.length > 1) {
    const w = kids[0], c = sum(kids.slice(1));
    return [Math.max(0, w[0] - c[1]), w[1] - c[0]];
  }
  if (SELECTS.has(n.op)) {
    // A pick from clue phrases is their blocks, which hold the letters picked.
    const picked = parts.map((leaf) => !leaf.op &&
      blocks.find((x) => x.clueFragment === leaf.words && x.gives && (x.select || n.op === "hidden")));
    if (parts.length && picked.every(Boolean)) {
      const k = picked.reduce((t, b) => t + count(b.gives), 0);
      return [k, k];
    }
    const s = sum(kids);
    // a pick of a pick: the inner pick's letters do not bound the outer one's (see evaluate)
    return [Math.min(1, s[0]), parts.some((q) => SELECTS.has(q.op)) ? INF : s[1]];
  }
  return [0, INF];
}
const treeMissesAnswer = (ann) => {
  const r = treeRange(ann.wordplay, ann.blocks || []);
  const want = appFormula.letterCount(built(ann));
  return want < r[0] || want > r[1];
};

// Displayed pieces joined must be the answer's letters, whatever the spacing.
const lettersOf = (x) => String(x).toUpperCase().replace(/[^\p{L}]/gu, "");
const piecesAddUp = (pieces, answer) => lettersOf(pieces.join("")) === lettersOf(answer);

// Paul's report (azed-2081 7A): a composite anagram drawn as "9 + 4" for a 5.
function fixtures() {
  const molar = { answer: "MOLAR", type: ["composite_anagram"], definitions: [{ text: "this —— possibly" }],
    wordplay: { op: "composite", parts: [{ words: "toil harms" }, { words: "this" }] },
    blocks: [{ clueFragment: "toil harms", gives: "TOILHARMS" }, { clueFragment: "this", gives: "THIS" }] };
  const f = appFormula.formulaOf(molar, appFormula.buildingBlocks(molar));
  const text = formulaText(f);
  const bad = [];
  if (mathFault(molar)) bad.push("azed-2081 7A does not add up: " + text);
  if (text !== "definition (5) = anagram of ( as written 9 − as written 4 )") bad.push("azed-2081 7A reads: " + text);
  // Accented letters are letters: MAÑANA is six.
  // The /learn/ and puzzle-page bug: SAN + C + DAL spelt SANCDAL, not SCANDAL.
  if (piecesAddUp(["SAN", "C", "DAL"], "SCANDAL") || !piecesAddUp(["S", "C", "ANDAL"], "SCANDAL")) bad.push("piecesAddUp is wrong");
  if (appFormula.letterCount("MAÑANA") !== 6) bad.push("MAÑANA counts " + appFormula.letterCount("MAÑANA"));
  // A clue that runs from the answer writes the letters it loses bare: each counts toward the answer (telegraph-3330 28A).
  for (const [answer, lost, kept, told] of [["GRIME", "G", "RIME", "lost letter"], ["CHAIR", "CH", "AIR", "2 lost letters"]]) {
    const ann = { answer, answerIsThis: true, type: ["deletion", "charade"], definitions: [{ text: "not until" }],
      wordplay: { op: "charade", parts: [{ gives: lost }, { words: "snowwhite", gives: kept }] },
      blocks: [{ clueFragment: "snowwhite", gives: kept }] };
    const text = formulaText(appFormula.formulaOf(ann, appFormula.buildingBlocks(ann)));
    if (mathFault(ann) || text !== `definition (5) = ${told} + synonym ${kept.length}`) bad.push("lost-letter clue reads: " + text);
  }
  // listener-2415 38-down: LNER with A for E builds the entered LNAR; the grid holds
  // LNAR already, so the line counts four letters and has no "then deletion" tail.
  const lnar = { answer: "LNAR", type: ["charade"], definitions: [{ text: "Old silver" }],
    wordplay: { op: "substitution", parts: [{ words: "railway" }, { words: "afore" }] },
    blocks: [{ clueFragment: "railway", gives: "LNER" }, { clueFragment: "afore", gives: "A" }],
    alteration: { from: "LUNAR", steps: [{ op: "deletion" }], builds: "entered" }, entered: "LNAR" };
  const lf = appFormula.formulaOf(lnar, appFormula.buildingBlocks(lnar));
  if (appFormula.builtLetters(lnar) !== "LNAR" || !lf.lead.startsWith("grid entry (4) =") || lf.after) bad.push("builds-entered clue reads: " + formulaText(lf) + " / " + lf.after);
  if (appFormula.builtLetters({ ...lnar, alteration: { from: "LUNAR", steps: [] } }) !== "LUNAR") bad.push("builtLetters ignores alteration.from");
  // listener-2892 11-down: SWELLS with WE turned about builds SEWLLS, which is SEAWALLS less its As; the entry is that backwards.
  const turned = { answer: "SEAWALLS", type: ["reversal"], definitions: [{ text: "Coastal defences" }],
    wordplay: { op: "reversal", words: "surges", gives: "SEWLLS" }, blocks: [{ clueFragment: "surges", gives: "SEWLLS" }], entered: "SLLWES",
    alteration: { from: "SEAWALLS", steps: [{ op: "deletion", gives: "SEWLLS" }, { op: "reversal", gives: "SLLWES" }], builds: "beforeReversal" } };
  const tf = appFormula.formulaOf(turned, appFormula.buildingBlocks(turned));
  if (appFormula.builtLetters(turned) !== "SEWLLS" || tf.lead !== "altered answer (6) =" || tf.after !== "then reversal \u2192 grid entry (6)") bad.push("builds-beforeReversal clue reads: " + formulaText(tf) + " / " + tf.after);
  return bad;
}

// Every clue of one shim: { clues, failures, badData }.
function checkShim(src) {
  const failures = [];
  const badData = [];
  let clues = 0;
  for (const p of puzzlesOf(src)) {
    appFormula.open(p);
    for (const e of p.entries || []) {
      // The pieces a puzzle page prints as "Put together: A + B + C = ANSWER"
      // (build_seo_pages.clue_html reads assembly.pieces): they spell the answer.
      const asm = e.annotation && e.annotation.assembly;
      if (asm && asm.pieces && !piecesAddUp(asm.pieces, built(e.annotation))) {
        failures.push({ id: p.id, entry: `${e.number}-${e.direction}`, why: `pieces ${asm.pieces.join(" + ")} do not spell ${built(e.annotation)}` });
      }
      if (!e.annotation || !(e.annotation.blocks || []).length) continue;
      clues++;
      const ann = e.alteration ? { ...e.annotation, alteration: e.alteration, entered: e.solution } : e.annotation;
      const fault = mathFault(ann);
      if (!fault) continue;
      const row = { id: p.id, entry: `${e.number}-${e.direction}`, clue: (e.clue || {}).text, answer: ann.answer, built: built(ann),
        op: (ann.wordplay || {}).op || "-", ...fault };
      (unchecked(ann.wordplay) || treeMissesAnswer(ann) ? badData : failures).push(row);
    }
  }
  appFormula.open(null);
  return { clues, failures, badData };
}

// One slice of the shims: { clues, failures, badData, passed: { md5: clues } of the clean ones, fresh: how many were checked }.
function checkSlice(slice) {
  const held = PASSES ? readPasses(PASSES, passKey()) : new Map();
  const all = { clues: 0, failures: [], badData: [], passed: {}, fresh: 0 };
  for (const src of shims(slice)) {
    const id = PASSES && md5(src);
    if (held.has(id)) {
      all.clues += all.passed[id] = held.get(id);
      continue;
    }
    const got = checkShim(src);
    all.fresh++;
    all.clues += got.clues;
    all.failures.push(...got.failures);
    all.badData.push(...got.badData);
    if (PASSES && !got.failures.length && !got.badData.length) all.passed[id] = got.clues;
  }
  return all;
}

// The shims are read in SLICES child processes (one per core, at most 4), each the
// whole check on every SLICES-th shim; the parent adds their results up. A child
// is this same file with --slice i/n, printing its result as one JSON line.
const SLICES = Math.min(4, require("os").cpus().length);
function runSlices() {
  const { spawn } = require("child_process");
  return Promise.all(Array.from({ length: SLICES }, (_, i) => new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [__filename, `--slice=${i}/${SLICES}`], { stdio: ["ignore", "pipe", "inherit"] });
    let out = "";
    child.stdout.on("data", (d) => { out += d; });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code !== 0) return reject(new Error(`slice ${i}/${SLICES} exited ${code}`));
      resolve(JSON.parse(out));
    });
  })));
}

const sliceArg = process.argv.find((a) => a.startsWith("--slice="));
if (require.main === module && sliceArg) {
  const [i, n] = sliceArg.slice("--slice=".length).split("/").map(Number);
  ready.then(() => process.stdout.write(JSON.stringify(checkSlice([i, n]))));
} else if (require.main === module) {
  const list = process.argv.includes("--list");
  const t0 = Date.now();
  process.exitCode = 1;   // until the verdict below
  ready.then(runSlices).then((parts) => {
  const failures = fixtures().map((why) => ({ why }));
  const badData = [];
  let clues = 0, fresh = 0;
  if (PASSES) {
    fs.mkdirSync(path.dirname(PASSES), { recursive: true });
    fs.writeFileSync(PASSES, JSON.stringify({ key: passKey(), passed: Object.assign({}, ...parts.map((p) => p.passed)) }));
  }
  for (const part of parts) {
    fresh += part.fresh;
    clues += part.clues;
    failures.push(...part.failures);
    badData.push(...part.badData);
  }
  if (!clues) failures.push({ why: "no clue with blocks was found: did the shim skip (shims() in this file) or the shim format change?" });
  if (list) for (const f of failures.concat(badData)) console.log(JSON.stringify(f));
  // --out <file>: the bad-data clues as re-annotation rows, the shape of
  // tools/data/shape_reannotate.json ({id: "<puzzle>#<number><a|d>", reason}).
  const out = process.argv.indexOf("--out");
  if (out > 0) {
    fs.writeFileSync(process.argv[out + 1], JSON.stringify(badData.map((r) => ({
      id: `${r.id}#${r.entry.replace(/-(a|d)\w*$/, "$1")}`,
      reason: `formulaMath: the tree does not build ${r.built}: ${r.text}` })), null, 0).replace(/\},\{/g, "},\n{") + "\n");
  }
  for (const f of failures.slice(0, 20)) console.error("FAIL: " + JSON.stringify(f));
  console.error(`${clues} clues with blocks (${fresh} puzzles checked, the rest passed before): ${failures.length} formulas that do not add up, ` +
    `${badData.length} more whose trees do not build the answer, ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  process.exit(failures.length ? 1 : 0);
  }).catch((err) => { console.error("FAIL: " + err.message); process.exit(1); });
}

module.exports = { ready, piecesAddUp, mathFault, evaluate, fixtures, treeMissesAnswer, appFormula, blank };
