import { $ } from "./dom.js";
import { beacon, SYNC_ENDPOINT } from "./count.js";
import { store } from "./store.js";
import { seriesChip, seriesKeys } from "./badges.js";
import { paperGroups, showPanel } from "./picker.js";
import { at } from "./open.js";

  /* ---------- being told when the next one is up ----------
     Which papers this browser wants to hear about, held here and asserted to
     sync/worker.js, which pushes when a puzzle first appears ANNOTATED — the
     hint ladder is the thing worth being woken for, and a puzzle is fetched
     hours before it has one.

     Per DEVICE, and it cannot be anything else: the subscription a browser
     hands out IS the address, there is no account to hang it off, and the sync
     code deliberately names a pile of crosswords rather than a person. So this
     is a setting and never a save — hence `notify` in SYNC_RESERVED, without
     which the scan above would upload it as though it were a grid. */
  const NOTIFY_KEY = "ct:notify";
  /* The earliest time of day this device is willing to be woken, held next to
     the papers and sent with them.

     Seven in the morning by default, because the annotation run finishes in the
     small hours and a notification then would arrive in the middle of the
     night. A device that never opens the panel still gets the
     default: refreshNotify() re-asserts on every load, so the hold arrives with
     the next page view rather than waiting for someone to go looking for it. */
  const NOTIFY_AFTER_KEY = "ct:notify-after";
  const NOTIFY_AFTER_DEFAULT = "07:00";
  const notifyAfter = () => {
    const saved = store.get(NOTIFY_AFTER_KEY, null);
    return /^([01]\d|2[0-3]):[0-5]\d$/.test(saved) ? saved : NOTIFY_AFTER_DEFAULT;
  };
  /* The zone travels with the time, because the Worker is the one that decides.
     "07:00" on its own means seven o'clock wherever Cloudflare happened to run
     the cron, which is nowhere anybody lives. */
  const notifyZone = () => {
    try {
      return Intl.DateTimeFormat().resolvedOptions().timeZone || "";
    } catch (e) {
      return "";
    }
  };
  // The public half of the VAPID pair whose private half signs every push in
  // sync/wrangler.toml. A push service checks a subscription against the key
  // that signed for it, so the two are one pair: replacing either means
  // replacing both, and every subscription taken out under the old one is dead.
  const VAPID_PUBLIC_KEY = "BBaYG5WN1oquOhkTinUjxhbyxNcNM-0VrN_XJ83tnxwH1LoboNch3QIvUFHL7ogMvHjiT1RSCac1hw-4uiASvlY";

  // subscribe() wants that key as bytes. It is published as base64url — base64
  // with -_ for +/ and the padding dropped — so both are put back before atob.
  function vapidKeyBytes() {
    const b64 = (VAPID_PUBLIC_KEY + "===".slice((VAPID_PUBLIC_KEY.length + 3) % 4))
      .replace(/-/g, "+").replace(/_/g, "/");
    const raw = atob(b64);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return bytes;
  }

  // The same rule the Sync button follows: a control that explains it cannot
  // work is worse than no control. No endpoint to register with, or a browser
  // without any one of these three, and the button is not offered at all.
  const notifyAvailable = () => !!(SYNC_ENDPOINT && navigator.serviceWorker &&
    window.PushManager && typeof Notification !== "undefined");

  /* Web push on an iPhone or iPad works only for a site added to the Home
     Screen. Everything notifyAvailable() looks for is present in the browser
     there and subscribing simply fails, so this is the one case where the panel
     opens on a sentence instead of tickboxes — the sentence being the only
     thing that fixes it. iPadOS calls itself a Macintosh, and a Mac has neither
     touch points nor navigator.standalone, so touch is what separates them. */
  function iosNeedsHomeScreen() {
    const ua = navigator.userAgent || "";
    const ios = /iPad|iPhone|iPod/.test(ua) ||
      (/Macintosh/.test(ua) && (navigator.maxTouchPoints || 0) > 1);
    return ios && navigator.standalone !== true;
  }

  // Read back through seriesKeys(), so a paper that leaves the table stops
  // being ticked here rather than being asserted to the Worker forever.
  const notifySeries = () => {
    const saved = store.get(NOTIFY_KEY, null);
    return Array.isArray(saved) ? saved.filter((s) => seriesKeys().includes(s)) : [];
  };

  function notifyNote(msg) {
    const el = $("notify-status");
    if (el) el.textContent = msg;
  }

  // The list of papers is seriesKeys() and nothing else: a second list is the
  // one that would not be complete as papers are added.
  function renderNotifyPanel() {
    const list = $("notify-list");
    if (!list) return;
    const when = $("notify-when");
    if (iosNeedsHomeScreen()) {
      list.innerHTML = `<li class="muted small-note">On an iPhone or iPad, a site can only send
        notifications once it is on your Home Screen. Tap Share, then “Add to Home Screen”, open
        the site from that icon, and tick your papers there.</li>`;
      // Nothing here can be notified yet, so a time to be notified AT is a
      // control that promises something the browser will not do.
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

  // This browser's subscription, made if it has not got one. register() is
  // idempotent and getSubscription() answers out of what the browser already
  // holds, so the first tick and the silent refresh below are the same call.
  function pushSubscription() {
    // sw.js is registered UNSTAMPED and must stay out of stamp_assets.py's
    // ASSETS: the URL is the worker's identity, so a hash on it registers a
    // second worker beside the one already holding this device's subscription.
    return navigator.serviceWorker.register(at("sw.js"))
      .then((reg) => reg.pushManager.getSubscription()
        .then((sub) => sub || reg.pushManager.subscribe({
          userVisibleOnly: true, applicationServerKey: vapidKeyBytes(),
        })));
  }

  /* The whole conversation with the Worker: these papers, at this address.

     An empty list is how it is turned off, so there is one code path and no
     separate unsubscribe — "tell me about nothing" and "forget this device" are
     the same request, and two of them would be two states to hold in step.

     The Worker says which part of the subscription it would not take, and that
     sentence goes on the screen: it can only ever be a bug on this side, and
     "couldn't save" would send whoever hits it looking at their wifi. */
  function putNotify(sub, series) {
    return fetch(SYNC_ENDPOINT.replace(/\/$/, "") + "/n", {
      method: "PUT", headers: { "content-type": "application/json" },
      // The quiet hours are read here rather than passed in, so every caller —
      // a tick, a change of time, the silent refresh on load — sends the same
      // three things and there is no path that saves papers without them.
      body: JSON.stringify(Object.assign({}, sub.toJSON(), {
        series, after: notifyAfter(), tz: notifyZone(),
      })),
    }).then((r) => r.json().catch(() => null).then((body) => {
      if (!r.ok || !body || body.error) throw new Error((body && body.error) || "HTTP " + r.status);
      return body.series || [];
    }));
  }

  // Ticking saves, so there is no save button to leave unpressed — and one save
  // at a time, because two boxes tapped in a second would otherwise race and the
  // slower answer would be the one stored.
  //
  // The second tick is QUEUED, never dropped: a dropped tick would be
  // repainted from the store by the first save's redraw, and its box would
  // come back unticked.
  //
  // notifyWant is what the panel has been ASKED for; the store is what the
  // Worker has agreed to. Between a tick and its answer the two differ, and a
  // tick made in that window must be counted from the former: counted from the
  // store it silently undoes the tick before it.
  let notifyBusy = false;
  let notifyWant = null;
  const notifyWanted = () => notifyWant || notifySeries();
  function saveNotify(next) {
    notifyWant = next;
    if (notifyBusy) return;
    notifyBusy = true;
    // Redrawn from the store however it ends, so the boxes show what the Worker
    // will actually act on. A tick left standing over a save that failed is the
    // panel promising a notification nobody is going to send. Unless something
    // was ticked while this was in flight: then the newest set goes out instead,
    // and the redraw waits for an answer about what is actually on screen.
    const done = (msg) => {
      notifyBusy = false;
      if (String(notifyWant) !== String(next)) { saveNotify(notifyWant); return; }
      notifyWant = null;
      renderNotifyPanel();
      notifyNote(msg);
    };
    notifyNote(next.length ? "Saving…" : "Turning notifications off…");
    /* Permission is asked for on the first tick and never on load: a prompt
       nobody asked for is how a site gets permanently blocked. And "denied" is
       final — the browser will not ask again however often we do — so the panel
       says where to undo it rather than leaving a box that looks live. */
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
        // Nothing on the server points at this browser now, so the address it is
        // still holding is dead weight: dropping it means the next tick asks for
        // a fresh one instead of reviving one that may already have been retired.
        return sub.unsubscribe().catch(() => {})
          .then(() => done("Notifications are off — nothing will be sent to this device."));
      }))
      .catch((err) => done("Couldn’t save — please try again (error: " + ((err && err.message) || err) + ")."));
  }

  /* Re-assert the subscription on load, in the background.

     The Worker keeps one for 180 days and this is the only thing that winds that
     clock, so a device still being opened never expires while one that has
     stopped drops off by itself. It is the repair, too: a browser may retire a
     subscription and mint a new one whenever it likes, and the address left
     behind is otherwise found out only by pushing at it and failing.

     Silent either way. Nobody asked for it, nothing on screen is about it, and
     a load that cannot reach the Worker has the next load to try again. */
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
    // Bound to the list and not to the boxes, because renderNotifyPanel() throws
    // the boxes away and builds new ones after every save.
    $("notify-list").addEventListener("change", (ev) => {
      const box = ev.target;
      const series = box && box.dataset ? box.dataset.series : null;
      if (!series) return;
      const on = new Set(notifyWanted());
      if (box.checked) on.add(series); else on.delete(series);
      // Ordered off seriesKeys(), so what goes on the wire does not depend on
      // which box was tapped first.
      saveNotify(seriesKeys().filter((s) => on.has(s)));
    });
    /* The time is stored first and asserted second, so a browser with no papers
       ticked still remembers it — saveNotify([]) is the unsubscribe, and running
       it here would turn "not before eight" into "never". */
    $("notify-after").addEventListener("change", (ev) => {
      const value = (ev.target && ev.target.value) || "";
      if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(value)) { renderNotifyPanel(); return; }
      store.set(NOTIFY_AFTER_KEY, value);
      const series = notifyWanted();
      if (!series.length) { notifyNote("Time saved — now tick a series to get notifications."); return; }
      saveNotify(series);
    });
  }
