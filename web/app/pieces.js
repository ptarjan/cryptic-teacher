// The pieces of the building-blocks rung: which are out, which are free and which are on sale.
import { blocksAt, piecesPaid, piecesPicked } from "./hints.js";
import { blockLetters, buildingBlocks, wholeWord } from "./blocks.js";
import { annOf, entryKey } from "./entry.js";

  // The pieces of the blocks rung, in clue order — the order they are read in
  // and the order the assembly runs in. Every block is one, including the ones
  // whose letters are suppressed: those still show their fragment, which is the
  // whole lesson on a hidden word. A double definition's own halves are not
  // (see senseBlock): the definition rung carries them.
  export const blockPieces = (e) => { const a = annOf(e); return a ? buildingBlocks(a) : []; };
  // How many of them are on screen.
  export function piecesShown(e) {
    const key = entryKey(e);
    if (blocksAt[key] === undefined) {
      // No count on record, paced or not, means nothing extra beyond what the
      // rung being open already implies — never "hand over every remaining
      // piece". A count that should be here but isn't is a reason to hold
      // back, not a reason to dump the lot.
      blocksAt[key] = 0;
    }
    return blocksAt[key];
  }
  // A piece is taken when the count has reached it or the formula took it out
  // of turn. At most 30 pieces can be taken that way (the mask is a 32-bit int);
  // the formula is not offered for a clue with more.
  export const PICKABLE = 30;
  const pickedBit = (e, i) => i < PICKABLE && (((piecesPicked[entryKey(e)] || 0) >> i) & 1) === 1;
  export const pieceTaken = (e, i) => i < piecesShown(e) || pickedBit(e, i);

  // ---------- what Pieces sells: one hint, one piece ----------
  //
  // Paul: the Pieces tab "sometimes gives away the answer a lot and other times
  // costs me a hint". So one rule, the same on every clue: the shape (each
  // piece's role and letter count) is free, pointing at a piece's words is free
  // and a right pointing earns it, and each "Show me" or "Just tell me" hands
  // over exactly one piece for exactly one hint. The piece that would complete
  // the answer is never sold here: it is the Solution's, so a clue of one piece
  // shows its shape and nothing more.
  //
  // A piece with no question in it ever (nothing to point at, or letters the
  // clue prints as they are) is shown free, as part of the shape, rather than
  // folded into the next paid piece: folding would make that one hint buy two
  // pieces, and such a piece has nothing to win and, mostly, nothing the
  // solver cannot already see. A fact about the piece alone, so whether it is
  // free never depends on how the solver got to it.
  export function pieceFree(e, i) {
    const ann = annOf(e), b = blockPieces(e)[i];
    if (!ann || !b) return false;
    if (!blockAskAt(e, i)) return true;
    return !blockLetters(ann, b) && wholeWord(b.gives) !== wholeWord(ann.answer);
  }
  // The piece held back for the Solution, or -1 while two or more pieces with
  // a question are still to come. It is the one such piece not taken; when
  // only free pieces are left untaken, the last of them is held instead, so
  // the shape alone never completes the answer either. Whichever piece the
  // solver leaves to last is the held one: the pieces come in any order.
  export function lastPiece(e) {
    // A blog's ladder has no Solution step to hold a piece for (ladderSteps
    // adds none), so there Pieces is the last word and sells every piece.
    const ann = annOf(e);
    if (!ann || ann.fromBlog) return -1;
    const left = blockPieces(e).map((_, i) => i).filter((i) => !pieceTaken(e, i));
    const asks = left.filter((i) => !pieceFree(e, i));
    return asks.length === 1 ? asks[0] : !asks.length && left.length ? left[left.length - 1] : -1;
  }
  // A piece is out when it is taken, or free and not the one held back.
  export const pieceOut = (e, i) => pieceTaken(e, i) || (pieceFree(e, i) && i !== lastPiece(e));
  // A piece Pieces can still hand over: not out, and not the held one.
  export const pieceSold = (e, i) => i >= 0 && i < blockPieces(e).length && !pieceOut(e, i) && i !== lastPiece(e);
  // How many of those are left. None means Pieces is done and the help button
  // goes on to the Solution.
  export const piecesToSell = (e) => blockPieces(e).filter((_, i) => pieceSold(e, i)).length;
  // The first piece Pieces can still hand over, or -1.
  export const nextPiece = (e) => blockPieces(e).findIndex((_, i) => pieceSold(e, i));
  // The pieces bought outright: the one record of what Pieces charged.
  export function paidPieces(e) {
    const key = entryKey(e);
    return piecesPaid[key] || (piecesPaid[key] = []);
  }

  // Piece `at` of the blocks rung, when it is one that can be pointed at: it has
  // to name a span of the clue and yield letters. Indexed off blockPieces rather
  // than off a filtered list of its own, so question n and piece n are the same
  // piece — two lists would drift the moment a block carried a note and no
  // letters, and then the body's piece 2 sat under question 3.
  export function blockAskAt(e, at) {
    const b = blockPieces(e)[at || 0];
    return b && b.clueFragment && b.gives ? b : null;
  }
