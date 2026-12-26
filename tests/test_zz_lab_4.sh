#!/bin/bash
# Temporary, on this working branch alone: the whole-corpus comparison, share 4 of 8.
cd "$(dirname "$0")/.."
K=4 exec bash tests/lab_marks/corpus.sh
