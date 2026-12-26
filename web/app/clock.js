// The solve clock: S.timing, saved with the progress.
import { S } from "./state.js";
import { stateKey, store } from "./store.js";

  // { startedAt, lastAt, activeMs, solvedAt, solvedMs } — see sync/merge.js.
  // The page reads only the dates (solvedAt, lastAt), for the stats ledger and
  // the streak. The durations are recorded because a solve-time index (the
  // SNITCH divides your time by your own six-month average) can only ever be
  // built out of history that was already being kept, and there is no such
  // index for the Guardian, the Independent, the Observer or the Telegraph —
  // see tools/difficulty.py. Whether a solve was clean stays derivable from
  // hintsShown and revealsUsed rather than being copied in here.
  // All of it is in S.timing.
  //
  // Elapsed time is not solving time: a crossword is done on a bus, then in an
  // evening, and the wall clock counts the day in between. Only gaps short
  // enough to be one sitting are added up. Long is deliberate — staring at a
  // clue for four minutes IS solving it.
  export const IDLE_MS = 5 * 60 * 1000;
  // Time only counts while the puzzle is in front of you. The gap between two
  // saves is the sitting, so a tab left open behind another window would bank
  // the whole interval as solving. Going away banks the sitting up to that
  // moment and ends it; coming back starts a new one, so the time away is not
  // counted at all.
  export const timingStarted = () => {
    const s = store.get(stateKey(), null);
    return !!(s && s.timing && s.timing.lastAt);
  };
  export function resumeTiming() {
    const s = store.get(stateKey(), null);
    if (!s || !s.timing || !s.timing.lastAt) return;
    s.timing.lastAt = Date.now();
    store.set(stateKey(), s);
    S.timing = s.timing;
  }
