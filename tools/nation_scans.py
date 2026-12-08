#!/usr/bin/env python3
"""Retired: the Nation's page scans (archive.org, collection pub_nation) are read by the main OCR route.

This tool read The Nation's crossword pages (1926-49) as a filer of its own and filed the puzzles that
puzzles/nation/1948 and 1949 hold (as nationmag-N until they were renamed nation-N) (their source names it: provenance.py and puzzles/*.schema.json keep it so those
files stay valid). The pages are now laid out as editions of the main route's Nation paper
(tools/fetch_nation_scans.py, run by the queue's `--fetch nation`) and read and filed by
tools/file_archive_org_puzzles.py (NATION), with its two OCR readers, its grid reading and its solution lists.
"""
