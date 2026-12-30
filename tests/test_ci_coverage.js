/* Every test in tests/ runs in tests.yml, exactly once, and the newest commit
   on every branch is always tested.

   tests.yml has two workflow-level groups per ref, for odd and even run
   numbers, with cancel-in-progress false: a burst of code pushes is at most two
   running suites and two pending, and a newer pending run replaces an older one
   of its group, never the newest of all. A running suite is never cancelled.
   Puzzle-only pushes do not start it (paths-ignore); check.yml dispatches it
   when it has to.

   pages.yml's group exists so two deploys cannot race, and a check living
   there is still wrong: a broken test must never block a site deploy.

   A test can also fail to run by being named something no glob catches, so the
   convention is asserted too: a file in tests/ (or tools/*_test.*) that looks like a test must be
   of a tier (tools/ci_shards.js, tiers). A new test is wired in by being named, and
   a test named something nobody thought of fails here instead of quietly never
   running.

   The workflows run each tier across parallel shards, which adds a third
   way to go quiet: a file of a tier that no shard is handed. So this
   drives tools/ci_shards.js — the splitter the workflows ask —
   at the real shard count and asserts the
   shards partition it: every file in one, none in two, no empty shard.

   And a failure has to reach a check name: `tests-passed` is the one job that
   means the suite is green, so it must need every other job in the workflow.

   Usage: node tests/test_ci_coverage.js */
"use strict";
const fs = require("fs");
const path = require("path");
const { tiers, listed, deal, shards, fast, parts, partReads, lateSet, PAGES, PARTS, SLICED, LATE_SHARDS, CHROME } = require("../tools/ci_shards.js");
const ROOT = path.join(__dirname, "..");
const WORKFLOWS = path.join(ROOT, ".github/workflows");

const { quiet: assert, fails } = require("./_check.js");

