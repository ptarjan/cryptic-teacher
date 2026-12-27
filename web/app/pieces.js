// The pieces of the building-blocks rung: which are out, which are free and which are on sale.
import { blocksAt, piecesPaid, piecesPicked } from "./hints.js";
import { blockLetters, buildingBlocks, wholeWord } from "./blocks.js";
import { annOf, entryKey } from "./entry.js";

  // The pieces of the blocks rung, in clue order. Every block is one, including those whose letters are
  // suppressed: they still show their fragment. A double definition's own halves are not (senseBlock).
  export const blockPieces = (e) => { const a = annOf(e); return a ? buildingBlocks(a) : []; };
  // How many of them are on screen.
  export function piecesShown(e) {
    const key = entryKey(e);
    if (blocksAt[key] === undefined) {
      // No count on record means nothing beyond what the open rung implies, never "every remaining piece".
      blocksAt[key] = 0;
    }
    return blocksAt[key];
  }
  // A piece is taken when the count has reached it or the formula took it out of turn. The mask is a 32-bit int,
  // so at most 30 pieces can be taken that way; the formula is not offered for a clue with more.
  export const PICKABLE = 30;
  const pickedBit = (e, i) => i < PICKABLE && (((piecesPicked[entryKey(e)] || 0) >> i) & 1) === 1;
  export const pieceTaken = (e, i) => i < piecesShown(e) || pickedBit(e, i);

  // ---------- what Pieces sells: one hint, one piece ----------
  //
  // The shape (each piece's role and letter count) is free, a right pointing earns its piece, and each "Show me" or
  // "Just tell me" hands over exactly one piece for one hint. The piece that would complete the answer is never
  // sold here: it is the Solution's, so a clue of one piece shows its shape and nothing more.
  //
  // A piece with no question in it (nothing to point at, or letters the clue prints as they are) is shown free:
  // folding it into the next paid piece would make one hint buy two. A fact about the piece alone, so it never
  // depends on how the solver got to it.
  export function pieceFree(e, i) {
    const ann = annOf(e), b = blockPieces(e)[i];
    if (!ann || !b) return false;
    if (!blockAskAt(e, i)) return true;
    return !blockLetters(ann, b) && wholeWord(b.gives) !== wholeWord(ann.answer);
  }
  // The piece held back for the Solution, or -1 while two or more pieces with a question are still to come. It is
  // the one such piece not taken; when only free pieces are left untaken, the last of them, so the shape alone
  // never completes the answer either.
  export function lastPiece(e) {
    // A blog's ladder has no Solution step to hold a piece for, so there Pieces sells every piece.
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
  // How many of those are left. None: Pieces is done and the help button goes on to the Solution.
  export const piecesToSell = (e) => blockPieces(e).filter((_, i) => pieceSold(e, i)).length;
  // The first piece Pieces can still hand over, or -1.
  export const nextPiece = (e) => blockPieces(e).findIndex((_, i) => pieceSold(e, i));
  // The pieces charged for, by a purchase or a miss: the one record of what Pieces charged.
  export function paidPieces(e) {
    const key = entryKey(e);
    return piecesPaid[key] || (piecesPaid[key] = []);
  }

  // Piece `at` of the blocks rung, when it can be pointed at: it has to name a span of the clue and yield letters.
  // Indexed off blockPieces, not a filtered list, so question n and piece n are the same piece.
  export function blockAskAt(e, at) {
    const b = blockPieces(e)[at || 0];
    return b && b.clueFragment && b.gives ? b : null;
  }
