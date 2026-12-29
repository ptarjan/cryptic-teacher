#!/bin/bash
# tools/push_checked.sh while others push: do two trees of one clone take turns, each landing on its first try? Does a
# commit land when a pusher elsewhere moves master between its fetch and its push? When every try is lost, does it say so
# and keep the commits?
#
#     bash tests/test_push_checked_race.sh
#
# Git's pre-push hook runs once git has read master's tip and before it sends: a rival's push made there loses the try
# for certain, and a push held there holds its turn. The two sides wait on each other through named pipes.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
export HOME="$tmp/home" TMP_RACE="$tmp"
unset GITHUB_ACTIONS GITHUB_STEP_SUMMARY CI_WAIT PUSH_SKIP_CONFLICTS PUSH_TRIES PUSH_TURN_WAIT
mkdir -p "$HOME" "$tmp/hooks" "$tmp/tools"
git config --global user.email t@example.com; git config --global user.name t
git config --global init.defaultBranch master; git config --global advice.detachedHead false
git config --global maintenance.auto false
git config --global core.hooksPath "$tmp/hooks"

# The checks have tests of their own, and read the repository their folder is in.
ln -s "$REPO"/tools/* "$tmp/tools/"
rm "$tmp/tools/push_checks.py"
echo "raise SystemExit(0)" >"$tmp/tools/push_checks.py"

# ON_PUSH says what happens inside a push: `hold` tells the test and waits for it, once; `rival` moves master, each
# time; `rival-once` moves it on the first try alone.
cat >"$tmp/hooks/pre-push" <<'EOF'
#!/bin/bash
what=${ON_PUSH:-}
unset ON_PUSH GIT_DIR GIT_OBJECT_DIRECTORY
case "$what" in
  hold)
    [ ! -e "$TMP_RACE/held" ] || exit 0
    touch "$TMP_RACE/held"
    echo pushing >"$TMP_RACE/events"
    read -r -t 120 _ <>"$TMP_RACE/release" ;;
  rival|rival-once)
    [ "$what" = rival ] || [ ! -e "$TMP_RACE/rivalled" ] || exit 0
    touch "$TMP_RACE/rivalled"
    cd "$TMP_RACE/rival" && git fetch -q origin && git reset -q --hard origin/master &&
      echo x >>rival.txt && git add rival.txt && git commit -qm "Rival" && git push -q origin HEAD:master ;;
esac
exit 0
EOF
chmod +x "$tmp/hooks/pre-push"

git init -q --bare "$tmp/origin.git"
git clone -q "$tmp/origin.git" "$tmp/seed" 2>/dev/null
cd "$tmp/seed" || exit 1
printf '%s\n' one two three four five >shared.txt
echo kept >edited.txt
git add -A && git commit -qm seed && git push -q origin HEAD:master && git fetch -q origin
git worktree add -q --detach "$tmp/a" origin/master
git worktree add -q --detach "$tmp/b" origin/master
git clone -q "$tmp/origin.git" "$tmp/rival"
git clone -q "$tmp/origin.git" "$tmp/lone"
mkfifo "$tmp/events" "$tmp/release" "$tmp/b.said"
exec 7<>"$tmp/events" 8<>"$tmp/release"   # open at both ends, so neither side's open waits

commit_in() { cd "$tmp/$1" && echo "$2" >"$2.txt" && git add "$2.txt" && git commit -qm "Add $2"; }
push_in() { (cd "$tmp/$1" && bash "$tmp/tools/push_checked.sh" 2>"$tmp/$1.err" >"$tmp/$1.out"); }
last() { tail -n 1 "$tmp/$1.out"; }
tries() { grep -c '^push_checked: try ' "$tmp/$1.err"; }
on_master() { git --git-dir "$tmp/origin.git" cat-file -e "master:$1.txt" 2>/dev/null && echo yes || echo no; }
sha_in() { git -C "$tmp/$1" rev-parse "${2:-HEAD}"; }
next_event() { local e=none; read -r -t 120 e <&7; echo "$e"; }
landed() { # landed <tree> <file> <tries>
  check "$1 says what it pushed" "PUSHED $(git -C "$tmp/$1" rev-parse --short HEAD)" "$(last "$1")"
  check "$1's commit is on master" yes "$(on_master "$2")"
  check "$1 took this many tries" "$3" "$(tries "$1")"
  case "$(last "$1")" in PUSHED*) ;; *) cat "$tmp/$1.err" ;; esac
}

echo "two trees at once:"
commit_in a first; commit_in b second
ON_PUSH=hold push_in a & a_push=$!
check "a is inside its push" pushing "$(next_event)"
# b's own log is the event: it says that it waits.
(cd "$tmp/b" && bash "$tmp/tools/push_checked.sh" 2>"$tmp/b.said" >"$tmp/b.out") & b_push=$!
waited=no
while read -r -t 120 line; do
  echo "$line" >>"$tmp/b.err"
  case "$line" in *"waiting for another tree"*) waited=yes; echo go >&8 ;; esac
done <"$tmp/b.said"
wait "$a_push" "$b_push"
check "b waited for a's push" yes "$waited"
landed a first 1
landed b second 1

echo "a tree stuck in its push:"
rm -f "$tmp/held"
commit_in a third; commit_in b fourth
ON_PUSH=hold push_in a & a_push=$!
check "a is inside its push" pushing "$(next_event)"
PUSH_TURN_WAIT=1 push_in b
landed b fourth 1
check "b says it went without its turn" 1 "$(grep -c 'no turn in 1s' "$tmp/b.err")"
echo go >&8
wait "$a_push"
landed a third 2

for tree in a lone; do
  echo "master moves during a try, pushing from $tree:"
  rm -f "$tmp/rivalled"
  commit_in "$tree" "moved-$tree"
  echo "an edit" >"$tmp/$tree/edited.txt"
  ON_PUSH=rival-once push_in "$tree"
  landed "$tree" "moved-$tree" 2
  check "an uncommitted edit stays, uncommitted" "an edit, M edited.txt" \
    "$(cat "$tmp/$tree/edited.txt"),$(git -C "$tmp/$tree" status --porcelain)"
  check "origin/master is what was pushed" "$(sha_in "$tree")" "$(sha_in "$tree" origin/master)"

  echo "master moves during every try, pushing from $tree:"
  commit_in "$tree" "lost-$tree"
  made=$(sha_in "$tree")
  ON_PUSH=rival PUSH_TRIES=2 push_in "$tree"; rc=$?
  check "it fails in one clear line" "1 FAILED push rejected after 2 tries; the commits are kept" "$rc $(last "$tree")"
  check "the commit is not on master" no "$(on_master "lost-$tree")"
  check "the tree is as it was" "$made" "$(sha_in "$tree")"
  push_in "$tree"
  landed "$tree" "lost-$tree" 1
done

echo "a conflict:"
cd "$tmp/b" && git fetch -q origin && git reset -q --hard origin/master
commit_in b fifth
sed -i.bak 's/three/ours/' shared.txt && rm shared.txt.bak && git commit -qam "Ours"
made=$(sha_in b)
(cd "$tmp/rival" && git fetch -q origin && git reset -q --hard origin/master && sed -i.bak 's/three/theirs/' shared.txt &&
  rm shared.txt.bak && git commit -qam "Theirs" && git push -q origin HEAD:master)
push_in b; rc=$?
check "it is named" \
  "3 FAILED rebase conflict in shared.txt ($(git -C "$tmp/b" log -1 --format='%h "%s"')); nothing pushed, the commits are kept" \
  "$rc $(last b)"
check "nothing went out" no "$(on_master fifth)"
check "the tree is as it was" "$made" "$(sha_in b)"

exit $((fails > 0))
