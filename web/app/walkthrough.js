import { S } from "./state.js";
import { lettered, spokenName } from "./entry.js";
import { esc, escClue, hasDigits, hasFlats, hasClashNumbers, hasSharedSigns, hasSymbols, LIST_SEP, ownLetters } from "./text.js";

  // ---------- the walkthrough's steps, read off the wordplay tree ----------
  // Every step is listed from the tree: each part's words and what they give, each operation's indicator and what
  // it does to which pieces, ending in the answer. Letters a node does not store (the shuffle of an anagram, the
  // outer of a container) are worked out here from its siblings and the answer; where that has two readings the
  // step shows no result.
  const WP_FUNCTION_WORDS = new Set(["a", "an", "the", "of", "to", "for", "and", "with", "by", "in", "on", "as",
    "at", "is", "are", "was", "be", "has", "from", "that", "it", "its", "this"]);
  const WP_ADJACENT = ["anagram", "reversal", "hidden"];
  const WP_PICK = { first: "the first letter of", last: "the last letter of", middle: "the middle of",
    outer: "the outer letters of", alternate: "alternate letters of", regular: "regularly spaced letters of",
    nth: "regularly spaced letters of" };
  export const wpLetters = (s) => String(s || "").normalize("NFD").replace(/[^A-Za-z]/g, "").toUpperCase() || ownLetters(s);
  const wpSorted = (s) => s.split("").sort().join("");
  // What a pick takes, with its count when it is a first or last pick: a lone letter "the first letter of", one from
  // each word (or from some of them, in order) "the first letters of", half the letters "the first half of" (an odd
  // length rounds either way), another stretch "the first 3 letters of". The same rule as pick_count in
  // tools/annotation.py. The count is read off the letters it gives and what it picks from (`known(part)`, the
  // letters a part gives; a plain leaf's own words). Letters that are no opening (closing) stretch get only "some
  // letters of". With no letters given, or for any other pick, its fixed words.
  export function wpPickWords(op, parts, gives, known) {
    const g = wpLetters(gives);
    if ((op !== "first" && op !== "last") || !g) return WP_PICK[op] || null;
    if (g.length === 1) return `the ${op} letter of`;
    const kn = known || wpKnown;
    // A plain leaf, or one naming its own pick, picks from its clue words, each of which can give its own letter;
    // any other part picks from the letters it gives.
    const words = (p) => p && !p.op && "words" in p && (typeof p.gives !== "string" || p.select
      || wpLetters(p.gives) === wpLetters(p.words));
    const srcs = [].concat(...(parts || []).map((p) => (words(p)
      ? String(p.words).split(/[\s\-–—/]+/).map(wpLetters).filter(Boolean) : [(p && kn(p)) || ""])));
    const ends = srcs.map((s) => (op === "first" ? s.slice(0, 1) : s.slice(-1)));
    if (srcs.length > 1 && ends.join("") === g) return `the ${op} letters of`;
    // One from each of some of the words, in order (a link word skipped: CT from "coins and tenners").
    let at = 0;
    if (g.length < srcs.length && [...g].every((c) => { at = ends.indexOf(c, at) + 1; return at > 0; })) {
      return `the ${op} letters of`;
    }
    if (parts && parts.length === 1 && srcs.some((s) => !s)) return `the ${op} ${g.length} letters of`;
    const whole = srcs.join("");
    // The words without, then with, a possessive 's, as tools/wordplay.py reads them.
    const bare = words((parts || [])[0]) && parts.length === 1
      ? wpLetters(String(parts[0].words).split(/[\s\-–—/]+/).map((w) => w.replace(/['’]s$/, "")).join(""))
      : whole;
    for (const s of [bare, whole]) {
      if (s !== g && (op === "first" ? s.startsWith(g) : s.endsWith(g))) {
        const half = [Math.floor(s.length / 2), Math.ceil(s.length / 2)].includes(g.length);
        return half ? `the ${op} half of` : `the ${op} ${g.length} letters of`;
      }
    }
    return "some letters of";
  }

  // The letters a node gives from its own parts alone, or null.
  export function wpKnown(n) {
    if (typeof n.gives === "string") return wpLetters(n.gives);
    if (!n.op) return "words" in n ? wpLetters(n.words) : null;
    // What the check found the step gives (annotation.py stamp_yields).
    if (typeof n.yields === "string") return wpLetters(n.yields);
    const ks = (n.parts || []).map(wpKnown);
    if (n.op === "charade" && ks.length && ks.every((k) => k != null)) return ks.join("");
    if (n.op === "reversal" && ks[0] != null) return ks[0].split("").reverse().join("");
    return null;
  }

  // The letters of the inner step that make `target` with `outer` around it, or null unless exactly one reading
  // fits. `fodder` (the letters the inner step is built from, when known) must be a rearrangement of them.
  function wpInside(target, outer, fodder) {
    const found = new Set();
    for (let k = 1; k < outer.length; k++) {
      if (target.length > outer.length && target.startsWith(outer.slice(0, k)) && target.endsWith(outer.slice(k))) {
        const x = target.slice(k, target.length - (outer.length - k));
        if (fodder == null || wpSorted(x) === wpSorted(fodder)) found.add(x);
      }
    }
    return found.size === 1 ? [...found][0] : null;
  }
  function wpAround(target, inner) {
    const found = new Set();
    for (let j = 1; j + inner.length < target.length; j++) {
      if (target.startsWith(inner, j)) found.add(target.slice(0, j) + target.slice(j + inner.length));
    }
    return found.size === 1 ? [...found][0] : null;
  }

  // Map node -> the letters it gives into the answer, for every op node that can be told.
  export function wpResults(root, answer) {
    const out = new Map();
    const fodderOf = (n) => {
      const ks = (n.parts || []).map(wpKnown);
      return n.op === "anagram" && ks.length && ks.every((k) => k != null) ? ks.join("") : null;
    };
    const walk = (n, target) => {
      if (!n.op || n.unchecked) return;
      const ks = (n.parts || []).map(wpKnown);
      let own = typeof n.gives === "string" ? wpLetters(n.gives) : typeof n.yields === "string" ? wpLetters(n.yields)
        : target != null ? target : wpKnown(n);
      if (own != null && n.op === "anagram" && fodderOf(n) != null && wpSorted(fodderOf(n)) !== wpSorted(own)) own = null;
      if (own != null) out.set(n, own);
      const want = (n.parts || []).map((p, i) => ks[i]);
      if (own != null) {
        if (n.op === "charade") {
          const un = ks.map((k, i) => (k == null ? i : -1)).filter((i) => i >= 0);
          if (un.length === 1) {
            const pre = ks.slice(0, un[0]).join(""), post = ks.slice(un[0] + 1).join("");
            if (own.length > pre.length + post.length && own.startsWith(pre) && own.endsWith(post)) {
              want[un[0]] = own.slice(pre.length, own.length - post.length);
            }
          }
        } else if (n.op === "reversal") {
          want[0] = own.split("").reverse().join("");
        } else if (n.op === "container") {
          if (ks[0] != null && ks[1] == null) want[1] = wpInside(own, ks[0], fodderOf(n.parts[1]));
          else if (ks[1] != null && ks[0] == null) want[0] = wpAround(own, ks[1]);
        }
      }
      (n.parts || []).forEach((p, i) => walk(p, want[i]));
    };
    const whole = wpLetters(answer), known = wpKnown(root);
    walk(root, known != null && known !== whole ? null : whole);
    return out;
  }

  // The code-point range of the clue a node covers, as the stored `at` offsets count: [from, to).
  function wpSpan(n) {
    const spans = [];
    const visit = (m) => {
      if ("words" in m && "at" in m) spans.push([m.at, m.at + [...m.words].length]);
      (m.indicators || []).forEach((i) => { if ("at" in i) spans.push([i.at, i.at + [...i.text].length]); });
      (m.parts || []).forEach(visit);
    };
    visit(n);
    return spans.length ? [Math.min(...spans.map((s) => s[0])), Math.max(...spans.map((s) => s[1]))] : null;
  }

  // Each anagram, reversal or hidden indicator with a content word between it and its fodder: [{ind, gap}].
  // Declared link words, and the small words that join, do not count.
  function wpApart(root, clue, linkWords) {
    const cps = [...clue];
    const ok = new Set(WP_FUNCTION_WORDS);
    (linkWords || []).forEach((l) => (String(l).toLowerCase().match(/[a-z]+/g) || []).forEach((w) => ok.add(w)));
    const out = [];
    const visit = (n) => {
      if (n.op && WP_ADJACENT.includes(n.op) && !n.unchecked) {
        const fod = (n.parts || []).map(wpSpan).filter(Boolean);
        if (fod.length) {
          const fs = Math.min(...fod.map((s) => s[0])), fe = Math.max(...fod.map((s) => s[1]));
          (n.indicators || []).forEach((ind) => {
            if (!("at" in ind)) return;
            const i0 = ind.at, i1 = ind.at + [...ind.text].length;
            const gap = i0 >= fe ? cps.slice(fe, i0).join("") : i1 <= fs ? cps.slice(i1, fs).join("") : "";
            const bad = (gap.toLowerCase().replace(/\([^)]*\)/g, " ").match(/[a-z]+/g) || []).filter((w) => !ok.has(w));
            if (bad.length) out.push({ ind: ind.text, gap: gap.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "") });
          });
        }
      }
      (n.parts || []).forEach(visit);
    };
    visit(root);
    return out;
  }

  // {lines: [<li> html], assembly: [<li> html], liberties: [text]}; all empty when the tree has no steps to show.
  // `lost` is lostParts(ann): the letters the answer loses, where the clue runs from the answer.
  export function wordplaySteps(tree, answer, clue, linkWords, lost = []) {
    const none = { lines: [], assembly: [], liberties: [] };
    if (!tree || !tree.op || ["cryptic", "rebus", "reverse", "phrase", "sum"].includes(tree.op)) return none;
    const results = wpResults(tree, answer);
    const g = (s) => `<span class="gives">${esc(s)}</span>`;
    const piece = (p) => {
      const k = results.get(p) || wpKnown(p);
      return k != null ? g(k) : p.words ? `“${escClue(p.words)}”` : "the step above";
    };
    const joined = (parts, sep) => (parts || []).map(piece).filter(Boolean).join(sep);
    // `assembly` is `lines` without the one-word-to-letters leaves, which the building-blocks rung lists; shown
    // instead once that rung is open.
    const lines = [], assembly = [];
    const visit = (n, top) => {
      (n.parts || []).forEach((p) => visit(p, false));
      if (!n.op) {
        if (typeof n.gives === "string" && n.words && wpLetters(n.gives) !== wpLetters(n.words)) {
          lines.push(`<li>“${escClue(n.words)}” → ${g(n.gives)}${n.note ? ` <span class="muted">— ${esc(n.note)}</span>` : ""}</li>`);
        }
        return;
      }
      const P = (n.parts || []).map(piece);
      const res = top ? g(answer) : results.get(n) != null ? g(results.get(n)) : "";
      // `spelled` is false only for an op the line has no wording of its own for.
      let what, spelled = true;
      switch (n.op) {
        case "charade": what = `join ${joined(n.parts, " + ")} in order`; break;
        case "anagram": what = `rearrange the letters of ${joined(n.parts, " + ")}`; break;
        case "reversal": what = `reverse ${P[0]}`; break;
        case "container": what = `put ${P[1]} inside ${P[0]}`; break;
        case "deletion": what = `take ${P[1]} out of ${P[0]}`; break;
        // The fodder's own words: its gives is the hidden stretch itself ("hidden in GEORDIE → GEORDIE").
        case "hidden": what = `find the answer hidden in ${(n.parts || [])[0] && n.parts[0].words ? `“${escClue(n.parts[0].words)}”` : P[0]}`; break;
        case "homophone": what = `${P[0]} sounds like ${g(n.spelt || "")}`; break;
        case "substitution": what = `in ${P[0]}, swap ${P[1]} for ${P[2]}`; break;
        case "cycling": what = `move letters round from one end of ${P[0]} to the other`; break;
        case "move": what = `move ${P[1]} to another place in ${P[0]}`; break;
        case "palindrome": what = P.length ? `check that ${P[0]} reads the same both ways` : "check that the answer reads the same both ways"; break;
        default: { const pick = wpPickWords(n.op, n.parts, top ? answer : results.get(n) != null ? results.get(n) : wpKnown(n),
            (p) => (results.get(p) != null ? results.get(p) : wpKnown(p)));
          spelled = !!pick;
          what = pick ? `take ${pick} ${P.length > 1 ? P.slice(0, -1).join(", ") + " and " + P[P.length - 1] : P[0]}` : `apply ${esc(n.op)} to ${joined(n.parts, " + ")}`; }
      }
      if (top && lost.length) {
        const kept = (n.parts || []).filter((p) => !lost.includes(p));
        what = `the answer loses ${joined(lost, " and ")} to leave ${joined(kept, " + ")}, so put that back`;
      }
      const inds = n.indicators || [];
      const marks = inds.map((i) => `<mark class="ind">${escClue(i.text)}</mark>`).join(LIST_SEP);
      // An indicator's note is shown only where the line is short of what it says: the step's letters cannot be
      // told, or its operation has no wording here. Decided by the step's structure, never by the note's text.
      // A leaf's note (why "sailor" is AB) always shows: its line gives the swap and not the reason.
      const complete = spelled && !!res;
      const why = complete ? "" : inds.filter((i) => i.note).map((i) => i.note).join("; ");
      const li = `<li>${marks ? marks + " — " : ""}${what}${res ? ` → ${res}` : ""}` +
        `${why ? ` <span class="muted">— ${esc(why)}</span>` : ""}</li>`;
      lines.push(li);
      assembly.push(li);
    };
    visit(tree, true);
    const liberties = wpApart(tree, clue, linkWords).map((a) =>
      `This clue takes a liberty: '${a.ind}' isn't next to its fodder (it is separated by '${a.gap}').`);
    return { lines, assembly, liberties };
  }

  // The parts of a wordplay that are letters its answer loses, not letters it is built of (lost_parts,
  // tools/this_clue.py): "If beheaded this room would measure very little". Empty for every other clue.
  export function lostParts(ann) {
    const tree = ann.wordplay;
    // The view types such a clue "deletion" first; its tree alone is an ordinary charade or container.
    if (!ann.answerIsThis || !tree || !["charade", "container"].includes(tree.op) || !(ann.type || []).includes("deletion")) return [];
    const parts = tree.parts || [];
    return tree.op === "container" ? parts.slice(1) : parts.filter((p) => !p.op && !p.words);
  }

  // An alteration step's op as the solver reads it: its own name (alterationOp in tools/data/puzzle.schema.json),
  // but for one whose name alone says nothing.
  export const alterationWords = (op) => ({ numeral: "Roman numerals written as figures", letterValue: letterValueWords(),
    respelling: "written as the dictionary says it", morse: "written in Morse code", indexMark: "put as an index mark of the vehicles registered there", turnedOver: "entered upside-down, so each sign is that of another letter", translation: "put into another language",
    halving: "the second half written over the first, two letters to a square where they differ",
    symbol: hasSharedSigns() ? "a printed sign for part of its own name" : hasFlats() ? "a sharp or flat sign put before one letter, changed to suit it" : hasDigits() && `written as ${hasSymbols() ? "a figure or symbol" : "figures"}` }[op] || op);
  // `lettersAsNumbers`: the numbering the preamble gives every letter.
  function letterValueWords() {
    const numbers = S.P && S.P.lettersAsNumbers;
    if (hasClashNumbers()) return "some squares take a number or a shape, as the preamble says, by the answers that cross there";
    if (!numbers) return "each letter written as its digit";
    if (numbers.in === "place") return "each letter's place in the alphabet and its place in the answer added, then the digits of the sum added until one is left";
    if (numbers.in === "oneToSix") return "each letter written as a number from one to six whose name has that letter in it";
    return `each letter written as its number in the alphabet, in ${numbers.in === "roman" ? "Roman numerals" : `base ${numbers.in}`}`;
  }

  // `sharedSigns`: which letters of the word the sign in its squares stands for. The rest of the sign's name is in the answer
  // that crosses there, which is that clue's to give away.
  function signSays(word, entered) {
    const at = hasSharedSigns() ? [...entered].findIndex((c) => !/[A-Z0-9]/.test(c)) : -1;
    if (at < 0) return "";
    const letters = word.slice(at, word.length - (entered.length - at - 1));
    return `. The sign <span class="gives">${esc(entered[at])}</span> stands for <span class="gives">${esc(letters)}</span>, part of ` +
      "the sign’s name; the answer that crosses there has the rest";
  }

  // "Entered as SAPIR: RIPAS → reversal → SAPIR": the one place the walkthrough shows the entered form.
  export function enteredHTML(ann) {
    const alt = ann.alteration;
    if (ann.shares && ann.entered) return `<p>The light holds this answer and its other clue’s together: <span class="gives">${esc(ann.entered)}</span></p>`;
    if (!alt || !ann.entered) return "";
    // The answer goes in, rearranged, at another clue's light (a step's `at`), and this light takes another clue's.
    // Whose is said by its number alone: its answer is that clue's to give away.
    const moved = (a) => (((a || {}).steps || []).find((s) => s.at) || {});
    const there = moved(alt), name = (id) => {
      const e = S.P.entries.find((x) => `${x.number}-${x.direction}` === id);
      return esc(e && lettered(e) ? spokenName(e) : id.replace("-across", "A").replace("-down", "D"));
    };
    if (there.at) {
      const here = S.P.entries.find((e) => e.alteration === alt), id = here && `${here.number}-${here.direction}`;
      const from = S.P.entries.find((e) => id && moved(e.alteration).at === id);
      return `<p>This answer is not entered here. Rearranged, <span class="gives">${esc(alt.from)}</span> is ` +
        `<span class="gives">${esc(there.gives)}</span>, and that goes in at ${name(there.at)}. Here goes ` +
        `<span class="gives">${esc(ann.entered)}</span>${from ? `, the answer to ${name(`${from.number}-${from.direction}`)} rearranged` : ""}.</p>`;
    }
    const chain = [`<span class="gives">${esc(alt.from)}</span>`];
    for (const step of alt.steps || []) chain.push(esc(alterationWords(step.op)), `<span class="gives">${esc(step.gives || ann.entered)}</span>`);
    return `<p>Entered as <span class="gives">${esc(ann.entered)}</span>: ${chain.join(" → ")}${signSays(alt.from, ann.entered)}</p>`;
  }
