#!/bin/bash
# Temporary, on this working branch alone: the whole-corpus comparison, share 6 of 8.
cd "$(dirname "$0")/.."
K=6 exec bash tests/lab_marks/corpus.sh
