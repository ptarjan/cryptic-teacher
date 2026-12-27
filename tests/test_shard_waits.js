/* loadShards answers a caller only when every shard it asked for is in the list, whoever fetched it.

     node tests/test_shard_waits.js */
"use strict";
const { main, plain: check } = require("./_check.js");
const { page } = require("./_page.js");

const KEYS = ["genius/2024", "genius/2025", "genius/2026"];
page();
Object.assign(window.CRYPTIC_INDEX, { partial: true,
  idx: { live: { manifest: Object.fromEntries(KEYS.map((k) => [k, "v1"])) }, stat: {} } });
window.ctIdx = { order: (a, b) => (a.id < b.id ? 1 : -1),
                 expandShard: (key) => [{ id: key.replace("/", "-"), series: "genius", number: key.slice(-4) }] };
document.getElementById("picker-panel").classList.add("hidden");
const out = {};   // year -> what answers its fetch
let asked = 0;
window.fetch = (url) => { asked++; return new Promise((ok) => { out[/-(\d+)\./.exec(url)[1]] = ok; }); };
const tick = () => new Promise((ok) => setTimeout(ok, 5));
const answer = async (year, ok = true) => { out[year]({ ok, status: ok ? 200 : 404, json: () => Promise.resolve({}) }); await tick(); };
const listed = (year) => window.CRYPTIC_INDEX.puzzles.some((p) => p.id === "genius-" + year);

main(async () => {
  const { loadShards, listFull } = await import("../web/app/index.js");
  const said = {};
  const ask = (name, keys) => loadShards(keys, (ok) => { (said[name] = said[name] || []).push(ok); });
  const got = (name) => JSON.stringify(said[name] || []);

  ask("both", KEYS.slice(0, 2));
  ask("one", KEYS.slice(0, 1));
  await tick();
  check(asked === 2, "a shard already on its way is not asked for twice: " + asked);
  check(got("one") === "[]", "a caller whose shard is still on its way is not answered: " + got("one"));
  await answer("2024");
  check(got("one") === "[true]" && listed("2024"), "it is answered once the shard is in, with its rows listed: " + got("one"));
  check(got("both") === "[]", "the caller with another shard out still waits: " + got("both"));
  ask("again", KEYS.slice(0, 1));
  check(got("again") === "[true]" && asked === 2, "a shard that is in answers at once: " + got("again"));
  await answer("2025");
  check(got("both") === "[true]" && listed("2025"), "and is answered when its last one is in: " + got("both"));

  ask("first", KEYS.slice(2));
  ask("second", KEYS.slice(2));
  await answer("2026", false);
  check(got("first") === "[false]" && got("second") === "[false]", "a failed fetch is told to all who waited: " + got("first") + got("second"));
  check(!listFull(), "and the list stays partial");
  ask("retry", KEYS.slice(2));
  await answer("2026");
  check(got("retry") === "[true]" && listFull(), "asked for again, it is fetched again and the list is whole: " + got("retry"));
});
