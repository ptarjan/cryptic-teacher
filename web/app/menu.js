// The menu on the title row (paper mode's switch, print, clear word; reset puzzle is reset.js's) and paper mode's two
// buttons.
import { S } from "./state.js";
import { tourAgain } from "./newcomer.js";
import { $ } from "./dom.js";
import { saveState } from "./progress.js";
import { endPaper, paperHides, togglePaper, verifyPaper } from "./paper.js";
import { currentLight } from "./model.js";
import { gridEntry } from "./select.js";
import { copyOver } from "./cube.js";
import { addLetter, clearCell, typeLetter } from "./typing.js";
import { entryCells } from "./check.js";
import { refreshAll } from "./open.js";

  export function bindMenu() {
    // Closed by a second tap on its button, a tap anywhere else, Escape, or pressing a button in it. The paper
    // mode switch leaves it open.
    function toggleMenu(open) {
      $("puzzle-menu").classList.toggle("hidden", !open);
      $("menu-btn").setAttribute("aria-expanded", open ? "true" : "false");
    }
    $("menu-btn").onclick = (ev) => {
      if (ev.stopPropagation) ev.stopPropagation();
      toggleMenu($("puzzle-menu").classList.contains("hidden"));
    };
    $("puzzle-menu").addEventListener("click", (ev) => {
      if (ev.stopPropagation) ev.stopPropagation();
      const t = ev.target;
      if (t && t.tagName === "BUTTON") toggleMenu(false);
    });
    document.addEventListener("click", () => toggleMenu(false));
    // On the menu and its button, not the document: the document's keydown is the typing handler, and focus is in
    // the menu only when it was reached by keyboard.
    const menuEsc = (ev) => { if (ev.key === "Escape") { toggleMenu(false); $("menu-btn").focus(); } };
    $("menu-btn").addEventListener("keydown", menuEsc);
    $("puzzle-menu").addEventListener("keydown", menuEsc);
    $("add-letter").onmousedown = (ev) => ev.preventDefault();   // the keyboard stays up
    $("add-letter").onclick = addLetter;
    for (const [id, sign] of [["sharp-key", "#"], ["flat-key", "\u266d"]]) {
      $(id).onmousedown = (ev) => ev.preventDefault();
      $(id).onclick = () => typeLetter(sign);
    }
    if ($("alphabet-keys")) {
      $("alphabet-keys").onmousedown = (ev) => ev.preventDefault();
      $("alphabet-keys").onclick = (ev) => { const key = ev.target.closest("[data-letter]"); if (key) typeLetter(key.dataset.letter); };
    }
    if ($("draw-bars")) $("draw-bars").onclick = () => { S.barring = !S.barring; S.blocking = false; refreshAll(); };
    if ($("draw-blocks")) $("draw-blocks").onclick = () => { S.blocking = !S.blocking; S.barring = false; refreshAll(); };
    $("paper-done").onclick = () => { if (paperHides()) verifyPaper(); };
    $("paper-reveal").onclick = () => { if (paperHides()) endPaper(); };
    $("paper-toggle").onchange = () => togglePaper($("paper-toggle").checked);
    // What reaches the paper is the stylesheet's business ("print" in web/app.css), so the browser's own Print
    // command gives the same sheet.
    $("print-puzzle").onclick = () => window.print();
    if ($("show-tour")) $("show-tour").onclick = tourAgain;
    $("clear-entry").onclick = () => {
      const e = gridEntry();
      const light = !e && currentLight();
      if (light) light.forEach(clearCell);
      if (light) { refreshAll(); saveState(); }
      if (!e) return;
      entryCells(e).forEach((c) => { if (!c.printed) { c.letter = ""; c.wrong = false; c.revealed = false; copyOver(c); } });
      refreshAll(); saveState();
    };
  }
