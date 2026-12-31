// What one building block of a clue says, read off its annotation.
import { S } from "./state.js";
import { ownLetters } from "./text.js";

  // The anagram family's blurb for a clue whose anagram is only part of the answer (typeStep in ladder.js). It does
  // not say how the rest is made: that is the blocks rung's to tell.
  export const ANAGRAM_PART = "Letters handed to you in the clue get shuffled, but here they make only part of the answer: " +
    "they come up short of the number in brackets, and the rest arrives another way.";
  // The charade family's blurb says "read the wordplay left to right", which is false when the outermost step is a
  // container or a reversal (INHUMAN: HUM + A inside INN).
  export const CHARADE_MOVED = "The answer is built from pieces each clued separately, but here they do not simply sit " +
    "end to end in the order the clue reads: the clue also turns something round or puts one piece inside another.";
  // The blurb for a clue whose answer loses letters (lostParts): the family blurbs all build the answer up.
  export const LOSES_LETTERS = "This one runs from the answer: the answer loses some letters, and what is left is " +
    "something else that the rest of the clue describes.";
  export const movedCharade = (ann) => ["container", "reversal"].includes((ann.wordplay || {}).op);
  // Accented letters count: MAÑANA is six, not five (NFD splits Ñ into N and its tilde).
  export const letterCount = (s) => (String(s || "").normalize("NFD").replace(/[^A-Za-z]/g, "") || ownLetters(s)).length;
  export function partAnagram(ann) {
    const made = ((ann.assembly || {}).anagrams || []).map((a) => letterCount(a.gives));
    return made.length > 0 && Math.max(...made) < letterCount(ann.answer);
  }

  // Fixed prose with the clue's answer blanked out: the family and type sentences are shared by every clue of
  // their kind, so a word in them can be this clue's answer, which no rung before the walkthrough may say. Whole
  // words, any case; a multi-word answer matches spaced, hyphenated or run together, and each of its words of
  // four letters or more alone too (blanking "in" or "the" would gut the sentence).
  export function maskAnswer(text, answer) {
    const words = String(answer || "").match(/[A-Za-z]+/g);
    if (!words) return String(text || "");
    const alts = [words.join("[\\s\\-'\u2019]*")];
    if (words.length > 1) alts.push(...words.filter((w) => w.length >= 4));
    return String(text || "").replace(new RegExp(`\\b(?:${alts.join("|")})\\b`, "gi"), "\u2026");
  }

  // The letters a block may show, "" when it may show none.
  //
  // None on a cryptic definition: its only block is the whole clue giving the whole answer (the validator refuses
  // such a `gives` too). None where the letters are the whole answer, as on most hidden words, homophones and
  // double definitions: that would hand over the solve on the rung before the walkthrough. Suppressed here, not in
  // the annotation, which keeps recording what the block gives. The fragment, the sounded form and the note stay.
  //
  // One function for what the rung renders and what the pacing counts, so the two agree about what a piece is.
  export function wholeWord(s) { return String(s || "").toUpperCase().replace(/[^A-Z]/g, "") || ownLetters(s); }
  export function blockLetters(ann, b) {
    if (!b.gives) return "";
    if ((ann.type || []).includes("cryptic_definition")) return "";
    const answer = wholeWord(ann.answer);
    if (answer && wholeWord(b.gives) === answer) return "";
    // Letters that are the fragment's own words teach nothing: “goat” → GOAT. The note still says what the
    // fragment does there, and a block left with neither is no reason for the rung to exist (`blockShows`).
    if (wholeWord(b.gives) === wholeWord(b.clueFragment)) return "";
    // An anagram's result is the solve of that anagram, so the piece shows its fodder instead, and nothing when
    // the fodder is words the fragment prints.
    const shuffled = ((ann.assembly || {}).anagrams || [])
      .find((a) => wholeWord(a.gives) === wholeWord(b.gives));
    if (shuffled) {
      const words = String(b.clueFragment || "").split(/\s+/).map(wholeWord);
      const fodder = wholeWord(shuffled.fodder);
      const printed = words.some((w, i) => words.slice(i).some((_, j) => words.slice(i, i + j + 1).join("") === fodder));
      return printed ? "" : shuffled.fodder;
    }
    return b.gives;
  }
  // Whether something will render in the rung, not whether the data holds a field: a rung of bare clue fragments
  // would charge a hint for what the solver can already see.
  export const blockShows = (ann, b) => !!(b.note || b.soundsLike || blockLetters(ann, b));

  // A double definition's halves are its definitions, so a block that is one of them and shows nothing but a note is
  // no piece of the blocks rung: the definition rung has already asked about those words. The note renders there,
  // beside the split.
  //
  // What the split does not name still is a piece: a third definition, a half that is wordplay, a sounded form. The
  // split names the first two definitions, or all of them on a ladder with no blocks rung to carry a third
  // (straightLadder).
  function senseBlock(ann, b) {
    const defs = (ann.definitions || []).slice(0, splitNames(ann));
    if (defs.length < 2 || !(ann.type || []).includes("double_definition")) return false;
    if (b.soundsLike || blockLetters(ann, b)) return false;
    // Digits count: a definition can be a cross-reference ("31"), which has no letters at all.
    const key = (t) => String(t || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    const frag = key(b.clueFragment);
    return !!frag && defs.map((d) => key(d.text))
      .some((d) => d && (d.includes(frag) || frag.includes(d)));
  }
  // A puzzle that is not a cryptic (meta.style, tools/puzzle_style.py) has no wordplay to spot, name or build: its
  // ladder is the definition and the walkthrough. The tag is a puzzle-wide majority, so a clue in it that does carry
  // indicators keeps its full ladder. `S.meta` is the open puzzle's index row.
  export function straightLadder(ann) {
    return typeof S.meta !== "undefined" && !!S.meta && S.meta.style === "straight"
      && !(ann.indicators || []).length;
  }
  // How many definitions the definition rung's split names.
  export const splitNames = (ann) => (straightLadder(ann) ? Infinity : 2);
  export const buildingBlocks = (ann) => (ann.blocks || []).filter((b) => !senseBlock(ann, b));
  export const senseBlocks = (ann) => (ann.blocks || []).filter((b) => b.note && senseBlock(ann, b));
