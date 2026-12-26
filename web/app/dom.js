  // ---------- tiny helpers ----------
  export const $ = (id) => document.getElementById(id);
  // Where the current clue lives. CLUE_PHONE_MQ: pinned (sticky) above the grid.
  // PIN_CLUE_MQ: every layout whose page scrolls, so the clue is moved out of the
  // panel. Must match the @media rules in web/app.css exactly.
  export const CLUE_PHONE_MQ = "(max-width: 700px)";
  export const PIN_CLUE_MQ = CLUE_PHONE_MQ + ", ((max-width: 1079px) or (pointer: coarse)) and (not ((min-width: 1280px) and (min-aspect-ratio: 13/10) and (min-height: 560px)))";
  // A phone's grid is short, so the row sits above it, a thumb's reach from the
  // hints; a tablet's grid is a screen tall, so the row sits right above the hint
  // panel, static, as the head of the hint card (the .near-panel class).
  export const clueNearPanel = () => !!window.matchMedia && matchMedia(PIN_CLUE_MQ).matches && !matchMedia(CLUE_PHONE_MQ).matches;
  // The one answer to "does this visitor want motion cut": every animation, JS
  // or CSS driven, asks here (the stylesheet's own @media block is the same
  // query, so the two cannot disagree).
  export function reduceMotion() {
    return !!(typeof window !== "undefined" && window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }
  // Two different questions that "is this a touch device" used to blur together.
  // softKeyboardPossible(): can focusing a field raise an on-screen keyboard?
  // Any touch screen can, whatever its primary pointer: an iPad with a trackpad
  // reports a fine pointer yet still raises keys. Gate keyboard behaviour on this.
  export const softKeyboardPossible = () =>
    typeof navigator !== "undefined" && (navigator.maxTouchPoints || 0) > 0;
  // isTouchPrimary(): is the main pointer a finger, i.e. the (pointer: coarse)
  // the stylesheet keys its layout on? A touchscreen laptop answers no, and an
  // iPad with a trackpad answers no. Gate layout and mouse-vs-finger behaviour
  // (autofocus a search box, scroll a panel into view) on this.
  export const isTouchPrimary = () =>
    !!(typeof window !== "undefined" && window.matchMedia && window.matchMedia("(pointer: coarse)").matches);
  // Run fn once when el's own CSS animation or transition ends (or is cancelled),
  // so a JS cleanup follows the stylesheet's duration instead of copying it.
  // Events from descendants are ignored. Not for reduced motion: nothing runs there.
  export function afterMotion(el, fn) {
    const types = ["animationend", "animationcancel", "transitionend", "transitioncancel"];
    const done = (ev) => {
      if (ev.target !== el) return;
      types.forEach((t) => el.removeEventListener(t, done));
      fn();
    };
    types.forEach((t) => el.addEventListener(t, done));
  }