// Full-line comments only: this file's own prose says "concurrency:" and the
// workflows' prose says it too, and neither is a declaration.
const undecorated = (text) => text.split("\n")
  .filter((l) => !/^\s*#/.test(l)).join("\n");

const read = (f) => fs.readFileSync(path.join(WORKFLOWS, f), "utf8");
const workflows = fs.readdirSync(WORKFLOWS).filter((f) => /\.ya?ml$/.test(f));
assert(workflows.includes("tests.yml") && workflows.includes("pages.yml"),
  "the repo still has a test workflow and a deploy workflow: " + workflows.join(", "));

const grouped = (f) => /^\s*concurrency\s*:/m.test(undecorated(read(f)));

/* --- the test workflow never cancels a RUNNING suite ---
   Two workflow-level groups per ref (odd and even run numbers), cancel-in-progress
   false: each has one running and one pending, and a newer pending run replaces an
   older one (it shows cancelled; the newer run tests the newer code). */
const testsBody = undecorated(read("tests.yml"));
const odd = ["1", "3", "5", "7", "9"].map((d) => `endsWith(github.run_number, '${d}')`).join(" || ");
const group = "${{ github.event_name == 'workflow_dispatch' && format('tests-dispatch-{0}', github.sha) || " +
  `format('tests-{0}-{1}', github.ref, (${odd}) && 'odd' || 'even') }}`;
const said = testsBody.match(/^concurrency:\s*\n\s+group:\s*>-\n([\s\S]*?)\n\s+cancel-in-progress:\s*false\s*$/m);
assert(said && said[1].trim().split(/\s+/).join(" ") === group,
  "tests.yml has two workflow-level groups per ref, by odd and even run number, and says cancel-in-progress: false");
assert(!/cancel-in-progress:\s*true/.test(testsBody),
  "no group cancels a running suite, so pushes cannot starve it");
/* --- and the deploy is in a group, so a check living there can still be cancelled --- */
assert(grouped("pages.yml"),
  "pages.yml still declares a concurrency group, which is what makes a check " +
  "reachable only from there optional");

/* --- every test entry point is of a tier, or a reader of the built pages --- */
const body = undecorated(read("tests.yml"));
const tier = tiers();
const matches = (rel) => tier.all.includes(rel) || PAGES.includes(rel);

/* A file in tools/ "looks like a test" if its name says so. Anything matching
   that is an entry point unless it is named below — an exclusion has to be
   written down and defended, never inferred from a pattern that happens to miss
   it. Empty today, and that is the honest state: every such file is a test. */
const NOT_A_TEST = [];
const candidates = ["tests", "tools"].flatMap((d) => fs.readdirSync(path.join(ROOT, d))
  .filter((f) => /\.(js|sh|py)$/.test(f) && /test/i.test(f))
  .map((f) => d + "/" + f))
  .sort();
assert(candidates.length > 5, "tests/ still holds the test scripts: " + candidates.length);
NOT_A_TEST.forEach((f) => assert(candidates.includes(f),
  `'${f}' is excused from being a test but is not there any more — drop it from ` +
  "NOT_A_TEST rather than leaving an exclusion that excludes nothing"));

const entryPoints = candidates.filter((f) => !NOT_A_TEST.includes(f));
entryPoints.forEach((f) => assert(matches(f),
  `${f} is a test that nothing uncancellable runs: tools/ci_shards.js, ENTRY does ` +
  "not match its name. Name it so it does, " +
  "or widen ENTRY — do not leave it reachable only from the deploy."));
assert(tier.all.every((f) => entryPoints.includes(f)) && !tier.all.some((f) => path.basename(f).startsWith("_")),
  "a tier holds test entry points alone, and no underscore helper");

// The file this was written for, named so the check cannot pass by finding
// nothing: if smoke_test.js is ever renamed this says so instead of going quiet.
assert(entryPoints.includes("tools/smoke_test.js"),
  "tools/smoke_test.js is still the load-bearing test and still covered here");

/* --- the readers of the built pages, of neither tier, run in the smoke and pages jobs --- */
const left = PAGES;
const smokeJob = body.slice(body.search(/^ {2}smoke:$/m), body.search(/^ {2}pages:$/m));
const pagesJob = body.slice(body.search(/^ {2}pages:$/m), body.search(/^ {2}test:$/m));
assert(left.length > 0 && left.every((f) => entryPoints.includes(f)),
  "the tiers leave out only test entry points: " + left.join(", "));
left.forEach((f) => assert(f === "tools/smoke_test.js" ? smokeJob.includes("node tools/smoke_run.js run") : pagesJob.includes(`node ${f}`),
  `${f} is left out of the shards, so the smoke job or the pages job has to run it`));
// The smoke job is a matrix, each runner taking its own share of the slices: the halves it lists have to be the ones
// the test is told of, or a share of the puzzles is nobody's, and each has to keep its own passes.
const halves = ((smokeJob.match(/^\s*half: \[([^\]]*)\]/m) || [])[1] || "").split(",").map((s) => s.trim());
assert(halves.length > 1 && halves.every((h, i) => h === String(i)), "the smoke job's halves are 0..n-1 in order: " + halves);
assert(smokeJob.includes("--shard ${{ matrix.half }}/${{ strategy.job-total }} --procs 4 ") && smokeJob.includes("--slices 4 --of $((4 * ${{ strategy.job-total }}))"),
  "each half runs its share of the smoke test's slices, and its report knows there are others");
halves.forEach((h) => [smokeJob, pagesJob].forEach((job) => assert(
  job.includes(`restore passes-${h} smoke-push-${h} '~/smoke-push-${h}.json'`) && job.includes(`$HOME/smoke-push-${h}.json`) &&
    new RegExp(`cache_bg\\.sh wait restore [^\\n]*\\bpasses-${h}\\b`).test(job),
  `the smoke and pages jobs read the passes the smoke job's half ${h} saved, once they are there`)));
assert(smokeJob.includes('--save "$HOME/smoke-push-${{ matrix.half }}.json"') && smokeJob.includes("key: smoke-push-${{ matrix.half }}-${{ github.sha }}"),
  "each half saves its own passes");
assert(pagesJob.includes(`--procs ${4 * halves.length} --owed ${(smokeJob.match(/--owed (\d+)/) || [])[1]} `),
  "the pages job plans for the puzzles the smoke job's halves take between them");
