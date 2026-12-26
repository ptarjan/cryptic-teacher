/* Paul 10-30: "An anagram for part of a clue shouldn't show the wheel the
   building blocks. Only when it is all." A part-anagram's blocks rung carries
   no anagram wheel; a whole-answer anagram's still does.

     node tests/test_part_anagram_ring.js */
"use strict";
const { app, openClue } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

main(async () => {
  const { S } = await app("state"), { addRingLetter, dealWheel, fodderRight } = await app("wheel");
  async function deals(answer, fodder, gives, type = "anagram") {
    const e = await openClue({ text: "A clue", answer, annotation: { type: [type], assembly: { anagrams: [{ fodder, gives }] } } });
    const dealt = dealWheel(e, e.annotation);
    check(dealt === (S.wheelOn === "1-offgrid"), `${answer}: the wheel is in front exactly when it was dealt`);
    return dealt;
  }
  check(!await deals("CHOMPED", "COD HE", "CHOED"), "a part-anagram (CHO(MP)ED) deals nothing");
  check(!await deals("TAR", "RAT", "TAR"), "three letters deal nothing");
  check(!await deals("ORDNELSON", "LONDONERS", "ORDNELSON", "charade"), "a clue not typed anagram deals nothing");
  check(await deals("ORDNELSON", "LONDONERS", "ORDNELSON"), "a whole-answer anagram deals a wheel");
  [..."LONDONER"].forEach(addRingLetter);
  check(!fodderRight(S.pick), "which is not confirmed a letter short");
  addRingLetter("S");
  check(fodderRight(S.pick), "and is once it holds the fodder");
});
