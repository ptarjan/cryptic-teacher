# Every flag of the three tools but --self-test, over one saved state. $1: where to write. NOW is the state's clock.
set -u
rm -rf /tmp/st; mkdir -p /tmp/st/home /tmp/st/cfg /tmp/st/main
printf '%s,seven_day,43,%s\n' "$((NOW - 60))" "$((NOW + 200000))" > /tmp/st/usage.csv
export HOME=/tmp/st/home CLAUDE_CONFIG_DIR=/tmp/st/cfg CT_MAIN_CHECKOUT=/tmp/st/main USAGE_HISTORY_CSV=/tmp/st/usage.csv
export RESET_ANCHOR=/tmp/st/anchor.json OWNER_AWAY=/tmp/st/away.json
ids=$(python3 -c 'import json;print(" ".join(p["id"] for p in json.load(open("puzzles/index.json"))["puzzles"][::2000]))')
one=${ids%% *}
say() { echo "\$ $*"; "$@" 2>&1; echo "-> $?"; }
pp() { say timeout 900 python3 tools/prereset_plan.py "$@"; }
{
pp --width 5; pp --why; pp --may-pause --width 5; pp --deadline 1800000000
pp --unsolved "$one"; pp --cold-held "$one"; pp --media-held "$one"
echo "$ids" | pp --cold-held-many
echo "$ids" | pp --cover-first ""
echo "$ids" | pp --waiting
pp --backlog "" ""
pp --nightly-pick annotate 20 "" ""; pp --nightly-pick solve 5 ""
pp --second-look 5; pp --second-look 2 --bags
pp --resets; pp --resets-left 3; pp --resets; pp --natural-only 1900000000; pp --resets; pp --rush; pp --resets; pp --weekly
pp --refresh-bridge-mean /tmp/st/main
pp
say python3 tools/weekly_usage.py
say python3 tools/weekly_usage.py --resets-in
say python3 tools/weekly_usage.py --gate 50
say python3 tools/weekly_usage.py --group weekly
say python3 tools/weekly_usage.py --group bogus
say python3 tools/solutions_wanted.py --held-until "$one"
say python3 tools/solutions_wanted.py --state-path
say python3 tools/solutions_wanted.py --tsv /tmp/st/w.tsv
say md5sum /tmp/st/w.tsv
say python3 tools/solutions_wanted.py
} > "$1"
git checkout -q -- tools/data 2>/dev/null || true