// The index the smoke job hands on is this commit's, this run's and this attempt's, under one name on both sides; a job
// stops waiting for it and builds its own (tests/test_handed_index.py).
const testShards = body.slice(body.search(/^ {2}test:$/m));
assert(smokeJob.includes("HANDED: &handed index-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}\n") && [testShards, pagesJob].every((job) => job.includes("HANDED: *handed\n")),
  "the handed index is named by the commit, the run and the attempt");
assert(/CB_KEY="\$HANDED" CB_PATH='~\/handed-index\.tar' bash tools\/bg_job\.sh start hand-index/.test(smokeJob) &&
  /CB_POLL=\d+ CB_KEY="\$HANDED" CB_PATH='~\/handed-index\.tar' bash tools\/cache_bg\.sh bg restore handed\n/.test(testShards) &&
  pagesJob.includes("CB_PATH='~/handed-index.tar' bash tools/cache_bg.sh bg restore handed\n"),
  "the smoke job saves the index where the shards look for it, and they give up waiting in the end");
assert(smokeJob.includes('CT_INDEX_HAND="$HOME/handed-index.tar" bash tools/ci_corpus_index.sh') && smokeJob.includes("bash tools/bg_job.sh wait pack-index || fails+=("),
  "an index the smoke job cannot pack fails that job");
// Before that one, the index the verdict job builds without the puzzle files (tools/light_index.py): under one name too, and
// each push holds it to a build from the files, in the `generated` job.
const generatedJob = body.slice(body.search(/^ {2}generated:$/m), body.search(/^ {2}smoke:$/m));
const verdictJob = body.slice(body.search(/^ {2}tests-passed:$/m));
assert(generatedJob.includes("LIGHT: &light index-light-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}\n") &&
  [smokeJob, pagesJob, testShards, verdictJob].every((job) => job.includes("LIGHT: *light\n")),
  "the early index is named by the commit, the run and the attempt");
assert(/CB_KEY="\$LIGHT" CB_PATH='~\/light-index\.tar' bash tools\/bg_job\.sh start light-index/.test(verdictJob) &&
  verdictJob.includes("python3 tools/light_index.py build ~/light-index.tar"), "the verdict job builds and saves it");
[generatedJob, smokeJob, pagesJob, testShards].forEach((job) => assert(
  /CB_POLL=\d+ CB_KEY="\$LIGHT" CB_PATH='~\/light-index\.tar' bash tools\/cache_bg\.sh bg restore light\n/.test(job),
  "each job that takes the early index looks for it under that name, and gives up in the end"));
