L=$PWD/tests/lab_marks; T=$(mktemp -d); now() { echo "$1 at $(date +%T)"; }; now start
bash $L/small.sh $PWD $T/small >/dev/null 2>&1; clean() { env -i PATH="$PATH" HOME="$T" LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}" "$@"; }
(cd $T/small && clean python3 tools/build_abbreviations.py >/dev/null; clean node -e 'require("./tools/reindex.js").reindex()' >/dev/null 2>$T/index.err || tail -5 $T/index.err)
set -o pipefail
python3 $L/dump.py $K 8 2>$T/dump.err | (cd $T/small && clean node $L/compare.js $T/small) || echo "LIST	PIPE	failed"
cat $T/dump.err; now compared
mkdir $T/old; for f in $(ls -A | grep -v '^tools$'); do ln -s "$PWD/$f" $T/old/$f; done; cp -r tools $T/old/tools; (cd $T/old && patch -s -R -p1 < $L/tools.patch)
python3 $L/keys.py $K 8 $T/new.json & (cd $T/old && python3 $L/keys.py $K 8 $T/old.json); wait
python3 $L/diffkeys.py $T/old.json $T/new.json; now done
exit 1   # so that the log prints
