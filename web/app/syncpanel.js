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
    // With nowhere to sync to, no button.
    if (!SYNC_ENDPOINT) $("btn-sync").classList.add("hidden");
    $("btn-sync").onclick = () => {
      if (showPanel("sync-panel")) { renderSyncPanel(); if (syncOn()) syncPull(); beacon("sync"); }
    };
    $("btn-sync-close").onclick = () => showPanel("sync-panel", false);
    openScannedCode();
  }

  function openScannedCode() {
    /* Arriving from a scan. The code is filled in, but joining still takes a press: anyone can send a link, and a
       silent join would merge a stranger's crosswords into these. The parameter leaves the address bar either way,
       so a bookmark or shared link does not carry the code. */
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
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia)
      $("sync-scan").classList.add("hidden");
    $("sync-scan").onclick = startScan;
    $("sync-scan-stop").onclick = () => stopScan("");
    $("sync-stop").onclick = () => {
      // Stopping sync leaves local progress alone.
      store.del("ct:sync");
      renderSyncPanel();
    };
  }
