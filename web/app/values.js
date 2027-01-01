// Squares that hold a value of several characters (`squaresHold`): a playing card, "10H", a number of two digits, a term, "-12X2", or a number with a half, "106½". tools/square_values.py
// has the rules.
import { S } from "./state.js";

  const SUITS = { C: "\u2663", D: "\u2666", H: "\u2665", S: "\u2660" };
  export const squaresHold = () => (S.P && S.P.squaresHold) || "";
  const holdsCards = () => squaresHold() === "card";
  // Whether each square takes a term of an expression in x: 13, -2x, 8x\u2074, held "13", "-2X", "8X4".
  const holdsTerms = () => squaresHold() === "terms in x";
  // Whether each square takes a whole number or one with a half: 47, 106½. A half is typed by its key or as ".5".
  export const holdsHalves = () => squaresHold() === "halves";
  // Whether the values are typed with keys under the grid, as a phone's keyboard has their characters on two sheets.
  export const hasOwnKeys = () => holdsCards() || holdsTerms() || holdsHalves();
  // What such a square may be typed with, as a class of characters; the signs of the suits are their letters.
  export const keyClass = () => (holdsTerms() ? "0-9X\\-" : holdsHalves() ? "0-9.\u00bd" : "0-9AJQKTCDHS");
  export const asKeyed = (s) => (holdsTerms() ? (s || "").replace(/[\u2013\u2014\u2212]/g, "-") : holdsHalves() ? (s || "").replace(/\.5/g, "\u00bd")
    : (s || "").replace(/[\u2660-\u2667]/g, (c) => "SHDCSHDC"[c.charCodeAt(0) - 0x2660]));
  // The keys under the grid, [what it types, what it says].
  export const valueKeys = () => (holdsTerms() ? [..."1234567890"].map((n) => [n, n]).concat([["X", "x"], ["-", "\u2212"], ["", "\u232b"]]) : holdsHalves() ? [..."1234567890\u00bd"].map((n) => [n, n]).concat([["", "\u232b"]]) : !holdsCards() ? [] : ["A", 2, 3, 4, 5, 6, 7, 8, 9, 10, "J", "Q", "K"].map((r) => [String(r), String(r)])
    .concat(Object.entries(SUITS).map(([c, sign]) => [c, sign + "\ufe0e"]), [["", "\u232b"]]));

  // Whether a number may be of one digit, entered with a 0 before it.
  const fromNought = () => squaresHold() === "00 to 99";
  // The first and last numbers where each is entered as it is ("0 to 11", "1 to 22", "1 to 100"), else nothing: 1 and 2 are whole and may yet have a second digit.
  const range = () => /^([01]) to (\d+)$/.exec(squaresHold());
  const last = () => Number((range() || [])[2]) || 0;
  const hasNought = () => (range() || [])[1] === "0";
  // A term, or the start of one: a sign, a number of one digit or two, x and its power.
  const TERM = /^-?([1-9]\d?)?(X[2-9]?)?$/;
  // A whole number below a thousand, or one with a half, or a half alone.
  const HALVES_VALUE = /^(([1-9]\d{0,2})?\u00bd|[1-9]\d{0,2})$/;
  const cardRank = (value) => value.replace(/[CDHS]$/, "");
  // Whether a square's value is whole: until then the cursor stays in it, and a check calls it blank if what is there is right.
  const wholeValue = (value) => (holdsTerms() ? TERM.test(value) && /[\dX]$/.test(value) : holdsHalves() ? HALVES_VALUE.test(value) : holdsCards() ? /^(A|[2-9]|10|J|Q|K)[CDHS]$/.test(value) : last() ? (/^[1-9]\d*$/.test(value) || (hasNought() && value === "0")) && Number(value) <= last() : value.length > 1);
  // Whether nothing more can be typed in it.
  const fullValue = (value) => (holdsTerms() ? /X\d$/.test(value) : holdsHalves() ? /\u00bd$/.test(value) : wholeValue(value)) && !(last() && Number(value) && Number(value) * 10 <= last());
  // A number once `ch` is typed after it: a stop waits for its 5, and a fourth figure begins another number.
  function halfWith(was, ch) {
    const so = fullValue(was) ? "" : was, whole = so.replace(".", "");
    if (ch === "\u00bd" || ch === ".") return whole + ch;
    if (so.endsWith(".")) return ch === "5" ? whole + "\u00bd" : was;
    return HALVES_VALUE.test(so + ch) ? so + ch : ch === "0" ? was : ch;
  }
  // What a square that holds `was` holds once `ch` is typed, and whether that is all of it, and whether the square was full `over` which it goes; null where a square takes one letter. A
  // rank and a suit go in either order. A rank typed over a whole card begins a new one, a suit changes it. A 1 waits for its 0, and is an ace before a suit.
  export function valueWith(was, ch) {
    if (!squaresHold()) return null;
    let letter = was;
    if (holdsTerms()) letter = !fullValue(was) && TERM.test(was + ch) ? was + ch : ch === "0" ? was : ch;
    else if (holdsHalves()) letter = halfWith(was, ch);
    else if (last()) letter = !fullValue(was) && wholeValue(was + ch) ? was + ch : ch === "0" && !hasNought() ? was : ch;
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
    && (holdsCards() ? value === cardRank(want) || value === want.slice(-1) : holdsHalves() ? value.replace(".", "\u00bd") === want : want.startsWith(value));
  // A term as print has it: a true minus, x in italics and its power raised.
  const termHtml = (value) => value && `<b>${value.replace("-", "\u2212").replace(/X(\d?)$/, (_, power) => "<i>x</i>" + (power && `<sup>${power}</sup>`))}</b>`;
  // A square's value as the page shows it: a card's rank and the sign of its suit, which a cell higher than it is wide has one over the other.
  export const valueHtml = (value) => (holdsTerms() ? termHtml(value) : holdsHalves() ? value && `<b>${value}</b>` : !holdsCards() ? value : [cardRank(value), SUITS[value.slice(cardRank(value).length)]]
    .filter(Boolean).map((part) => `<b>${part}${/\d|[A-Z]/.test(part) ? "" : "\ufe0e"}</b>`).join(""));
  // The classes of a value that is smaller than a card's: a term, or a number with a half, smaller again where it is long.
  export const valueClass = (value) => (holdsTerms() || holdsHalves() ? " value term" + (value.length > (holdsHalves() ? 3 : 4) ? " long" : "") : " value");
  export const valueNote = () => (holdsCards() ? ["Each square takes a playing card, its rank and its suit. The keys under the grid type both."]
    : holdsTerms() ? ["Each square takes one term with its sign, such as 13, \u22122x or 8x\u2074. Type a power after its x; the arrow keys, or a tap, go on from a term without one."]
    : holdsHalves() ? ["Each square takes a whole number or one with a half, such as 47 or 106\u00bd. Type the half with its key or as .5; the arrow keys, or a tap, go on from a whole number."]
    : squaresHold() ? [fromNought() ? "Each square takes a number from 00 to 99: one of a single digit has a 0 before it." : last() ? `Each square takes a number from ${range()[1]} to ${last()}.` : "Each square takes a number of two digits."] : []);
