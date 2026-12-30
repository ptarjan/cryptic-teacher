#!/bin/bash
# The runner's filing of what cached blog posts answer (tools/file_posts.sh), in a scratch clone with stubs for the
# reader of the posts, the push's checks and gh:
#   - all that waits goes in one commit, and check.yml is asked for the push;
#   - with nothing to file nothing is committed, pushed or asked for;
#   - a series that breaks off costs no other, and is said;
#   - a refused push leaves the tree on master, for the judging that follows.
#
#     bash tests/test_file_posts.sh
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }

d="$(mktemp -d)"
trap 'rm -rf "$d"' EXIT
export HOME="$d/home"
mkdir -p "$HOME" "$d/bin"
git init -q --bare -b master "$d/origin"
git clone -q "$d/origin" "$d/run" 2>/dev/null
cd "$d/run" || exit 1
mkdir -p puzzles tools
cp "$REPO/tools/file_posts.sh" "$REPO/tools/ci_commit.sh" tools/
printf '#!/bin/bash\n' >tools/commit_puzzles.sh
cat >tools/push_checked.sh <<'EOF'
#!/bin/bash
[ -z "${GH_TOKEN:-}" ] || echo "the push was given the token"
[ -z "${REFUSED:-}" ] && git push -q origin HEAD:master
EOF
chmod +x tools/*.sh
for n in 1 2 3; do echo blank >"puzzles/p-$n.json"; done
git add -A && git -c user.name=t -c user.email=t@example.com commit -qm base && git push -q origin HEAD:master
base=$(git rev-parse HEAD)

cat >"$d/bin/python3" <<EOF
#!/bin/bash
case "\$1" in
  -c) echo one two ;;
  tools/apply_blog_answers.py)
    echo "\${*:2}" >>"$d/asked"
    case "\$3" in
      one) [ -z "\${GIVES:-}" ] || echo filed >puzzles/p-1.json; exit "\${ONE_RC:-0}" ;;
      two) [ -z "\${GIVES:-}" ] || echo filed >puzzles/p-2.json ;;
    esac ;;
  *provenance.py) echo "Made-by: test" ;;
esac
EOF
printf '#!/bin/bash\necho "$*" >>"%s"\n' "$d/gh" >"$d/bin/gh"
chmod +x "$d/bin/"*
export PATH="$d/bin:$PATH" GH_TOKEN=secret
master() { git ls-remote origin refs/heads/master | cut -f1; }

out=$(tools/file_posts.sh); check "nothing to file is no failure" 0 "$?"
check "and nothing is pushed or asked for" "$base no" "$(master) $([ -e "$d/gh" ] && echo yes || echo no)"
check "each series is read as the daily filing reads it" "--series one --partial --no-reindex --series two --partial --no-reindex" "$(tr '\n' ' ' <"$d/asked" | sed 's/ $//')"

out=$(GIVES=1 REFUSED=1 tools/file_posts.sh); check "a refused push is a failure" 1 "$?"
check "and said" 1 "$(grep -c '^::warning::.* 2 puzzles were not pushed' <<<"$out")"
check "the tree is master's again" "$base " "$(git rev-parse HEAD) $(git status --porcelain)"

out=$(GIVES=1 ONE_RC=1 tools/file_posts.sh); check "a series that breaks off is a failure" 1 "$?"
check "and said" 1 "$(grep -c '^::warning::.*: one$' <<<"$out")"
check "all that was answered is in one commit" "$base" "$(git rev-parse HEAD^)"
check "of these puzzles" "puzzles/p-1.json puzzles/p-2.json" "$(git diff --name-only HEAD^ | tr '\n' ' ' | sed 's/ $//')"
check "named by their number" "File the blog's answers to 2 puzzles" "$(git log -1 --format=%s)"
check "which is on master" "$(git rev-parse HEAD)" "$(master)"
check "its checks are asked for from where master was" "workflow run check.yml --ref master -f before=$base" "$(cat "$d/gh")"
check "the push has no token of the workflow's" 0 "$(grep -c 'given the token' <<<"$out")"
exit $((fails > 0))
