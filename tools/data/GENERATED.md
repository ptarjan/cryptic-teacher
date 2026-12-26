# Generated data

Committed files that code derives, and the command that rebuilds each from the repo root. CI and the site
read them without the corpus, so they are committed; change the generator, then run it, never edit the file.
`tests/test_generated_data.py` checks that every file and command here exists. A new generated file gets a row.

| file | command | note |
| --- | --- | --- |
| `sync/ids.js` | `python3 tools/gen_ids_js.py` | the id grammar of `tools/series.py` |
| `tools/data/clue_lm.tsv.gz` | `python3 tools/build_clue_lm.py` | |
| `tools/data/clue_joints.json` | `python3 tools/build_clue_joints.py` | the nightly `ratings` job |
| `tools/data/fill_floors.json` | `python3 tools/build_fill_floors.py` | the nightly `ratings` job |
| `tools/data/known_grids/` | `python3 tools/known_grids.py build` | the nightly `ratings` job |
| `tools/data/difficulty_check.json` | `python3 tools/difficulty_check.py --write` | the nightly `ratings` job |
| `tools/data/snitch_report.txt` | `python3 tools/snitch_report.py --write` | the nightly `ratings` job |
| `tools/data/difficulty_baseline.json` | `python3 tools/difficulty.py --rebaseline` | a fixed reference: rerun only on purpose |
| `tools/data/lexicon.tsv` | `bash tools/fetch_lexicon.sh` | downloads the lexicons, then `tools/build_lexicon.js` |
| `tools/data/wordnet.json.gz` | `python3 tools/build_wordnet.py` | needs nltk and its WordNet corpus |
| `tools/data/wordnet_pos.json.gz` | `python3 tools/build_wordnet_pos.py` | takes WordNet's dict folder |
| `tools/data/indicator_roles.json` | `python3 tools/build_indicator_roles.py` | |
| `tools/data/indicator_kinds.json` | `python3 tools/build_indicator_roles.py` | |
| `tools/data/lexicons/abbreviations.json` | `python3 tools/fetch_abbreviations.py` | |
| `tools/data/lexicons/abbreviations_corpus.json` | `python3 tools/build_corpus_abbreviations.py` | |
| `tools/data/lexicons/abbreviations_by_series.json` | `python3 tools/abbreviation_profile.py` | |
| `tools/data/lexicons/spellings.json` | `python3 tools/build_spellings.py` | only grows |
| `tools/data/lexicons/blocks.json` | `python3 tools/blog_facts.py` | the `blog-facts` workflow |
| `tools/data/lexicons/indicators.json` | `python3 tools/blog_facts.py` | the `blog-facts` workflow |
| `tools/data/blog_facts/` | `python3 tools/blog_facts.py` | the `blog-facts` workflow |
| `tools/data/blog_compare.json` | `python3 tools/blog_compare.py` | the `blog-facts` workflow |