assert([smokeJob, pagesJob, testShards].every((job) => /CT_INDEX_LIGHT=['"]\$HOME\/light-index\.tar['"]/.test(job)) && smokeJob.includes("CT_INDEX_HOME=1"),
  "the jobs that read the index take the early one first");
assert(/^\s*check index env -u CT_ROWS_STORE CT_LIGHT_WAIT="bash tools\/cache_bg\.sh wait restore light" \\\n\s*bash -c 'bash tools\/cache_bg\.sh wait restore rows && python3 tools\/light_index\.py check ~\/light-index\.tar'$/m.test(generatedJob) &&
  /for name in schema code prompt integrity index; do/.test(generatedJob), "every push holds the early index to one built from the puzzle files");
// The smoke job builds no pages and leaves out the checks that read them (onPages,
// tools/smoke/harness.js); the pages job runs those. One without the other drops checks in silence.
assert(/CT_SMOKE_PART: app\n/.test(smokeJob) && !/CT_SMOKE_PART=/.test(smokeJob),
  "the smoke job runs the smoke test but for its checks of the built pages");
assert(/^\s*CT_SMOKE_PART=pages node tools\/smoke_test\.js; \} > "\$t\/checks\.log" 2>&1 & checks=\$!\n/m.test(pagesJob) &&
  /^\s*wait "\$checks" \|\| fails\+=/m.test(pagesJob) && pagesJob.includes("tools/build_seo_pages.py --reuse-first"),
  "the pages job builds the pages and runs the smoke test's checks of them");
const sections = fs.readdirSync(path.join(ROOT, "tools/smoke")).filter((f) => f.endsWith(".js"))
  .map((f) => fs.readFileSync(path.join(ROOT, "tools/smoke", f), "utf8")).join("\n");
const paged = [...sections.matchAll(/\bonPages\("(\w+)"/g)].map((m) => m[1]).sort();
const pageChecks = [...((/PAGE_CHECKS = \[([^\]]*)\]/.exec(fs.readFileSync(path.join(ROOT, "tools/smoke_test.js"), "utf8")) || [])[1] || "")
  .matchAll(/"(\w+)"/g)].map((m) => m[1]).sort();
assert(paged.length > 0 && paged.join() === pageChecks.join(),
  `the smoke test holds itself to every check of the built pages: it lists ${pageChecks}, the sections have ${paged}`);

/* --- fast is the default, and the corpus tier is a list that names real scripts --- */
// tests/corpus_tier.txt is the one place a script is declared to need the corpus; the `fast` job runs every other one in a
// checkout without it. A name that is no test (a typo, a deleted or renamed file) would leave its script in the wrong tier.
const corpusTier = listed("corpus_tier.txt"), fastTier = tier.fast;
corpusTier.forEach((f, i) => {
  assert(tier.all.includes(f), `tests/corpus_tier.txt names ${f}, which is ${left.includes(f) ? "of neither tier" : "not a test entry point"}`);
  assert(corpusTier.indexOf(f) === i, `tests/corpus_tier.txt lists ${f} twice`);
});
assert(tier.corpus.length === corpusTier.length && tier.fast.length + tier.corpus.length === tier.all.length &&
  tier.all.every((f) => tier.fast.includes(f) === !corpusTier.includes(f)), "a script is fast when tests/corpus_tier.txt does not list it, and only then");
// So a script lands in the fast tier by mistake when nobody lists it, and tools/run_scripts.py, --light is what fails it there.
listed("light_puzzles.txt").filter((l) => l.startsWith("lists: ")).forEach((l) => assert(fastTier.includes(l.slice(7)),
  `tests/light_puzzles.txt has "${l}", which is not a script of the fast tier`));
["tests.yml", "fast-tests.yml"].forEach((f) => assert((read(f).match(/run_scripts\.py --jobs 8 --light tests\/light_puzzles\.txt /g) || []).length === 2 &&
  !/run_scripts\.py --jobs 8 (?!--light)/.test(read(f)), `${f} runs the fast tier with its few puzzles watched`));
// The fast jobs are a matrix, its verdict job and tests.yml's (tests/test_ci_scope.py holds each to its shard): between
// them they run every script of the list, each slice of a sliced one, once. So do a hand-started run's own, one fewer.
const fastShards = Number((read("fast-tests.yml").match(/^\s*SHARDS: &shards (\d+)/m) || [])[1]);
const fastWant = deal(fastTier), fastDeals = [fast(fastTier, fastShards), shards(fastWant, fastShards - 1)];
fastDeals.forEach((bins) => {
  const dealt = bins.flat();
  assert(fastShards > 2 && bins.every((b) => b.length) && dealt.length === fastWant.length &&
    new Set(dealt).size === fastWant.length && fastWant.every((f) => dealt.includes(f)),
    `the ${bins.length} fast shards run each script of the fast tier once`);
});

/* --- the shards partition the corpus tier --- */
// Asserting the splitter is only worth anything while the workflows are the thing calling it, for parts it knows.
const asked = (f) => [...undecorated(read(f)).matchAll(/node tools\/ci_shards\.js "\$SHARD" "\$SHARDS" (\S+) > /g)].map((m) => m[1]);
const chosen = (f) => [...undecorated(read(f)).matchAll(/\bpart=(\w+)/g)].map((m) => m[1]);
assert(asked("tests.yml").join() === "early,late,$part" && asked("fast-tests.yml").join() === "$part" &&
  ["tests.yml", "fast-tests.yml"].every((f) => chosen(f).join() === "fast,alone,all") && [...asked("tests.yml").slice(0, 2), ...chosen("tests.yml")].every((p) => PARTS[p]),
  "the workflows ask tools/ci_shards.js for their shards: the corpus tier's two parts, and the fast tier's");
// The corpus tier's matrix: the `test` job, not the fast or pages jobs' own.
const testJob = body.slice(body.search(/^ {2}test:$/m));
const shardList = testJob.match(/^\s*shard:\s*\[([^\]]*)\]/m);
assert(shardList, "tests.yml still declares its shards as `shard: [0, 1, ...]` in the test job's matrix");
const shardIds = shardList ? shardList[1].split(",").map((s) => s.trim()).filter(Boolean) : [];
assert(shardIds.length >= 2,
  "and there is more than one of them, or the fan-out is a single job again: " +
  shardIds.join(","));
