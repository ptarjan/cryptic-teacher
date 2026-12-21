#!/usr/bin/env bash
# The checked-out tree as one compressed file system, so a test job mounts it instead of
# writing it out again.
#
#     tools/ci_snapshot.sh pack IMAGE     # from a clean checkout with the shims in puzzles/
#
# A job of tests.yml spent ~60 s before its first script: the git store's download, 146k files
# written by the checkout and 111k more by the shims' unpacking. .github/workflows/snapshot.yml
# packs the lot after a deploy; the jobs mount it read only under an overlay (tests.yml, "Open
# the snapshot") and fetch and write only what was pushed since. It holds what git and the deploy's shim cache hold and nothing else, so a job without
# one restores those two and is slower, never different.
#
# Left out: the git blobs of puzzles/ (the files themselves are there, and the fetch asks only for
# what the snapshot's commit lacks), the shims' .gz copies and the caches the jobs restore on their own.
set -euo pipefail
[ $# -eq 2 ] && [ "$1" = pack ] || { echo "usage: $0 pack IMAGE" >&2; exit 2; }
cd "${CT_SNAPSHOT_ROOT:-$(dirname "$0")/..}"
image=$2
mkdir -p "$(dirname "$image")"
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "ci_snapshot: the checkout has changes; not packed" >&2; exit 1
fi
store=$(mktemp -d)
trap 'rm -rf "$store"' EXIT
git init -q "$store/r"
# The commit, its trees, and the blobs of everything outside puzzles/.
{ git rev-list --objects --filter=blob:none HEAD | cut -d' ' -f1
  git ls-tree -r HEAD | grep -vP '\tpuzzles/' | cut -f1 | cut -d' ' -f3
} | git pack-objects -q "$store/r/.git/objects/pack/pack" > /dev/null
cp .git/shallow "$store/r/.git/shallow"
cp .git/index "$store/r/.git/index"
head=$(git rev-parse HEAD)
git -C "$store/r" update-ref refs/ct/base "$head"
git -C "$store/r" update-ref refs/heads/master "$head"
git -C "$store/r" symbolic-ref HEAD refs/heads/master
# A file's inode and the parts of a second do not outlive the image; its size and second do.
git -C "$store/r" config core.checkStat minimal
git -C "$store/r" config core.trustctime false
git -C "$store/r" config gc.auto 0
# The puzzles' blobs are said to be the server's to give (a promisor remote, as in a partial clone), or
# the fetch refuses a commit whose unchanged files' blobs are missing here. The remote is not `origin`,
# whose fetches then still bring every blob they change: a checkout must not ask for them one by one.
git -C "$store/r" config extensions.partialClone snapshot
git -C "$store/r" config remote.snapshot.promisor true
git -C "$store/r" config remote.snapshot.url "$(git remote get-url origin)"
for pack in "$store"/r/.git/objects/pack/*.pack; do : > "${pack%.pack}.promisor"; done
git -C "$store/r" config core.repositoryformatversion 1
rm -rf "$store/r/.git/hooks"
echo "ci_snapshot: git store without the puzzles' blobs: $(du -sm "$store/r/.git" | cut -f1)MB"
rm -f "$image" "$image.part"
# The folders no name spells out, and every file, belong to the user the jobs run as.
squash() { mksquashfs "$1" "$image.part" "${@:2}" -comp zstd -Xcompression-level 12 -b 128K -no-xattrs \
  -force-uid "$(id -u)" -force-gid "$(id -g)" -quiet -no-progress; }
# What git tracks and the shims, by name: nothing a build left behind comes along.
{ git ls-files -z
  find puzzles -maxdepth 1 -type f \( -name '*.js' -o -name shims.md5.json \) -print0
} | tar --null -T - -cf - \
  | squash - -tar -noappend -default-mode 755
squash "$store/r/.git" -keep-as-directory
mv "$image.part" "$image"
echo "ci_snapshot: $(git rev-parse --short HEAD), $(($(stat -c %s "$image") / 1000000))MB"
