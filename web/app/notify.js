import { $ } from "./dom.js";
import { beacon, SYNC_ENDPOINT } from "./count.js";
import { store } from "./store.js";
import { seriesChip, seriesKeys } from "./badges.js";
import { paperGroups, showPanel } from "./picker.js";
import { at } from "./open.js";

  /* ---------- being told when the next one is up ----------
     Which papers this browser wants to hear about, held here and asserted to the sync Worker (sync/push.js), which
     pushes when a puzzle first appears ANNOTATED: it is fetched hours before it has hints.
     Per device, because the browser's push subscription is the address. So this is a setting and never a save, and
     `notify` is in SYNC_RESERVED (count.js), or sync would upload it as a grid. */
  const NOTIFY_KEY = "ct:notify";
  /* The earliest time of day this device may be notified, sent with the papers. Seven in the morning by default,
     because annotation finishes in the small hours. */
  const NOTIFY_AFTER_KEY = "ct:notify-after";
  const NOTIFY_AFTER_DEFAULT = "07:00";
  const notifyAfter = () => {
    const saved = store.get(NOTIFY_AFTER_KEY, null);
    return /^([01]\d|2[0-3]):[0-5]\d$/.test(saved) ? saved : NOTIFY_AFTER_DEFAULT;
  };
  /* The zone travels with the time, because the Worker decides, and it does not run in the solver's zone. */
  const notifyZone = () => {
    try {
      return Intl.DateTimeFormat().resolvedOptions().timeZone || "";
    } catch (e) {
      return "";
    }
  };
  // The public half of the VAPID pair whose private half signs every push; sync/wrangler.toml holds the same key.
  // Replacing either half means replacing both, and kills every subscription taken out under the old one.
  const VAPID_PUBLIC_KEY = "BBaYG5WN1oquOhkTinUjxhbyxNcNM-0VrN_XJ83tnxwH1LoboNch3QIvUFHL7ogMvHjiT1RSCac1hw-4uiASvlY";

  // subscribe() wants the key as bytes. It is base64url without padding, so -_ and the padding are put back for atob.
  function vapidKeyBytes() {
    const b64 = (VAPID_PUBLIC_KEY + "===".slice((VAPID_PUBLIC_KEY.length + 3) % 4))
      .replace(/-/g, "+").replace(/_/g, "/");
    const raw = atob(b64);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return bytes;
  }

  // Without an endpoint to register with, or any one of the three browser APIs, the button is not offered.
  const notifyAvailable = () => !!(SYNC_ENDPOINT && navigator.serviceWorker &&
    window.PushManager && typeof Notification !== "undefined");

  /* On an iPhone or iPad web push works only for a site on the Home Screen. Everything notifyAvailable() looks for is
     present in the browser there and subscribing simply fails, so the panel shows how to fix that instead. iPadOS
     calls itself a Macintosh; a Mac has no touch points, so touch separates them. */
  function iosNeedsHomeScreen() {
    const ua = navigator.userAgent || "";
    const ios = /iPad|iPhone|iPod/.test(ua) ||
      (/Macintosh/.test(ua) && (navigator.maxTouchPoints || 0) > 1);
    return ios && navigator.standalone !== true;
  }

  // Filtered through seriesKeys(), so a paper that leaves the table is not asserted to the Worker forever.
  const notifySeries = () => {
    const saved = store.get(NOTIFY_KEY, null);
    return Array.isArray(saved) ? saved.filter((s) => seriesKeys().includes(s)) : [];
  };

  function notifyNote(msg) {
    const el = $("notify-status");
    if (el) el.textContent = msg;
  }

  function renderNotifyPanel() {
    const list = $("notify-list");
    if (!list) return;
    const when = $("notify-when");
    if (iosNeedsHomeScreen()) {
      list.innerHTML = `<li class="muted small-note">On an iPhone or iPad, a site can only send
        notifications once it is on your Home Screen. Tap Share, then “Add to Home Screen”, open
        the site from that icon, and tick your papers there.</li>`;
      // Nothing can be sent yet, so no time to send it at.
      if (when) when.classList.add("hidden");
      return;
    }
    if (when) {
      when.classList.remove("hidden");
      $("notify-after").value = notifyAfter();
    }
    const on = new Set(notifySeries());
    const { multi, single } = paperGroups();
    const order = multi.flat().concat(single);
    const rank = (s) => (order.includes(s) ? order.indexOf(s) : order.length);
    list.innerHTML = seriesKeys().sort((a, b) => rank(a) - rank(b)).map((s) =>
      `<li><label><input type="checkbox" data-series="${s}"${on.has(s) ? " checked" : ""}>`
      + `${seriesChip(s)}</label></li>`).join("");
  }

  // This browser's subscription, made if it has none. register() is idempotent, so the first tick and the silent
  // refresh below are the same call.
  function pushSubscription() {
    // sw.js is registered UNSTAMPED and must stay out of stamp_assets.py's ASSETS: the URL is the worker's identity,
    // and a new one would register a second worker beside the one holding this device's subscription.
    return navigator.serviceWorker.register(at("sw.js"))
      .then((reg) => reg.pushManager.getSubscription()
        .then((sub) => sub || reg.pushManager.subscribe({
          userVisibleOnly: true, applicationServerKey: vapidKeyBytes(),
        })));
  }

  /* Sends the Worker these papers, at this address. An empty list turns notifications off; there is no separate
     unsubscribe. The Worker's own error text goes on the screen: a refusal is a bug on this side, and "couldn't
     save" would suggest the network. */
  function putNotify(sub, series) {
    return fetch(SYNC_ENDPOINT.replace(/\/$/, "") + "/n", {
      method: "PUT", headers: { "content-type": "application/json" },
      // The hours are read here rather than passed in, so no caller can save papers without them.
      body: JSON.stringify(Object.assign({}, sub.toJSON(), {
        series, after: notifyAfter(), tz: notifyZone(),
      })),
    }).then((r) => r.json().catch(() => null).then((body) => {
      if (!r.ok || !body || body.error) throw new Error((body && body.error) || "HTTP " + r.status);
      return body.series || [];
    }));
  }

  // Ticking saves, one save at a time: two in flight would race and the slower one would be stored. A second tick is
  // QUEUED, never dropped, or the first save's redraw would untick its box.
  //
  // notifyWant is what the panel has been asked for; the store is what the Worker has agreed to. A tick made while
  // a save is in flight must be counted from notifyWant: counted from the store it would undo the tick before it.
  let notifyBusy = false;
  let notifyWant = null;
  const notifyWanted = () => notifyWant || notifySeries();
  function saveNotify(next) {
    notifyWant = next;
    if (notifyBusy) return;
    notifyBusy = true;
    // Redrawn from the store however it ends, so the boxes show what the Worker will act on. If something was ticked
    // meanwhile, the newest set goes out instead and the redraw waits for its answer.
    const done = (msg) => {
      notifyBusy = false;
      if (String(notifyWant) !== String(next)) { saveNotify(notifyWant); return; }
      notifyWant = null;
      renderNotifyPanel();
      notifyNote(msg);
    };
    notifyNote(next.length ? "Saving…" : "Turning notifications off…");
    /* Permission is asked for on the first tick, never on load: an unasked-for prompt gets a site blocked. "denied"
       is final, because the browser will not ask again, so the panel says where to undo it. */
    Promise.resolve(next.length && Notification.permission === "default"
        ? Notification.requestPermission() : Notification.permission)
      .then((perm) => {
        if (next.length && perm !== "granted") {
          done(perm === "denied"
            ? "Your browser is blocking notifications from this site and won’t ask again — "
              + "allow them in the browser’s settings for this site."
            : "You didn’t allow notifications, so none are turned on.");
          return null;
        }
        return pushSubscription();
      })
      .then((sub) => sub && putNotify(sub, next).then((series) => {
        if (series.length) { store.set(NOTIFY_KEY, series); done("Saved."); return; }
        store.del(NOTIFY_KEY);
        // Drop the browser's subscription too, so the next tick asks for a fresh one rather than reviving one that
        // may have been retired.
        return sub.unsubscribe().catch(() => {})
          .then(() => done("Notifications are off — nothing will be sent to this device."));
      }))
      .catch((err) => done("Couldn’t save — please try again (error: " + ((err && err.message) || err) + ")."));
  }

  /* Re-assert the subscription on load, silently. The Worker keeps one for 180 days and only this renews it, so a
     device still in use never expires. It also repairs: a browser may replace its subscription at any time, and the
     Worker would otherwise push to the old address. A failure waits for the next load. */
  export function refreshNotify() {
    if (!notifyAvailable() || iosNeedsHomeScreen()) return;
    const series = notifySeries();
    if (!series.length || Notification.permission !== "granted") return;
    pushSubscription().then((sub) => putNotify(sub, series)).catch(() => {});
  }

  export function bindNotify() {
    if (!notifyAvailable()) $("btn-notify").classList.add("hidden");
    $("btn-notify").onclick = () => {
      if (showPanel("notify-panel")) { renderNotifyPanel(); notifyNote(""); beacon("notify"); }
    };
    $("btn-notify-close").onclick = () => showPanel("notify-panel", false);
    // Bound to the list, because renderNotifyPanel() replaces the boxes after every save.
    $("notify-list").addEventListener("change", (ev) => {
      const box = ev.target;
      const series = box && box.dataset ? box.dataset.series : null;
      if (!series) return;
      const on = new Set(notifyWanted());
      if (box.checked) on.add(series); else on.delete(series);
      // In seriesKeys() order, so what is sent does not depend on the order of the taps.
      saveNotify(seriesKeys().filter((s) => on.has(s)));
    });
    /* The time is stored before anything is sent, so a browser with no papers ticked still remembers it. With none
       ticked nothing is sent, because saveNotify([]) is the unsubscribe. */
    $("notify-after").addEventListener("change", (ev) => {
      const value = (ev.target && ev.target.value) || "";
      if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(value)) { renderNotifyPanel(); return; }
      store.set(NOTIFY_AFTER_KEY, value);
      const series = notifyWanted();
      if (!series.length) { notifyNote("Time saved — now tick a series to get notifications."); return; }
      saveNotify(series);
    });
  }
