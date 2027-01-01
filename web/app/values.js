// Squares that hold a value of several characters (`squaresHold`): a playing card, "10H", a number of two digits, or a term, "-12X2". tools/square_values.py
// has the rules.
import { S } from "./state.js";

  const SUITS = { C: "\u2663", D: "\u2666", H: "\u2665", S: "\u2660" };
  export const squaresHold = () => (S.P && S.P.squaresHold) || "";
  const holdsCards = () => squaresHold() === "card";
  // Whether each square takes a term of an expression in x: 13, -2x, 8x\u2074, held "13", "-2X", "8X4".
  export const holdsTerms = () => squaresHold() === "terms in x";
  // Whether the values are typed with keys under the grid, as a phone's keyboard has their characters on two sheets.
  export const hasOwnKeys = () => holdsCards() || holdsTerms();
  // What such a square may be typed with, as a class of characters; the signs of the suits are their letters.
  export const keyClass = () => (holdsTerms() ? "0-9X\\-" : "0-9AJQKTCDHS");
  export const asKeyed = (s) => (holdsTerms() ? (s || "").replace(/[\u2013\u2014\u2212]/g, "-")
    : (s || "").replace(/[\u2660-\u2667]/g, (c) => "SHDCSHDC"[c.charCodeAt(0) - 0x2660]));
  // The keys under the grid, [what it types, what it says].
  export const valueKeys = () => (holdsTerms() ? [..."1234567890"].map((n) => [n, n]).concat([["X", "x"], ["-", "\u2212"], ["", "\u232b"]]) : !holdsCards() ? [] : ["A", 2, 3, 4, 5, 6, 7, 8, 9, 10, "J", "Q", "K"].map((r) => [String(r), String(r)])
    .concat(Object.entries(SUITS).map(([c, sign]) => [c, sign + "\ufe0e"]), [["", "\u232b"]]));

  // Whether a number may be of one digit, entered with a 0 before it.
  const fromNought = () => squaresHold() === "00 to 99";
  // The last number where they go from 1, each as it is ("1 to 22", "1 to 36"), else 0: 1 and 2 are whole and may yet have a second digit.
  const last = () => Number((/^1 to (\d+)$/.exec(squaresHold()) || [])[1]) || 0;
  // A term, or the start of one: a sign, a number of one digit or two, x and its power.
  const TERM = /^-?([1-9]\d?)?(X[2-9]?)?$/;
  const cardRank = (value) => value.replace(/[CDHS]$/, "");
  // Whether a square's value is whole: until then the cursor stays in it, and a check calls it blank if what is there is right.
  const wholeValue = (value) => (holdsTerms() ? TERM.test(value) && /[\dX]$/.test(value) : holdsCards() ? /^(A|[2-9]|10|J|Q|K)[CDHS]$/.test(value) : last() ? /^[1-9]\d?$/.test(value) && Number(value) <= last() : value.length > 1);
  // Whether nothing more can be typed in it.
  const fullValue = (value) => (holdsTerms() ? /X\d$/.test(value) : wholeValue(value)) && !(last() && Number(value) * 10 <= last());
  // What a square that holds `was` holds once `ch` is typed, and whether that is all of it, and whether the square was full `over` which it goes; null where a square takes one letter. A
  // rank and a suit go in either order. A rank typed over a whole card begins a new one, a suit changes it. A 1 waits for its 0, and is an ace before a suit.
  export function valueWith(was, ch) {
    if (!squaresHold()) return null;
    let letter = was;
    if (holdsTerms()) letter = !fullValue(was) && TERM.test(was + ch) ? was + ch : ch === "0" ? was : ch;
    else if (last()) letter = !fullValue(was) && wholeValue(was + ch) ? was + ch : ch === "0" ? was : ch;
    else if (!holdsCards()) letter = was.length === 1 ? was + ch : ch === "0" && !fromNought() ? was : ch;
    else if (SUITS[ch]) letter = (cardRank(was) === "1" ? "A" : cardRank(was)) + ch;
    else {
      const suit = wholeValue(was) ? "" : was.slice(cardRank(was).length);
      if (ch !== "0") letter = (ch === "T" ? "10" : ch) + suit;
      else if (cardRank(was) === "1") letter = "10" + suit;
    }
    return { letter, full: fullValue(letter), over: fullValue(was) };
  }
  // Whether a square holds part of its value, and that part is right.
  export const partRight = (value, want) => !!squaresHold() && !!value && !wholeValue(value)
    && (holdsCards() ? value === cardRank(want) || value === want.slice(-1) : want.startsWith(value));
  // A term as print has it: a true minus, x in italics and its power raised.
  const termHtml = (value) => value && `<b>${value.replace("-", "\u2212").replace(/X(\d?)$/, (_, power) => "<i>x</i>" + (power && `<sup>${power}</sup>`))}</b>`;
  // A square's value as the page shows it: a card's rank and the sign of its suit, which a cell higher than it is wide has one over the other.
  export const valueHtml = (value) => (holdsTerms() ? termHtml(value) : !holdsCards() ? value : [cardRank(value), SUITS[value.slice(cardRank(value).length)]]
    .filter(Boolean).map((part) => `<b>${part}${/\d|[A-Z]/.test(part) ? "" : "\ufe0e"}</b>`).join(""));
  export const valueNote = () => (holdsCards() ? ["Each square takes a playing card, its rank and its suit. The keys under the grid type both."]
    : holdsTerms() ? ["Each square takes one term with its sign, such as 13, \u22122x or 8x\u2074. Type a power after its x; the arrow keys, or a tap, go on from a term without one."]
    : squaresHold() ? [fromNought() ? "Each square takes a number from 00 to 99: one of a single digit has a 0 before it." : last() ? `Each square takes a number from 1 to ${last()}.` : "Each square takes a number of two digits."] : []);
