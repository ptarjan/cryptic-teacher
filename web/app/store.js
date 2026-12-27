// What this browser keeps: localStorage, and sessionStorage as store.session.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { beacon } from "./count.js";

  /* Every read and write of browser storage goes through here, so what a failed one means is decided once. Storage
     that is not there (private mode, blocked cookies) is silent: the page works and nothing persists. A full store
     stops saving progress while the grid looks fine, so the solver is told, once per page load, and it is counted. */
  let saveFailedShown = false;
  const isQuota = (e) => !!e && (e.name === "QuotaExceededError" || e.name === "NS_ERROR_DOM_QUOTA_REACHED"
    || e.code === 22 || e.code === 1014);
  function saveFailed() {
    if (saveFailedShown) return;
    saveFailedShown = true;
    beacon("save-failed");
    const box = $("toasts");
    if (!box) return;
    const el = document.createElement("div");
    el.className = "toast";
    el.setAttribute("role", "status");
    el.textContent = "This browser is full, so your progress can't be saved here.";
    el.onclick = () => { if (el.remove) el.remove(); };
    box.appendChild(el);
  }
  // area is a thunk: reading window.localStorage itself throws when blocked.
  const makeStore = (area, onWrite) => ({
    get(key, fallback) {
      try { const v = area().getItem(key); return v ? JSON.parse(v) : fallback; }
      catch (e) { return fallback; }
    },
    set(key, val) {
      let ok = false;
      try { area().setItem(key, JSON.stringify(val)); ok = true; }
      catch (e) { if (isQuota(e)) saveFailed(); }
      if (onWrite) onWrite(key);
      return ok;
    },
    del(key) { try { area().removeItem(key); } catch (e) { /* unavailable */ } if (onWrite) onWrite(key); },
    keys() {
      const out = [];
      try { const a = area(); for (let i = 0; i < a.length; i++) { const k = a.key(i); if (k) out.push(k); } }
      catch (e) { /* unavailable: nothing saved */ }
      return out;
    }
  });
  export const store = makeStore(() => localStorage, (key) => forgetSavedProgress(key));
  store.session = makeStore(() => sessionStorage);

  // Drops the cached list of saved progress (savedProgress in progress.js) when a ct: key is written. It is called
  // by store.set and store.del rather than by each caller, so no new save path can leave the picker stale.
  function forgetSavedProgress(key) {
    if (S.savedCache && String(key).indexOf("ct:") === 0) S.savedCache = null;
  }

  export const stateKey = () => "ct:" + S.P.id;
