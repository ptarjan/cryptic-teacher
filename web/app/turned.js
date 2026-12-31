// The signs of a page in an alphabet of its own (`turnedAlphabet`), drawn for the letters its squares hold. tools/turned_entry.py has the rules.
import { S } from "./state.js";

  const RING = "M7 0A7 7 0 1 1-7 0A7 7 0 1 1 7 0Z", BOX = "M-7-7H7V7H-7Z", DOT = "M-1 0H1M0-1V1";
  // Each sign as a path about the middle of its square. More's Utopian alphabet of 1516, as Listener 2979 prints it.
  const DRAWN_SIGNS = { utopian: {
    A: RING + "M0-7L-2-9.5", B: RING + "M-7 0H7", C: RING + "M0-7V7", D: RING + "M-7 0H0", F: RING + DOT,
    H: "M4-5C3-9-3-9-3 0S3 9 4 5", I: "M-7 4C-10 1-6-4 0-4S10 1 7 4", L: "M-3 0C-10 0-9-8 0-8S10 0 3 0C10 0 9 8 0 8S-10 0-3 0",
    M: "M0-7L7 6H-7Z", O: "M-5-7V7H6", P: "M-5 7V-7H6",
    R: BOX, S: BOX + "M-7 0H7", T: BOX + "M0-7V7", U: BOX + "M-7 0H0", Y: BOX + DOT,
  } };
  export const turnedAlphabet = () => (S.P && S.P.turnedAlphabet) || null;
  // The sign of a letter: its own, or that of the letter it is with the page turned, upside-down.
  export function letterSign(letter) {
    const { signs, turns, letters } = turnedAlphabet(), drawn = DRAWN_SIGNS[signs];
    const pair = turns.find((p) => p.includes(letter)) || "", other = pair.replace(letter, "");
    const from = drawn[letter] ? letter : other;
    if (!drawn[from]) return letter;
    const name = letters.includes(letter) ? letter : `${other} upside-down`;
    return `<svg class="sign" viewBox="-10 -10 20 20" role="img" aria-label="${name}"><path d="${drawn[from]}"${from === letter ? "" : ' transform="rotate(180)"'}/></svg>`;
  }
  // The signs the preamble prints, each over its letter, as preambleHTML in text.js takes a figure.
  export function signFigures() {
    const { shown, unnamed = "", after } = turnedAlphabet() || {};
    if (!shown) return [];
    const one = (letter, says) => `<span>${letterSign(letter).replace(/ role="img" aria-label="[^"]*"/, ' aria-hidden="true"')}<b>${says}</b></span>`;
    return [{ after, html: `<div class="fig-row sign-row">${[...shown].map((c) => one(c, c)).join("")}${[...unnamed].map((c) => one(c, "?")).join("")}</div>` }];
  }
  export function signNote(puz) {
    const { letters, turns } = puz.turnedAlphabet || {};
    if (!letters) return [];
    const spare = turns.filter((p) => [...p].some((c) => !letters.includes(c))).map((p) => [...p].sort((a, b) => letters.includes(b) - letters.includes(a)));
    return ["Type a letter and its square shows that letter's sign. For an answer entered upside-down, type the letters its signs are as you see them"
      + (spare.length ? `: ${spare.map(([a, b]) => `${b} for ${"AEFHILMNORSX".includes(a) ? "an" : "a"} ${a} upside-down`).join(", ")}.` : ".")];
  }