assert(shardIds.join(",") === shardIds.map((_, i) => String(i)).join(","),
  "and they are 0..n-1 in order, which is what the job passes as its shard " +
  `index alongside strategy.job-total: ${shardIds.join(",")}`);

if (shardIds.length >= 2) {
  const files = tier.corpus;
  // A shard that builds no index has a part of the puzzles (tools/part_checkout.py), and runs only what says which it reads.
  const { reads, groups } = partReads();
  assert(groups.length === shardIds.length - LATE_SHARDS, `tests/part_puzzles.txt has ${groups.length} groups for ${shardIds.length - LATE_SHARDS} shards`);
  parts(files, shardIds.length).early.forEach((s, i) => s.forEach((f) => assert(i < LATE_SHARDS || reads(f),
    `${f} is dealt to shard ${i}, which has some of the puzzles, and tests/part_puzzles.txt does not say which it reads`)));
  const steps = Object.fromEntries(["Check out", "Check out the puzzles this shard's scripts read"].map((name) =>
    [name, (testJob.match(new RegExp(`name: ${name}\\n\\s+if: \\$\\{\\{ (.*) \\}\\}`)) || [])[1]]));
  assert(steps["Check out"] === `matrix.shard < ${LATE_SHARDS}` && steps["Check out the puzzles this shard's scripts read"] === `matrix.shard >= ${LATE_SHARDS}`,
    `the first ${LATE_SHARDS} shards check out every puzzle and the others a part: ${JSON.stringify(steps)}`);
  // The workflow splits the scripts off tests/needs_index.txt (early) and on it (late) separately.
  const late = lateSet();
  late.forEach((f) => assert(files.includes(f),
    `tests/needs_index.txt names ${f}, which is not a corpus-tier test entry point`));
  const { early, late: lateSplit } = parts(files, shardIds.length);
  early.forEach((s) => s.forEach((f) => assert(!late.has(f), `${f} reads the index and would start before it is built`)));
  early.forEach((s, i) => assert(s.length > 0,
    `shard ${i} of ${shardIds.length} is handed no tests — drop a shard rather ` +
    "than paying for a job that passes by running nothing"));
  const placed = [...early.flat(), ...lateSplit.flat()];
  const seen = new Set();
  placed.forEach((f) => {
    assert(!seen.has(f), `${f} is in two shards, so the suite pays for it twice`);
    seen.add(f);
  });
  // A script dealt out by its slices has to have every one of them placed, and the script has to
  // be cut in that many: tests/_slices.py runs a fenced part only in the slice its number names.
  const want = files.flatMap((f) => (SLICED[f] ? Array.from({ length: SLICED[f] }, (_, i) => `${f} ${i}/${SLICED[f]}`) : [f]));
  want.forEach((f) => assert(seen.has(f),
    `${f} is of the corpus tier but lands in no shard, so it runs nowhere`));
  assert(placed.length === want.length,
    `the shards hold ${placed.length} scripts and slices and the tier has ${want.length}`);
  Object.entries(SLICED).forEach(([f, n]) => {
    const own = fs.readFileSync(path.join(ROOT, f), "utf8")
      .match(f.endsWith(".js") ? /require\("\.\/_slices\.js"\)\.parts\((\d+)\)/ : f.endsWith(".sh") ? /^parts (\d+)\b/m : /_slices\.start\(__file__, globals\(\)(?:, slices=(\d+))?(?:, deal="\w+")?\)/);
    assert((files.includes(f) || fastTier.includes(f)) && own && Number(own[1] || 3) === n,
      `tools/ci_shards.js deals ${f} in ${n} slices, and the script cuts itself in ${own && (own[1] || 3)}`);
  });
  // What drives a real Chrome is on shard 0, the one shard that fetches it (tools/arm_chrome.sh).
  const drives = files.filter((f) => /(?:mobile_browser|site_opens)(?:\.js)?"/.test(fs.readFileSync(path.join(ROOT, f), "utf8")));
  assert(drives.length > 0 && drives.join() === [...CHROME].sort().join(),
    `tools/ci_shards.js, CHROME lists ${[...CHROME].join(", ")}; tools/mobile_browser.js or tools/site_opens.js is used by ${drives.join(", ")}`);
  drives.forEach((f) => assert(lateSplit[0].includes(f), `${f} needs Chrome and is not on shard 0`));
  assert(/if \[ "\$SHARD" = 0 \]; then\n[^\n]*arm_chrome\.sh get'/.test(testJob) && /export CHROMIUM=/.test(testJob),
    "tests.yml has shard 0 fetch Chrome and names it to the scripts");
  // Only the first LATE_SHARDS shards unpack the shims and build the index, so what reads it is on those.
  lateSplit.forEach((s, i) => assert(i < LATE_SHARDS || !s.length,
    `shard ${i} is dealt ${s.join(", ")}, which read the index, and builds none`));
}

/* --- one check name carries the verdict --- */
// The red-CI alarm keys on `tests-passed`. A job it does not need is a job that can
// go red without turning that check red.
// Two-space keys under `jobs:` and nowhere else — `on:` has children indented
// the same way, and `push` is not a job.
const jobsBlock = body.slice(body.search(/^jobs:\s*$/m));
const jobs = [...jobsBlock.matchAll(/^ {2}([A-Za-z0-9_-]+):$/gm)].map((m) => m[1]);
assert(jobs.length >= 2, "tests.yml still declares jobs: " + jobs.join(", "));
assert(jobs.includes("tests-passed"),
  "tests.yml still has a `tests-passed` job, the one check name that means the " +
  "suite is green: " + jobs.join(", "));
// It asks GitHub for the conclusion of every job of the run and waits until JOBS of them have one (tests/test_ci_scope.py
// runs that script), so JOBS has to be all there are: one a job, or one for each entry of its matrix. One short, and
// the last job could go red after the verdict.
const jobBodies = jobsBlock.split(/^(?= {2}[A-Za-z0-9_-]+:$)/m).slice(1);
assert(jobBodies.length === jobs.length, `each job's text is found: ${jobBodies.length} of ${jobs.length}`);
const others = jobBodies.filter((b) => !b.startsWith("  tests-passed:")).reduce((n, b) => {
  const matrix = b.match(/^\s*matrix:\s*\n\s*[a-z]+: \[([^\]]*)\]\s*$/m);
  assert(matrix || !/^\s*matrix:/m.test(b), "a job's matrix is one literal list, so its jobs can be counted: " + b.slice(0, 40));
  return n + (matrix ? matrix[1].split(",").length : 1);
}, 0);
const verdict = jobBodies.find((b) => b.startsWith("  tests-passed:")) || "";
const counted = Number((verdict.match(/^\s*JOBS: (\d+)/m) || [])[1]);
assert(counted === others,
  `tests-passed waits for ${counted} jobs and the run has ${others} others: a job it does not count can fail without failing it`);
assert(/^ {2}tests-passed:[\s\S]*?^\s*if:\s*always\(\)\s*$/m.test(body),
  "and it runs with `if: always()`, or a failed shard skips it, and a green run " +
  "that skips it leaves the red-CI alarm standing");

console.log(fails.length
  ? `${fails.length} failure(s)`
  : `ok: ${entryPoints.length} test entry point(s), all run by tests.yml across ` +
    `${shardIds.length} shard(s)`);
process.exit(fails.length ? 1 : 0);
