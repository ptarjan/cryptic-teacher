  // ---------- tiny helpers ----------
  export const $ = (id) => document.getElementById(id);
  // Where the current clue lives. CLUE_PHONE_MQ: sticky, above the hint panel. PIN_CLUE_MQ: every layout whose
  // page scrolls, so the clue is moved out of the panel. Must match the @media rules in web/app.css exactly.
  export const CLUE_PHONE_MQ = "(max-width: 700px)";
  export const PIN_CLUE_MQ = CLUE_PHONE_MQ + ", ((max-width: 1079px) or (pointer: coarse)) and (not ((min-width: 1280px) and (min-aspect-ratio: 13/10) and (min-height: 560px)))";
  // A tablet's row is static, the head of the hint card (the .near-panel class).
  export const clueNearPanel = () => !!window.matchMedia && matchMedia(PIN_CLUE_MQ).matches && !matchMedia(CLUE_PHONE_MQ).matches;
  // Whether the visitor wants motion cut. Every JS animation asks here; the stylesheet's @media blocks use the
  // same query.
  export function reduceMotion() {
    return !!(typeof window !== "undefined" && window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }
  // Can focusing a field raise an on-screen keyboard? Any touch screen can, whatever its primary pointer: an iPad
  // with a trackpad reports a fine pointer yet still raises keys. Gate keyboard behaviour on this.
  export const softKeyboardPossible = () =>
    typeof navigator !== "undefined" && (navigator.maxTouchPoints || 0) > 0;
  // Is the main pointer a finger, i.e. the (pointer: coarse) the stylesheet keys its layout on? A touchscreen
  // laptop and an iPad with a trackpad answer no. Gate layout and mouse-vs-finger behaviour on this.
  export const isTouchPrimary = () =>
    !!(typeof window !== "undefined" && window.matchMedia && window.matchMedia("(pointer: coarse)").matches);
  // Run fn once when el's own CSS animation or transition ends (or is cancelled), so a JS cleanup follows the
  // stylesheet's duration instead of copying it. Events from descendants are ignored. Not for reduced motion:
  // nothing runs there.
  export function afterMotion(el, fn) {
    const types = ["animationend", "animationcancel", "transitionend", "transitioncancel"];
    const done = (ev) => {
      if (ev.target !== el) return;
      types.forEach((t) => el.removeEventListener(t, done));
      fn();
    };
    types.forEach((t) => el.addEventListener(t, done));
  }
