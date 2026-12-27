// The sync panel's wiring, once at boot: the header's button, a code arriving from a scan, the panel's own buttons.
import { $ } from "./dom.js";
import { beacon, SYNC_ENDPOINT } from "./count.js";
import { store } from "./store.js";
import {
  copySyncCode, downloadProgress, joinCode, newSyncCode, readProgressFile, renderSyncPanel, startScan, stopScan,
  syncNote, syncOn, syncPull, syncPush
} from "./sync.js";
import { showPanel } from "./picker.js";
import { setAddress } from "./open.js";

  export function bindSync() {
    // The button is only offered if there is somewhere to sync to. A control
    // that explains it cannot work is worse than no control.
    if (!SYNC_ENDPOINT) $("btn-sync").classList.add("hidden");
    $("btn-sync").onclick = () => {
      if (showPanel("sync-panel")) { renderSyncPanel(); if (syncOn()) syncPull(); beacon("sync"); }
    };
    $("btn-sync-close").onclick = () => showPanel("sync-panel", false);
    openScannedCode();
  }

  function openScannedCode() {
    /* Arriving from a scan. The code is filled in and the panel opened, but
       joining is still a press: a link is a thing anyone can send you, and a
       silent join would pour a stranger's crosswords into these ones. The
       parameter is dropped from the address bar either way, so a bookmark or a
       shared link is of the site and not of somebody's grids. */
    const params = new URLSearchParams(location.search);
    const scanned = (params.get("sync") || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (scanned.length === 8) {
      params.delete("sync");
      const rest = params.toString();
      setAddress(location.pathname + (rest ? "?" + rest : ""));
      showPanel("sync-panel", true);
      const already = store.get("ct:sync", null) === scanned;
      if (!already) $("sync-join-code").value = scanned;
      renderSyncPanel();
      syncNote(already ? "Already syncing with this code."
                       : "Code scanned — press “Use this code” to sync with it.");
    }
  }

  // The panel's own buttons.
  export function bindSyncPanel() {
    $("sync-start").onclick = () => {
      store.set("ct:sync", newSyncCode());
      renderSyncPanel();
      syncNote("Uploading…");
      syncPush();
    };
    $("sync-copy").onclick = copySyncCode;
    $("sync-download").onclick = downloadProgress;
    $("sync-restore").onclick = () => $("sync-file").click();
    $("sync-file").onchange = (ev) => {
      readProgressFile(ev.target.files && ev.target.files[0]);
      ev.target.value = ""; // so choosing the same file again still fires
    };
    $("sync-join").onclick = () => joinCode($("sync-join-code").value);
    // A browser with no camera to offer is not shown a button that asks for one.
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia)
      $("sync-scan").classList.add("hidden");
    $("sync-scan").onclick = startScan;
    $("sync-scan-stop").onclick = () => stopScan("");
    $("sync-stop").onclick = () => {
      // Local progress is deliberately left alone. Stopping sync means "don't
      // send my crosswords anywhere any more", not "throw away my crosswords".
      store.del("ct:sync");
      renderSyncPanel();
    };
  }
