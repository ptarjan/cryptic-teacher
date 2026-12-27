// The clue as a sum: what each piece gives and how they are put together.
import { hasDigits, hasSymbols, squareChars } from "./text.js";
import { blockLetters, letterCount, maskAnswer, wholeWord } from "./blocks.js";
import { alterationWords, wpKnown, wpLetters, wpPickWords, wpResults } from "./walkthrough.js";

  // A block carries no role field: what it IS is read off its fields and its
  // note. The anagram's own fodder, a sound, the clue words as written (the
  // letters are the clue's own), a cut or selection from them, an abbreviation
  // the note names, else a synonym (a different word that means it).
  const role = (b, shuffled) => {
    if (b.anagramOf || shuffled.includes(wholeWord(b.gives))) return "anagram";
    if (b.soundsLike) return "sound";
    const note = b.note || "";
    if (/abbreviat|short for|symbol/i.test(note)) return "abbreviation";
    if (wholeWord(b.clueFragment) === wholeWord(b.gives)) return "as written";
    if (b.select || /\b(first|last|middle|letters?|ends?)\b/i.test(note)) return "selection";
    return "synonym";
  };

  // What each chip says: its piece's role and how many letters it gives.
  function chipsOf(ann, blocks, built) {
    const shuffled = ((ann.assembly || {}).anagrams || []).map((a) => wholeWord(a.gives));
    const chips = blocks.map((b) => {
      const n = letterCount(b.gives);
      // The role is fixed prose too: a clue whose answer is SYNONYM must not
      // wear a "synonym" chip before the walkthrough.
      return maskAnswer(role(b, shuffled), built) + (n ? ` ${n}` : "");
    });
    return chips;
  }

  // The chip whose clue words are this part's, -1 when it is not one plain clue phrase.
  const chipOf = (blocks, p) => (p && p.words ? blocks.findIndex((b) => wholeWord(b.clueFragment) === wholeWord(p.words)) : -1);
  // The letters a part of the tree gives, null when they are not known.
  const partLetters = (vals, n) => (n ? (vals.get(n) != null ? vals.get(n) : wpKnown(n)) : null);
  const plural = (k, w) => `${k === 1 ? "" : k + " "}${w}${k === 1 ? "" : "s"}`;
  // W the whole, cuts the letters each dropped piece gives, R what is left
  // (any of them may be unknown). Where they come off is read off the letters:
  // R itself when it is known, else which end of W the cut matches.
  const cutWords = (W, cuts, R) => {
    const C = cuts.every((c) => c != null) ? cuts.join("") : null;
    const k = C ? C.length : W && R ? W.length - R.length : 0;
    if (!(k > 0)) return "− some letters";
    const fits = (rest) => (R ? rest === R : true);
    if (W && cuts.length === 2 && C && W.startsWith(cuts[0]) && W.endsWith(cuts[1])
      && W.length > k && fits(W.slice(cuts[0].length, W.length - cuts[1].length))) {
      return k === 2 ? "− first and last letters" : `− ${cuts[0].length} from the front and ${cuts[1].length} from the back`;
    }
    if (W && (!R || W.length - k === R.length)) {
      const last = (!C || W.endsWith(C)) && (R ? W.slice(0, -k) === R : C && !W.startsWith(C));
      const first = (!C || W.startsWith(C)) && (R ? W.slice(k) === R : C && !W.endsWith(C));
      if (last) return `− ${plural(k, "last letter")}`;
      if (first) return `− ${plural(k, "first letter")}`;
      const m = (W.length - k) / 2;
      if (R && Number.isInteger(m) && W.slice(0, m) + W.slice(m + k) === R) return `− ${plural(k, "middle letter")}`;
    }
    return `− ${k} letter${k === 1 ? "" : "s"}`;
  };
  const OP_WORDS = { anagram: "anagram of", reversal: "reversal of", hidden: "hidden in", homophone: "sounds like",
    first: "first letter of", last: "last letter of", middle: "middle of", outer: "outer letters of",
    alternate: "alternate letters of", regular: "regular letters of", nth: "regular letters of",
    spoonerism: "spoonerism of", substitution: "swap in", cycling: "cycled", move: "moved letters of", palindrome: "palindrome of" };
  // A first or last pick says how many letters it takes (wpPickWords): "first letter of" over THIS → TH misled.
  const opWord = (node, val) => (["first", "last"].includes(node.op) && (wpPickWords(node.op, node.parts, val(node), val) || "").replace(/^the /, ""))
    || OP_WORDS[node.op] || `${node.op.replace(/_/g, " ")} of`;
  // A whole-clue op has no fodder to name: the chip already labels it, and "cryptic of" is no prose.
  const WHOLE_CLUE = ["cryptic", "rebus", "reverse", "phrase"];
  const chipless = (p, val) => p && !p.op && !p.words && val(p) != null;
  // A token told only once its pieces are out (formulaHTML): `show` then,
  // `hide` before and on the type rung's blank picture ("" prints nothing).
  // `needs` is the chips it waits on, null until the step above sets it.
  // Paul: "The math didn't put in the letters" — a letter the clue supplies,
  // the letters a cut drops and what a step makes are all concrete letters
  // once the chips around them are; only the blank picture says "letter".
  const when = (show, hide, needs) => ({ show, hide, needs: needs || null });
  // Ops whose clue words are one block that already holds the result
  // (annotation.py _blocks: a pick, a hidden run, a sound): the chip shows the
  // words picked from and the step its result, not "first letter of S".
  const PICKS = ["first", "last", "middle", "outer", "alternate", "regular", "nth", "hidden", "homophone"];

  // A part as this step prints it: bracketed where the reading needs it,
  // and once its chips are out what it makes ("→ CROS"), inside brackets
  // that appear with it when it had none of its own.
  const embed = (k, need) => {
    const y = k.yields ? `→ ${k.yields}` : "";
    if (need && k.kind !== "atom") return ["("].concat(k.toks, y ? [when(y, "", k.yNeeds)] : [], ")");
    if (y) return [when("(", "", k.yNeeds)].concat(k.toks, when(`${y} )`, "", k.yNeeds));
    return k.toks;
  };
  const term = (k) => embed(k, k.kind !== "atom");
  const plus = (ks) => [].concat(...ks.map((k, n) => (n ? ["+"] : []).concat(embed(k, k.kind === "infix"))));
  const operand = (ks) => (ks.length === 1 ? embed(ks[0], ks[0].kind === "sum" || ks[0].kind === "infix")
    : ["("].concat(plus(ks), ")"));

  // How a step's parts, already walked, are put together: {toks, kind}. `here` is what the step makes, `chips` every
  // chip under it.
  function joinStep(node, kids, val, here, chips) {
    const op = node.op;
    let toks, kind = "infix";
    // A step filed unchecked has parts whose roles were never proven (which
    // piece is cut from which, what swaps for what): only its op word is told.
    if (node.unchecked && op !== "charade") {
      toks = [opWord(node, val)].concat(operand(kids));
      kind = "prefix";
    } else if (op === "deletion" && kids.length > 1 && node.parts.slice(1).every((p) => chipless(p, val))) {
      // The letters dropped have no clue words: told by where they come off
      // and how many on the blank picture, by the letters once the whole is out.
      const cuts = node.parts.slice(1).map(val);
      toks = term(kids[0]).concat(when(`− ${cuts.join(" − ")}`, cutWords(val(node.parts[0]), cuts, here), chips));
    } else if (op === "deletion" && kids.length > 1) {
      toks = term(kids[0]).concat(...kids.slice(1).map((k) => ["−"].concat(term(k))));
    } else if (op === "container" && kids.length === 2) toks = term(kids[1]).concat("inside", term(kids[0]));
    // sub(x, OLD, NEW): x with NEW put in for OLD.
    else if (op === "substitution" && kids.length === 3) toks = term(kids[0]).concat("with", term(kids[2]), "for", term(kids[1]));
    // A composite anagram's fodder is the answer's letters plus the second
    // piece's (comp(x, y), tools/wordplay.py): the answer is the first less the second.
    else if (op === "composite" && kids.length === 2) { toks = ["anagram of", "("].concat(term(kids[0]), "−", term(kids[1]), ")"); kind = "prefix"; }
    // A move's second piece is letters of the first, moved, not letters added to it.
    else if (op === "move" && kids.length === 2) toks = term(kids[0]).concat("with", term(kids[1]), "moved");
    else if (op === "charade" || op === "composite" || WHOLE_CLUE.includes(op)) {
      toks = plus(kids);
      kind = kids.length === 1 ? kids[0].kind : "sum";
    } else {
      toks = [opWord(node, val)].concat(operand(kids));
      kind = "prefix";
    }
    return { toks, kind };
  }

  // The step's own clue words, for the chips that already hold its result (PICKS).
  function fillPicked(w, node, kids) {
    node.parts.forEach((leaf, n) => {
      const i = kids[n].toks.length === 1 && typeof kids[n].toks[0] === "number" ? kids[n].toks[0] : -1;
      const src = node.op === "hidden" ? wpLetters(leaf.words) : wpKnown(leaf);
      if (i >= 0 && src && src !== wholeWord(w.blocks[i].gives)) w.fillOf[i] = src;
    });
  }

  // A part with no parts of its own: its chip, or a letter told by its count.
  function walkLeaf(w, node) {
    const i = chipOf(w.blocks, node);
    if (i >= 0 && !w.used.has(i)) { w.used.add(i); return { toks: [i], kind: "atom", chips: [i] }; }
    // A letter the clue gives without words of its own.
    if (chipless(node, w.val)) return { toks: [when(w.val(node), plural(w.val(node).length, "letter"))], kind: "atom", chips: [] };
    return null;
  }

  // A step's reading: {toks, kind, chips, yields, yNeeds}, or null when a leaf
  // is not a chip. kind says where it needs brackets: "atom" (one chip, or
  // already bracketed), "prefix" (an op word applied to what follows, which
  // binds tighter than + as a function does), "sum" (pieces joined by +),
  // "infix" (− / inside / with … for / with … moved), which a + or another
  // op beside it would misread without brackets.
  // `w` is the clue's walk (walkTree): { blocks, built, val, used, fillOf }.
  function walkStep(w, node, top) {
    if (!node) return null;
    if (!node.op || !node.parts) return walkLeaf(w, node);
    const { val, built } = w, op = node.op;
    const here = top ? wholeWord(built) : val(node);
    const kids = node.parts.map((p) => walkStep(w, p, false));
    if (!kids.length || kids.some((k) => !k)) return null;
    const chips = [].concat(...kids.map((k) => k.chips));
    kids.forEach((k) => k.toks.forEach((t) => { if (t && typeof t === "object" && t.needs === null) t.needs = chips; }));
    const { toks, kind } = joinStep(node, kids, val, here, chips);
    // A result that is a word of the answer would only print as "…" (maskAnswer): left unsaid.
    const yields = !top && !node.unchecked && op !== "charade" && !WHOLE_CLUE.includes(op) && val(node) != null
      && maskAnswer(val(node), built) === val(node) ? val(node) : null;
    if (yields && PICKS.includes(op)) fillPicked(w, node, kids);
    // An anagram's result is its solve, which blockLetters holds back from a
    // piece: told only once every piece of the clue is out.
    return { toks, kind, chips, yields, yNeeds: op === "anagram" || op === "composite" ? w.blocks.map((_, i) => i) : chips };
  }

  // Every operation in the tree is shown (a flat "A + B + C" dropped the
  // reversal / container / anagram wrapped round some of the pieces): the
  // tree is walked, each leaf is its chip, and a nested operation is
  // bracketed. Given up (the flat reading below) when a leaf is not a chip.
  //
  // Walked whatever the number of chips, one included: "most of THANET" has
  // a single chip, and reading it as that chip alone says a six makes a five.
  // A piece with no clue words of its own — the letter a deletion drops — is
  // no chip, so it is told by where it comes off the whole and how many
  // letters it is ("− last letter"), which is what makes the counts add up.
  function walkTree(tree, blocks, built) {
    const vals = wpResults(tree, built);
    const w = { blocks, built, val: (n) => partLetters(vals, n), used: new Set(), fillOf: [] };
    const walked = tree.op && tree.parts && blocks.length ? walkStep(w, tree, true) : null;
    return walked && w.used.size === blocks.length ? { toks: walked.toks, fillOf: w.fillOf } : null;
  }

  // The chips simply joined, for a tree that cannot be walked.
  function flatParts(tree, blocks, built) {
    const all = blocks.map((_, i) => i);
    const join = (idx, sep) => idx.reduce((out, i, k) => out.concat(k ? [sep, i] : [i]), []);
    const at = (p) => chipOf(blocks, p);
    // A container reads "inner inside outer", which needs to know which chip is
    // which: found by the words each part of the tree names, and given up (the
    // chips simply joined) when a part is not one plain clue phrase.
    const outer = tree.op === "container" && blocks.length === 2 ? at((tree.parts || [])[0]) : -1;
    const inner = tree.op === "container" && blocks.length === 2 ? at((tree.parts || [])[1]) : -1;
    // A deletion reads "whole − cut" the same way: joined with "+" it says
    // the letters taken out are added (WANDER + N for WADER).
    const whole = tree.op === "deletion" && blocks.length === 2 ? at((tree.parts || [])[0]) : -1;
    const cut = tree.op === "deletion" && blocks.length === 2 ? at((tree.parts || [])[1]) : -1;
    // Only the operations the family line has already named. "Anagram" and "the
    // answer is built from pieces, one inside another" are said by the rung
    // above this; "reversal of" or "hidden in" would pick one member out of a
    // family it deliberately leaves whole (the precise type is the blocks
    // rung's), so those formulas are just their pieces.
    const head = { anagram: "anagram of" }[tree.op];
    // Pieces whose counts do not sum to the answer's, with no walkable tree to
    // say what else happens to them, are only "made from" each other: "+" would claim
    // SPACE + S is PACE.
    const sums = blocks.reduce((t, b) => t + letterCount(b.gives), 0) === letterCount(built);
    return outer >= 0 && inner >= 0 && outer !== inner ? [inner, "inside", outer]
      : whole >= 0 && cut >= 0 && whole !== cut ? [whole, "−", cut]
      : !sums ? ["made from"].concat(join(all, "and"))
      : head && all.length > 1 ? [head, "("].concat(join(all, "+"), ")")
      : (head ? [head] : []).concat(join(all, "+"));
  }

  // `fillOf`: the letters a walked tree's picks are taken from (fillPicked).
  function fillsOf(ann, blocks, built, fillOf) {
    // What a chip reads once its piece is out: the letters the piece gives
    // (blockLetters, so withheld ones stay withheld), else the clue words.
    // A piece whose letters are its own words ("corps" giving CORPS) shows them as
    // letters, not as the clue's lower-case words; the answer itself stays withheld.
    const own = (b) => (b.gives && wholeWord(b.gives) === wholeWord(b.clueFragment) && wholeWord(b.gives) !== wholeWord(built)
      ? wholeWord(b.gives) : "");
    return blocks.map((b, i) => fillOf[i] || blockLetters(ann, b) || own(b) || b.clueFragment || "?");
  }

  // The clue's formula as a skeleton, for the type rung: what the answer is made
  // of with every piece blank. A chip names a piece's ROLE and its letter count
  // and nothing else; what it stands for is the blocks rung's to say, and the
  // solver takes it by tapping. `parts` is read left to right: a string is a
  // word of the formula, a number is the index of a chip, which is also the
  // index of that piece in the blocks rung. The counts come off `gives`, which
  // blockLetters may withhold from the rung but which the solver is entitled to
  // the LENGTH of — a hidden word's single piece is the answer's own length.
  export function formulaOf(ann, blocks) {
    // The pieces total what the clue itself solves to: where the grid holds an
    // altered entry (alteration), that is alteration.from, not the entered letters.
    const built = builtLetters(ann);
    const entered = builtEntered(ann);
    const tree = ann.wordplay || {};
    const walked = walkTree(tree, blocks, built);
    const parts = walked ? walked.toks : flatParts(tree, blocks, built);
    // A wordplay that builds the entered form counts the grid entry's letters, which are
    // not the length of the word the definition defines.
    const lead = (entered ? "grid entry" : (ann.definitions || []).length && !ann.definedByPreamble ? "definition" : "answer")
      + ` (${letterCount(built)}) =`;
    // The step from the built answer to the grid entry, said by its length only.
    const after = ann.alteration && !entered && ann.entered && wholeWord(ann.entered) !== wholeWord(built)
      ? `then ${(ann.alteration.steps || []).map((x) => alterationWords(x.op)).join(", ") || "altered"} \u2192 grid entry (${hasSymbols() || hasDigits() ? squareChars(ann.entered).length : letterCount(ann.entered)})` : "";
    const masked = (p) => (typeof p === "string" ? maskAnswer(p, built)
      : typeof p === "object" ? { ...p, show: maskAnswer(p.show, built), hide: maskAnswer(p.hide, built) } : p);
    return { after, lead: maskAnswer(lead, built), parts: parts.map(masked), chips: chipsOf(ann, blocks, built),
             fills: fillsOf(ann, blocks, built, walked ? walked.fillOf : []) };
  }

  // The letters the clue's wordplay builds (the same rule as wordplay_letters in
  // tools/annotation.py): `alteration.from` where the preamble alters answers before
  // entry, unless the alteration says it `builds: "entered"`, then the answer.
  function builtEntered(ann) {
    return !!(ann.alteration && ann.alteration.builds === "entered");
  }
  export function builtLetters(ann) {
    const alt = ann.alteration;
    return (alt && alt.from && !builtEntered(ann) && alt.from) || ann.answer;
  }
