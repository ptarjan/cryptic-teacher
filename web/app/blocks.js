// What one building block of a clue says, read off its annotation.
import { S } from "./state.js";

  // The anagram family's blurb for a clue whose anagram is only part of the
  // answer (see the type rung in ladderSteps). It says the letters fall short
  // and nothing about how the rest is made: that is the blocks rung's to tell.
  export const ANAGRAM_PART = "Letters handed to you in the clue get shuffled, but here they make only part of the answer: " +
    "they come up short of the number in brackets, and the rest arrives another way.";
  // The charade family's blurb says "read the wordplay left to right", which is
  // false when the outermost step is a container or a reversal (INHUMAN: HUM + A
  // inside INN), and a solver who believes it joins HUM, A and INN and gets
  // nonsense. So there the rung says the pieces are not simply end to end.
  export const CHARADE_MOVED = "The answer is built from pieces each clued separately, but here they do not simply sit " +
    "end to end in the order the clue reads: the clue also turns something round or puts one piece inside another.";
  export const movedCharade = (ann) => ["container", "reversal"].includes((ann.wordplay || {}).op);
  // Accented letters count: MAÑANA is six, not five (NFD splits Ñ into N and its tilde).
  export const letterCount = (s) => String(s || "").normalize("NFD").replace(/[^A-Za-z]/g, "").length;
  export function partAnagram(ann) {
    const made = ((ann.assembly || {}).anagrams || []).map((a) => letterCount(a.gives));
    return made.length > 0 && Math.max(...made) < letterCount(ann.answer);
  }

  // Fixed prose with the clue's answer blanked out. The family and type
  // sentences are written once for every clue of their kind, so each word in
  // them is some clue's answer, and a rung before the walkthrough may not say
  // the answer. Every fixed sentence on those rungs goes through here rather
  // than being worded around the corpus. Whole words, any case; a multi-word
  // answer matches spaced, hyphenated or run together, and each of its words
  // of four letters or more is blanked alone too (shorter ones are "in",
  // "the", and blanking those would gut the sentence).
  export function maskAnswer(text, answer) {
    const words = String(answer || "").match(/[A-Za-z]+/g);
    if (!words) return String(text || "");
    const alts = [words.join("[\\s\\-'\u2019]*")];
    if (words.length > 1) alts.push(...words.filter((w) => w.length >= 4));
    return String(text || "").replace(new RegExp(`\\b(?:${alts.join("|")})\\b`, "gi"), "\u2026");
  }

  // The letters a block may show, "" when it may show none.
  //
  // A cryptic definition has no building blocks — having none is what makes it
  // one — so `gives` is never rendered for it. The only "block" a cryptic
  // definition can have is the whole clue → the whole answer, which would hand
  // over the solve (“Might this keep you to time?” → WATCHSTRAP) on a clue whose
  // definition rung has already said there is no separable wordplay here. The
  // validator also refuses a `gives` on a cryptic definition and
  // demands the clue be split, so this suppression is belt to that braces.
  //
  // A block whose letters ARE the whole answer hands over the solve on the rung
  // before the walkthrough, which is the WATCHSTRAP failure again with a
  // different type on it: it happens on almost every hidden word and homophone
  // and most double definitions, because for those devices one block
  // legitimately resolves to the entire word. Suppressed here
  // rather than in the annotation, deliberately — the annotation keeps recording
  // what the block gives, and no wording a future run picks can leak it. What
  // survives is the fragment, the sounded form and the note.
  //
  // One function, because the rung renders these and the pacing counts them. A
  // second copy of the rule would let the two disagree about what a piece is,
  // and then piece 2 of the body sits under question 3.
  export function wholeWord(s) { return String(s || "").toUpperCase().replace(/[^A-Z]/g, ""); }
  export function blockLetters(ann, b) {
    if (!b.gives) return "";
    if ((ann.type || []).includes("cryptic_definition")) return "";
    const answer = wholeWord(ann.answer);
    if (answer && wholeWord(b.gives) === answer) return "";
    // An arrow from a word to its own letters teaches nothing: “goat” → GOAT is
    // the fragment already printed to the left of it, with the spaces taken out.
    // Anagram fodder is where this happens — the letters ARE the clue's words,
    // so there is no step to show — and the note beside it still says what the
    // fragment is doing there. A block left with neither is dropped by
    // `blockShows`, and a rung left with no blocks is never charged for.
    if (wholeWord(b.gives) === wholeWord(b.clueFragment)) return "";
    // An anagram's result is the solve of that anagram: “Londoners worried” →
    // ORDNELSON left nothing to do but read it off. The piece shows its fodder
    // instead, and nothing when the fodder is words the fragment prints.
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
  // The rung exists when something will RENDER in it, not when the data holds a
  // field: a clue whose every block is suppressed and carries no note would
  // otherwise charge a hint for a list of clue fragments the solver can already
  // see. No clue in the corpus does that, and this is what keeps it that way.
  export const blockShows = (ann, b) => !!(b.note || b.soundsLike || blockLetters(ann, b));

  // A double definition's halves are its definitions, and a block that is one
  // of them and shows nothing but a note is not a building block. The
  // definition rung has already named those words and asked the solver to tap
  // them, and its letters are the whole answer, so a blocks rung made of them
  // asks the same question again and shows nothing new but the note. The note
  // is about that sense of that definition, so it renders on the definition
  // rung beside the split, and the block is no piece of the blocks rung.
  //
  // What the definition rung never named still is one: a third definition, a
  // half that is wordplay, a sounded form. So a compound type keeps its rung,
  // and a clue with three senses keeps the one the split did not mention.
  // The split names the first two definitions. A file holds a third sense as a
  // third definition (WATERLOO's "Single"), and its block stays a building
  // block, so only the split's two count here.
  //
  // Unless the ladder has no blocks rung to carry it: a puzzle that is not a
  // cryptic (straightLadder) is the definition and the walkthrough, so there the
  // split names every sense (cryptic-12581's "Bird — country — flop") and none
  // is left a building block that no rung shows.
  function senseBlock(ann, b) {
    const defs = (ann.definitions || []).slice(0, splitNames(ann));
    if (defs.length < 2 || !(ann.type || []).includes("double_definition")) return false;
    if (b.soundsLike || blockLetters(ann, b)) return false;
    // Digits count: a definition can be a cross-reference ("31"), which has no
    // letters at all.
    const key = (t) => String(t || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    const frag = key(b.clueFragment);
    return !!frag && defs.map((d) => key(d.text))
      .some((d) => d && (d.includes(frag) || frag.includes(d)));
  }
  // A puzzle that is not a cryptic (meta.style, tools/puzzle_style.py) has no
  // wordplay to spot, name or build: its ladder is the definition and the
  // walkthrough. The tag is a puzzle-wide majority (85%), so a clue in it that
  // does carry indicators (times-26's "It sounds sluggish", "(anag.)") is real
  // wordplay and keeps its full ladder. `S.meta` is the open puzzle's index row;
  // a harness that lifts these functions out of app.js has none.
  export function straightLadder(ann) {
    return typeof S.meta !== "undefined" && !!S.meta && S.meta.style === "straight"
      && !(ann.indicators || []).length;
  }
  // How many definitions the definition rung's split names.
  export const splitNames = (ann) => (straightLadder(ann) ? Infinity : 2);
  export const buildingBlocks = (ann) => (ann.blocks || []).filter((b) => !senseBlock(ann, b));
  export const senseBlocks = (ann) => (ann.blocks || []).filter((b) => b.note && senseBlock(ann, b));
