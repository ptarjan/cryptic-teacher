set -uo pipefail
base=c0a5d6d846aae93b044e4ae6b2f76f08caa2dfc5   # master before the refactor
head=$(git rev-parse HEAD)
tools3="tools/prereset_plan.py tools/weekly_usage.py tools/solutions_wanted.py"
rc=0
mkdir -p _proof/before
for f in $tools3; do git show "$base:$f" > "_proof/before/${f#tools/}"; done

echo "::group::cases"
python3 _proof/cases.py old /tmp/old.json > /tmp/old.txt || { echo OLD RED; rc=1; }
python3 _proof/cases.py new /tmp/new.json > /tmp/new.txt || { echo NEW RED; rc=1; }
cat /tmp/old.txt /tmp/new.txt
python3 _proof/compare.py
echo "::endgroup::"

echo "::group::mutations"
mutate() {   # test tool sed-expression
  sed -i "$3" "tools/$2"
  if git diff --quiet "tools/$2"; then echo "MUTATION $1: sed changed nothing"; rc=1; return; fi
  git diff -U0 "tools/$2" | grep '^[-+][^-+]'
  if python3 "tests/$1" > /tmp/m.txt 2>&1; then echo "MUTATION $1: STAYED GREEN"; rc=1; else echo "MUTATION $1: red"; fi
  grep -m3 -E "FAIL|Error" /tmp/m.txt; tail -1 /tmp/m.txt
  git checkout -q -- "tools/$2"
}
mutate test_planner_width.py prereset_plan.py 's/^LOAD_PER_CORE = 4/LOAD_PER_CORE = 40/'
mutate test_planner_spend.py prereset_plan.py 's/^NO_TRANSCRIPTS = frozenset({"tool-results", /NO_TRANSCRIPTS = frozenset({/'
mutate test_planner_resets.py prereset_plan.py 's/^NATURAL_SLACK_S = 3600/NATURAL_SLACK_S = 0/'
mutate test_planner_queue.py prereset_plan.py 's/^COMMON_TAGS = {"pangram", "barred"}/COMMON_TAGS = {"barred"}/'
mutate test_planner_backlog.py prereset_plan.py 's/^LAST = \["canberra"\]/LAST = []/'
mutate test_planner_rows.py prereset_plan.py '/^FULL_WALK_SECS = /s/6 \* 3600))/0))/'
mutate test_solutions_wanted.py solutions_wanted.py 's/^MOSTLY = 0.8/MOSTLY = 0.9/'
mutate test_weekly_usage.py weekly_usage.py 's/^PCT_MAX_AGE_HOURS = 6/PCT_MAX_AGE_HOURS = 600/'
echo "--- the nightly's flag"; python3 tools/weekly_usage.py --self-test; echo "-> $?"
echo "::endgroup::"

echo "::group::timing"
since() { echo "$(echo "$(date +%s.%N) - $1" | bc)s"; }
for n in 1 2 3; do
  cp _proof/before/prereset_plan.py _proof/before/solutions_wanted.py tools/
  s=$(date +%s.%N); python3 tools/awake.py --self-test >/dev/null; python3 tools/prereset_plan.py --self-test | tail -1
  echo "TIME old test_prereset_plan.sh: $(since "$s")"
  git checkout -q -- tools
  s=$(date +%s.%N); bash tests/test_awake.sh >/dev/null
  for t in tests/test_planner_*.py tests/test_solutions_wanted.py; do a=$(date +%s.%N); python3 "$t" | tail -1; echo "TIME  $t $(since "$a")"; done
  echo "TIME new, one after another: $(since "$s")"
  s=$(date +%s.%N); ls tests/test_awake.sh tests/test_planner_*.py tests/test_solutions_wanted.py | python3 tools/run_scripts.py --jobs 8 >/dev/null || echo run_scripts failed
  echo "TIME new, side by side as the tier runs them: $(since "$s")"
  s=$(date +%s.%N); python3 tests/test_weekly_usage.py | tail -1; echo "TIME test_weekly_usage (in no tier before): $(since "$s")"
done
echo "::endgroup::"

echo "::group::flags"
python3 tools/fetch_puzzle.py --reindex >/dev/null && python3 tools/build_abbreviations.py >/dev/null
export NOW=$(date +%s)
cp -r _proof /tmp/proof
for run in old new old2; do
  case $run in new) git checkout -q "$head" -- $tools3 ;; *) git checkout -q "$base" -- $tools3 ;; esac
  bash /tmp/proof/flags.sh "/tmp/flags-$run.txt"
  git checkout -q "$head" -- $tools3
  echo "FLAGS $run: $(grep -c '^\$ ' "/tmp/flags-$run.txt") commands, $(wc -l < "/tmp/flags-$run.txt") lines"
done
echo "FLAGS old vs old again (noise):"; diff /tmp/flags-old.txt /tmp/flags-old2.txt | head -60
echo "FLAGS old vs new:"; diff /tmp/flags-old.txt /tmp/flags-new.txt | head -120
echo "FLAGS end"; grep -E '^(\$|->)' /tmp/flags-new.txt
git stash -u -q; git checkout -q "$base"; echo "KEY before $(python3 tools/code_reach.py file_archive_org_puzzles scan | tail -1)"; git checkout -q "$head"
echo "FAILING in both:"; awk '/^\$ .*(--backlog|solve 5|--tsv|--refresh-bridge)/{p=1;n=0} p{n++; if (n<3 || /rror|Traceback|refus/) print} /^-> /{if(p) print; p=0}' /tmp/flags-new.txt | head -60
echo "KEY after $(python3 tools/code_reach.py file_archive_org_puzzles scan | tail -1)"
echo "::endgroup::"
exit $rc
