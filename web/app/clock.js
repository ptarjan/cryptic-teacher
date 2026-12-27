// The solve clock: S.timing, saved with the progress.
import { S } from "./state.js";
import { stateKey, store } from "./store.js";

  // S.timing is { startedAt, lastAt, activeMs, solvedAt, solvedMs }; see sync/merge.js. Whether a solve was clean is
  // derived from the hint ledger, not copied in here.
  //
  // Elapsed time is not solving time: only gaps between saves short enough to be one sitting are added up. The
  // limit is long on purpose, since staring at a clue for four minutes is solving it.
  export const IDLE_MS = 5 * 60 * 1000;
  export const timingStarted = () => {
    const s = store.get(stateKey(), null);
    return !!(s && s.timing && s.timing.lastAt);
  };
  // Time only counts while the puzzle is in front of you. Going away banks the sitting up to that moment
  // (pauseTiming); coming back starts a new one, or the time away would count as part of the gap.
  export function resumeTiming() {
    const s = store.get(stateKey(), null);
    if (!s || !s.timing || !s.timing.lastAt) return;
    s.timing.lastAt = Date.now();
    store.set(stateKey(), s);
    S.timing = s.timing;
  }
