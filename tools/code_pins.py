"""Code keys that stand as the key they replaced.

A code key (tools/code_reach.py) moves with any edit to the code it covers, and what was read under
the old key is then read again. An edit that moves no result (memory held, a cache, a log line) is
pinned here instead: the key of the code after the edit, as computed, to the key the results stand
under. file_gale_listener.code_key, laptop_ocr.read_key and warm_first answer the pinned key; the next edit computes a key no pin names,
and moves as ever. This module is left out of the reach of the keys it pins (a pin cannot be part of
the code whose key it names). The archive.org scans' keys have their own pins
(file_archive_org_puzzles.CORPUS_KEYS)."""

#: {the key as computed: the key it stands as}, each with the edit that moved it and what showed
#: that edit moves no result.
STANDS = {
    # light_cites takes a lettered cite after an initial ("B.38A"), and damaged_print lays lost letters on a running-clues page's
    # one text: the first is asked of typed preambles and stories, the second of rows of listener_shape_eye.tsv, and no kept
    # read or join has either. Reasoned, not measured on kept results. The keys named are those the results stand under.
    "27116c9732a5c27d": "781deaeb5153dd19",  # the readKey: laptop_ocr.read_key, warm_first
    "12707955c443899e": "ce0ddecb732bee9e",  # file_gale_listener's join_key
    # downloads.page_folder / PAGE_FOLDERS (local_config page_folders): which copy of a file is opened on a machine that keeps
    # some media folders itself, never what is in it. Reasoned: with no page_folders every path is what it was.
    "bce8b4e928349a51": "9fe468dbcdfc6ac5",  # the readKey: laptop_ocr.read_key, warm_first
    "6e26433b31aeca50": "c2fbbe14f5a7deaa",  # file_gale_listener's join_key
    # unclued_counts.loose_misfit counts the lights of five Listener pages by their preambles' own words (double clues but for
    # the perimeter, a quotation round the grid, answers entered as one letter, torn clues). Each needs a whole sentence of its page, and
    # only pages of loose clues come here. Reasoned, not measured on kept results.
    # With it, IN_EACH: unclued lights counted by "Each segment I-XII contains one unclued ..." (Listener 3371), only where no other count is found.
    # And INDEX_LIGHTS: two lights by "The indexing row and column ... comprise" (Listener 4263), only where no other count is found.
    # And puzzle_integrity takes the label "19.R" (Listener 1322) at the square printed 19, which it refused before: no kept page has one.
    "165f03f79deeb9a9": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "65ce9b82fd059afa": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # step_lists reads `steps.table` false (a list of steps with no table of letters, its `numbers` the printed ones):
    # only a page with that key is read another way, and the key is new, so no kept read or join changes. Reasoned, not
    # measured on kept results.
    "2ebf7f19fecf4af9": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "9ad67cdffc64f5e1": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # puzzle_integrity leaves the shut-in test out for a page whose clues list their own squares (lightPaths "listed"), and
    # takes a one-square light where the puzzle says oneSquareLights and a later clue group that says `renumbered`. No scan
    # read or join makes a puzzle with any of the three. Reasoned, not measured on kept results.
    "c96248cf507be559": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "7d1f5e6b5dfaef59": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # mend_run_on_clues.closed_range leaves a clue whole where a stroke and a capitalised word follow its count at once
    # ("Swimming aid (3)/Attack"), and mephisto_built is handed a counts_altered row as its rules: the second acts only as a
    # typed page is filed. No line of the gale_mephisto or gale_jumbo ledgers holds that shape; for the archive.org and
    # Listener reads this is reasoned, not measured.
    "f8097651c0e736a5": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "4f177d99e5237bdd": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # label_groups lets two heads run on into one tail that points at either ("5, 12A", "7, 12A", "See 7 down"), and
    # link_groups labels the heads. Both act only on a shared tail with a pointer of its own, which was refused before, so
    # no kept read or join changes. Reasoned, not measured on kept results.
    "c9c29e1ae84af2df": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "411df1e2c50c044a": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # ocr_clues.bled takes a number that closes a list joined by "&" or "and" (LISTED_BEFORE, "1,2,14,22 & 25 Theme?") as
    # the clue's own reference. It only accepts a clue it refused before, one with such a list before a capital, and refuses
    # nothing new, so every clue a kept read or join holds as whole stays so. Reasoned, not measured on kept results. The keys
    # named are those the results stand under.
    "0fe8e265b2f72888": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "f7f2be563ce73d4b": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # numbers_of takes a number line written twice where a .squares file beside it says the square prints it twice (refused
    # before), open_puzzle holds .loose lines to a `clues` list only where there is one (held before), and ADDS_BARS reads one more
    # wording. Each files a page that was held, or is asked only of `barsToAdd`. So no kept read or join changes. The keys named are
    # those of master before the edit.
    "fd7561ff57d2ee92": "e736cb204888ce12",  # the readKey: laptop_ocr.read_key, warm_first
    "02f919f8af6e61d7": "8f3905a700febbd7",  # file_gale_listener's join_key
    # The same filing code, further on: file_typed_pages and lettered_pages lay lettered squares, lost letters and left-out clues,
    # file_held_copies reads a linked label's small direction and a misprinted pointer, and a number its paper says it printed
    # out of order (integrity_dates) is given its one date. All act as a puzzle is filed or checked, after its page is read and
    # joined, and the one number so listed is a Nation's. So no kept read or join changes.
    "1832b81f32247168": "c1827f42676b9d01",  # the readKey: laptop_ocr.read_key, warm_first
    "ff5f2b82c59641ba": "ffdd614fbbbb9abb",  # file_gale_listener's join_key
    # The stop of a listed shortened word or a roman numeral before a comma or colon stays (punctuation._shortened). A read's
    # votes ask only whether a clue has faults once mended: the stop was mended away before and is no fault now, so they choose
    # alike, and a warmed read is recogniser words. archive_org_listener.lay changes only a read that crashed
    # (gale_read.CRASH_FIX), and what file_held_copies and file_typed_pages keep is theirs as they file. So no kept read or join
    # changes. The keys named are those the results stand under.
    "f21cb362aa86cc83": "c1827f42676b9d01",  # the readKey: laptop_ocr.read_key, warm_first
    "9523fe4c6d67fc48": "ffdd614fbbbb9abb",  # file_gale_listener's join_key
    # The same filing code, further on: file_typed_pages lays a typed Mephisto's linked, damaged and unnumbered clues,
    # integrity_dates dates a fortnightly run as a puzzle is written, and settled_grid reads one more way of noting a count,
    # "(8, two words, with hyphen)". A join asks that count only of a clue that is a bare pointer to another light
    # (settled_grid.points_on), which no count so noted is. So no kept read or join changes.
    "a69e34b83866fcab": "c1827f42676b9d01",  # the readKey: laptop_ocr.read_key, warm_first
    "555c7312420ee6aa": "ffdd614fbbbb9abb",  # file_gale_listener's join_key
    # And once more: file_typed_pages lays lights printed with a count alone or with no clue, and a typed clue's italics;
    # integrity_dates names the puzzle that opens the fortnights of 1974. Both act as a typed page is filed or a puzzle is
    # written, after any page is read and joined. So no kept read or join changes.
    "a533085150196e52": "c1827f42676b9d01",  # the readKey: laptop_ocr.read_key, warm_first
    "127f72d217f9c8d3": "ffdd614fbbbb9abb",  # file_gale_listener's join_key
    # A filing that only shortens a held clue keeps the held clue (scan_queue.keep_longer_text), and an opening quote mark a
    # source_clue_wrong row prints stays (leading_quote.unclean): both act as a puzzle is written, after its page is read and
    # joined. So no read or join changes. The keys named are those of master before the edits.
    "742dcff1c277e33e": "1a06e9d00d34f140",  # the readKey: laptop_ocr.read_key, warm_first
    "fc2cf09f58013467": "1a5d6146d3f96400",  # file_gale_listener's join_key
    # source_clue_wrong is read again when its file is replaced (lean_tables.ShardRows.refresh, asked by fa_clues.named_lights
    # and puzzle_write.prepared), and a clue set back to its row's raw reading is written as printed: with the rows a fresh
    # process reads, nothing differs. So no read or join changes. The keys named are those of master before the edits.
    "5ec1413911edd864": "b91c45fc8e712d53",  # the readKey: laptop_ocr.read_key, warm_first
    "b9957a88556323fa": "15333ac519b7a9f0",  # file_gale_listener's join_key
    # The wordplay op of clues that are sums (letter_sums, through wordplay and puzzle_integrity): asked only of a hint with
    # a sum or a puzzle with sums, which a person files. So no read or join changes. The keys named are those of master
    # before the edits.
    "e1108635d3b73169": "4245f550ebdf6897",  # the readKey: laptop_ocr.read_key, warm_first
    "0d73498614ad57b3": "07f8afa3ddd4e743",  # file_gale_listener's join_key
    # The alphabet a clue's anagram proves (source_rows.alphabet_clued, through puzzle_write.prepared and
    # puzzle_integrity.check_alphabet): asked only of a Listener with a bare anagram of Greek words, which the writer files
    # with the key the check asks for. So no read or join changes. The keys named are those of master before the edits.
    "d348a7a104df8bac": "ba9a41ee19b93273",  # the readKey: laptop_ocr.read_key, warm_first
    "66c1a88dda6765d4": "07f8afa3ddd4e743",  # file_gale_listener's join_key
    # The alphabet a clue's anagram proves (source_rows.alphabet_clued, through puzzle_write.prepared and
    # puzzle_integrity.check_alphabet): asked only of a Listener with a bare anagram of Greek words, which the writer files
    # with the key the check asks for. So no read or join changes. The keys named are those of master before the edits.
    "01d82833a1578330": "ba9a41ee19b93273",  # the readKey: laptop_ocr.read_key, warm_first
    "8ce2cda320409b2c": "07f8afa3ddd4e743",  # file_gale_listener's join_key
    # The paths of bending lines and rows worked out from traced ones (open_grid, through puzzle_integrity and
    # apply_solution), and squares of 00 to 99 (square_values): asked only of a puzzle with openGrid or squaresHold, which
    # only typed pages file. A preamble that names a grid's size (boilerplate.OPENING) was dropped as clue scraps and is now
    # kept: a note lost so waits for the next edit or its typed page. So no read or join changes. The keys named are those
    # of master before the edits.
    "cb89eed6fb09c89c": "ba9a41ee19b93273",  # the readKey: laptop_ocr.read_key, warm_first
    "ac9c77c0392f98c6": "07f8afa3ddd4e743",  # file_gale_listener's join_key
    # Answers laid in halves, by a heading's code, with one group of letters or blanks to a square (full_squares,
    # heading_code, preamble_grants, and puzzle_integrity's step halving), and listed routes put right (listed_routes):
    # asked only of a puzzle whose preamble says so, of its fill, or with lightPaths listed, which only typed pages file.
    # So no read or join changes. The keys named are those the results stand under.
    "1820c319319d5dca": "fe2a2678a2cff32f",  # the readKey: laptop_ocr.read_key, warm_first
    "635bc3557ede0878": "f3a74658eacde4d0",  # file_gale_listener's join_key
    # The alphabet a Listener's title names (source_rows.alphabet_titled, through puzzle_write.prepared and
    # puzzle_integrity.check_alphabet): asked only of a page titled Greek, and the writer sets the key before the check
    # asks for it. So no read or join changes. The keys named are those the results stand under.
    "dd284bcfa033d115": "d7e222659bfc9ece",  # the readKey: laptop_ocr.read_key, warm_first
    "7345900d5bf3fbfe": "5877cdebb88af13d",  # file_gale_listener's join_key
    # NUMBERS_STATED reads three more wordings (source_rows), which the preambles of Listeners 3447, 3593 and 4295 alone
    # have, and those are filed with the flag it asks for. So no read or join changes. The keys named are those the
    # results stand under.
    "928175f1887a9034": "d7e222659bfc9ece",  # the readKey: laptop_ocr.read_key, warm_first
    "4fc73f9bb11ed980": "5877cdebb88af13d",  # file_gale_listener's join_key
    # One method of entry for every square (entry_method, through puzzle_integrity.check_alterations, preamble_grants and
    # apply_solution): asked only of a puzzle whose preamble says so, for its solved entries or a fresh reading. So no read
    # or join changes. The keys named are those the results stand under.
    "9a2fbda72a0e220d": "6b3d93773ea52a25",  # the readKey: laptop_ocr.read_key, warm_first
    "b84a2bcd73c1e238": "3e57b8c937959d69",  # file_gale_listener's join_key
    # a typed page's own form (open_grid, barred_lights), asked of no scan reading; the cite reader moved to
    # light_cites word for word So no read or join changes. The keys named are those the results stand under.
    "01d37ec0e76180cf": "b3dd707a54812f23",  # the readKey: laptop_ocr.read_key, warm_first
    "95f9974d5780acf0": "42f95c5df47870bf",  # file_gale_listener's join_key
    # Definitions fallen to the next clue (definitions.fallen, through puzzle_integrity and apply_solution), and messages
    # read in the page's order (groups.page_order, hidden_messages): asked only of a puzzle whose preamble says so, or of
    # its `messages`, which hints file. So no read or join changes. The keys named are those the results stand under.
    "7eecdc54888c460d": "2346bbd7cedb49cd",  # the readKey: laptop_ocr.read_key, warm_first
    "1970482672286e3d": "3fb3e6eb37bc6a1a",  # file_gale_listener's join_key
    # A block of clues (puzzle_integrity.block_faults): asked only of a puzzle with block, which only typed pages
    # file. So no read or join changes. The keys named are those the results stand under.
    "9b72f36658f82eb0": "5b783ab0985f8743",  # the readKey: laptop_ocr.read_key, warm_first
    "9c9ad99abe2bbeae": "6644949226bf25ea",  # file_gale_listener's join_key
    # The squares a line of a `points` page counts, and how often it uses one it comes back to (open_grid.stated_path,
    # crossed_faults): asked only of a puzzle with `openGrid`, which only typed pages file. So no read or join changes. The
    # keys named are those the results stand under.
    "974660e66cf6e20d": "7abe20893cc9c957",  # the readKey: laptop_ocr.read_key, warm_first
    "30e374319d905f23": "5dd0e97e21c50882",  # file_gale_listener's join_key
    # Several annexes, and art beside them (annex, through reconstruct_grid.grid_of, puzzle_integrity and
    # apply_solution): asked only of a puzzle with annex, which only typed pages file. So no read or join changes. The
    # keys named are those the results stand under.
    "a24e90112ebb94bb": "b4b941e80a0799b4",  # the readKey: laptop_ocr.read_key, warm_first
    "00ccfc887db6c292": "d316138b3c1f1aa1",  # file_gale_listener's join_key
    # Letters in the unused squares of an open grid (open_grid.unread_letters), and the counts of its lines altered or undefined
    # (puzzle_integrity.check_alterations, preamble_grants.over_count, apply_solution.check_definitions): asked only of a puzzle
    # with `openGrid`, which only typed pages file. So no read or join changes. The keys named are those the results stand under.
    "1320a89ce22f6a0d": "9fb7cb77e6ae757d",  # the readKey: laptop_ocr.read_key, warm_first
    "c4b4eff4b7f14976": "cc7fbe06e5bb08b3",  # file_gale_listener's join_key
    # A list of tables and italics in a preamble (puzzle_integrity.preamble_table_faults, preamble_italic_faults,
    # groups): asked only of a puzzle with preambleTable, or of an underscore against a word of its preamble. So no
    # read or join changes. The keys named are those the results stand under.
    "ed961a8a88a3beae": "9fb7cb77e6ae757d",  # the readKey: laptop_ocr.read_key, warm_first
    "30152f659554f0e8": "cc7fbe06e5bb08b3",  # file_gale_listener's join_key
    # A word the print lost in a preamble (damaged_print.preamble_faults, through puzzle_integrity.check_preamble):
    # asked only of a preamble that holds its mark, which two readers' typing alone writes. So no read or join
    # changes. The keys named are those the results stand under.
    "c653d95a2e166df3": "9fb7cb77e6ae757d",  # the readKey: laptop_ocr.read_key, warm_first
    "af3fe57f5a40468a": "73d9a20e582b01fe",  # file_gale_listener's join_key
    # A clue that opens on its count of words and a stop (interleaved.figures_stand): asked only of a clue marked
    # printedReference, which typed pages are. So no read or join changes. The keys named are those the results stand
    # under.
    "66ea11ac0e3a1aed": "9fb7cb77e6ae757d",  # the readKey: laptop_ocr.read_key, warm_first
    "a9f2b8e288583443": "73d9a20e582b01fe",  # file_gale_listener's join_key
    # Lettered pages' lights with no letter or of one square (lettered, puzzle_integrity), a link label in round brackets
    # (check_paths), wordings of ADDS_BARS and ADDS_BLOCKS, a cube's net over its bars (cube), lights named by letter and length, and a light of cards with two clues: asked only of a puzzle with
    # letters in squareLabels, `lightPaths`, `barsToAdd`, `blocksToAdd`, `solid` or cards in its squares, which only typed pages file. A light that ends
    # two answers whose heads both print the link (puzzle_io.links_printed) was refused and now passes: no join that stood
    # changes, and one refused for it alone waits for the next edit or its typed page. The keys named are those of master before the edits.
    "7042ce0dda0b20cf": "9952dc123372ffc5",  # the readKey: laptop_ocr.read_key, warm_first
    "3fe8d3fe4ff819bf": "d3f2f51cd6db58de",  # file_gale_listener's join_key
    # Letters that clash give way to numbers (clash_numbers, through puzzle_integrity, apply_solution and full_squares) and one
    # more sign (SYMBOL_NAMES): asked only of a puzzle whose preamble says so, or with `symbols`, which a solve's fill files. So
    # no read or join changes. The keys named are those the results stand under.
    "1513a1dbcb0bb304": "ccaa3eef84419e97",  # the readKey: laptop_ocr.read_key, warm_first
    "c75c9dbc03b8bdf7": "07258a2ccbf76b46",  # file_gale_listener's join_key
    # The count of a wrongly numbered clue (preamble_grants.clue_fits, lengths_wrong): asked only of a puzzle with a
    # `clueElsewhere` grant, for its sources or a fill. So no read or join changes. The keys named are those the results stand
    # under.
    "144ffc7e316f621d": "3250fde53228822d",  # the readKey: laptop_ocr.read_key, warm_first
    "347722637169bc3f": "45bce3c28d55f458",  # file_gale_listener's join_key
    # Messages a grant quotes on an open grid (hidden_messages.quoted_line_problems, through puzzle_integrity.check_loose): asked
    # only of a puzzle with `openGrid`, which only typed pages file. So no read or join changes. The keys named are those the
    # results stand under.
    "c339cbfd1e315e25": "e5f906c588880877",  # the readKey: laptop_ocr.read_key, warm_first
    "6077c676acfa6ec8": "868e0065af675a93",  # file_gale_listener's join_key
    # Definitions swapped in pairs (preamble_grants' `definitionSwapped`, definitions.definition_elsewhere,
    # puzzle_integrity.check_definition_sources): asked only of a puzzle a person gave that grant, or with a `definitionSource`.
    # So no read or join changes. The keys named are those the results stand under.
    "287af72fe170e553": "e5f906c588880877",  # the readKey: laptop_ocr.read_key, warm_first
    "ecc0efaabc309748": "868e0065af675a93",  # file_gale_listener's join_key
    # An answer marked in one square and a list in the order of its lights (open_grid.marked_faults, in_turn; preamble_grants'
    # `markedSquare`): asked only of a puzzle with `openGrid`, which only typed pages file. So no read or join changes. The keys
    # named are those the results stand under.
    "377edf2ea0bc8d97": "cf1f1922325bfb21",  # the readKey: laptop_ocr.read_key, warm_first
    "0162bd3d50b08393": "ec9d8115343b8a67",  # file_gale_listener's join_key
    # Lines that fill the block about their letter (open_grid's `centred`): asked only of a puzzle with `openGrid`, which only
    # typed pages file. So no read or join changes. The keys named are those the results stand under.
    "abfb123071b6097d": "4dbbca5d74f1c6d8",  # the readKey: laptop_ocr.read_key, warm_first
    "7265bf98f9858ab2": "c72f073bbde89bc9",  # file_gale_listener's join_key
    # Lines of an open grid that enter only the letters the preamble keeps (kept_letters, through open_grid and puzzle_integrity):
    # asked only of a puzzle with `openGrid`, which only typed pages file. So no read or join changes. The keys named are those of
    # master before the edit.
    "90d8d9627805cacb": "4dbbca5d74f1c6d8",  # the readKey: laptop_ocr.read_key, warm_first
    "0d336a618b95d66a": "c72f073bbde89bc9",  # file_gale_listener's join_key
    # A second grid beside the numbered one (annex, and reconstruct_grid.grid_of, puzzle_integrity and apply_solution through it): asked
    # only of a puzzle with `annex`, which only typed pages file. So no read or join changes. The keys named are those the results stand under.
    "bcb4323a4f2c88c2": "03d1e670c547d071",  # the readKey: laptop_ocr.read_key, warm_first
    "13f604b6e92194da": "eec09d2a954e7e55",  # file_gale_listener's join_key
    # Lights numbered with a half (lettered, and groups.POINTER and see_clue through it): asked only of a puzzle with "3½" in
    # squareLabels, which only typed pages file, or of a clue that says "See 3½" and nothing else. So no read or join changes.
    # The keys named are those the results stand under.
    "4f37827723bde1a1": "146e19b9a5388614",  # the readKey: laptop_ocr.read_key, warm_first
    "34198b18a3912ac8": "362107fa23813bda",  # file_gale_listener's join_key
    # Grids that are a cube (cube, and grid_parts, puzzle_integrity and apply_solution through it): asked only of a puzzle with
    # `solid`, which only typed pages file; and a clue may speak of the digits "used in the solution of the puzzle"
    # (clue_text.PAGE_TEXT), which such a page prints. So no read or join changes. The keys named are those of master before the edit.
    "d8de3b8f843bdf46": "3872a3079c808058",  # the readKey: laptop_ocr.read_key, warm_first
    "8e12e7b142aaf591": "55e278b05d943b1a",  # file_gale_listener's join_key
    # Letters in a grid of parts are the parts' own (puzzle_integrity.page_numbers_fault): asked only of a puzzle with
    # letters in squareLabels, which only typed pages file. So no read or join changes. The keys named are those the results
    # stand under.
    "fc703e2c9da269ba": "bbafdb729893836d",  # the readKey: laptop_ocr.read_key, warm_first
    "91f1d3d275d98b46": "f6f79eb42c00968b",  # file_gale_listener's join_key
    # dashedBars (puzzle_integrity.dashed_faults), over the letters in squares, .heads lists with some labels and the forms
    # other typed pages took meanwhile: asked only of a puzzle with those keys, which only typed pages file. So no read or
    # join changes. The keys named are those the results stand under.
    "b4da8e16e8485451": "bbafdb729893836d",  # the readKey: laptop_ocr.read_key, warm_first
    "7f001a079e42c411": "f6f79eb42c00968b",  # file_gale_listener's join_key
    # Lights named by letters (lettered, puzzle_integrity.own_label and page_numbers_fault), a clue that is one bare number
    # (source_rows.figure_list) and the lone letters of a sum (ocr_clues.lone_printed): asked of a puzzle with letters in
    # squareLabels, of a clue list of figures alone, and of what two readers typed. So no read or join changes. The keys
    # named are those the results stand under.
    "58f8488df2e20adf": "bbafdb729893836d",  # the readKey: laptop_ocr.read_key, warm_first
    "3793a3a357317a62": "f6f79eb42c00968b",  # file_gale_listener's join_key
    # 12-29: run() holds a puzzle whose page shows a square the grid has shut wrongly (black_cells.why_held), and the word
    # gate passes what two readers typed (seen_print, letter_named): refused numbers are not rejoined for it.
    "2ea3e21534e1919b": "9f09153711ee8736",  # file_gale_listener's join_key
    # ocr_clues.read_words held its upscaled image as planes (upscaled_planes), and file_gale_listener.code_key
    # took these pins: the same image bytes, cache name, reduction and words (tests/test_read_words_planes.py).
    "e4203a9eabd54183": "d585db93f7b3d46e",  # listener_grid's GRID_CODE: ~11,700 Listener pages' grids
    "bb25f3e31f03d90a": "445be7454385737b",  # file_gale_listener's join_key
    # listener_gaps.fill_columns reads "(23) text" columns and takes a clue in a countless list by the page's own
    # words (FILL_FIX): only the pages of tools/data/listener_fill_clues.json move; refused numbers elsewhere
    # are not rejoined (their cached transcriptions are read again by a page's own reread).
    "234ea287bf880305": "445be7454385737b",  # file_gale_listener's join_key
    # Bold clues (`boldClues`, a clue's `bold`), a cited light's number at a clue's end (enumeration.citing_end) and a pointer's
    # bracketed number: typed pages and shape rows, and a clue that ends in a count its light is not, which was refused before. So
    # no read or join that stands changes. The keys named are those of master before the edit.
    "a21d9e251b1f8af1": "bc20f3c73e4c1dfd",  # the readKey: laptop_ocr.read_key, warm_first
    "12c6569d9d59d1e9": "cbb0a8460423d2b3",  # file_gale_listener's join_key
    # listener_gaps.fill/fill_columns report a spooled (unanswered) ask (Filled.pending) and run() then withholds
    # the verdict's joinKey (gapsPending): a number whose asks are answered is joined again, nothing else moves.
    "ec13d012a15c6479": "445be7454385737b",  # file_gale_listener's join_key
    # listener_gaps.column_boxes/boxes_of run a crop down to the page's measured clue block and the clues missing
    # under the column (reach, CROP_FIX): only the pages of tools/data/listener_crop_clues.json move; refused
    # numbers elsewhere are not rejoined.
    "97c94443cfbac066": "445be7454385737b",  # file_gale_listener's join_key
    # file_gale_listener.build splits a clue's own count off its words (ENUM_FIX): only the pages of
    # tools/data/listener_enum_clues.json move; refused numbers elsewhere are not rejoined.
    "518107eb8b89e740": "445be7454385737b",  # file_gale_listener's join_key
    # listener_gaps.fill_columns takes a blank light's clue its own OCR line spells out in a list with no counts
    # (OWN_FIX): only the pages of tools/data/listener_own_clues.json move; refused numbers elsewhere are not rejoined.
    "78b51cb84315a6bc": "445be7454385737b",  # file_gale_listener's join_key
    # file_gale_listener.build also drops a count's second copy from a clue text whose enumeration the vote kept
    # (No 3756's "... (7)", enumeration "7"), and stale_refused lists a number whose write the gate refused
    # (refusedWrite, no "lacks"): only those verdicts are joined again; refused numbers elsewhere are not.
    "fe3f5af71784c0a8": "286e728875b34dcc",  # file_gale_listener's join_key
    # file_gale_listener.unread also lays a blank clue on a light no reader read its number at the start of, on an exact
    # fit (BLOCK_FIX), so listener_gaps.fill_columns reads the clue columns of a number that now joins: only the pages of
    # tools/data/listener_block_clues.json move; refused numbers elsewhere are not rejoined.
    "81c518f4d7ada2e9": "286e728875b34dcc",  # file_gale_listener's join_key
    # file_archive_org_puzzles' leaves moved to the fa_*.py stages: the same definitions under other modules' names
    # (tools/pure_move.py), so a page warmed or read under the old readKey stands. The fetch_puzzle split moved the same
    # way (puzzle_io, puzzle_write, source_rows, group_repair, index_build, shims): the bodies that differ name the new
    # module, in code or in a message, and write_puzzle_file's first half is its own function, puzzle_write.prepared.
    "b238c9acb14cda5d": "9dad4add12b3b5f8",  # the readKey: laptop_ocr.read_key, warm_first
    "128a50ebf9f644d1": "a88ee481f0faede1",  # the same, file_gale_listener's join_key: no refused number is joined again
    # Over the splits, two edits of master's. errata.ITALIC_COUNT also takes "italicised clues" with no number and
    # "clued in italics" (261d1bd25c8): errata.apply, old against new, on every filed preamble that names italics and
    # tools/data/preambles.json differs on Azed 2376 alone, filed from the paper's PDF, not read from a scan.
    # local_config.DEFAULTS gains pile_feed (f0c36b81590), which only tools/pile_track.py gets. With just those two
    # undone the tree computes the splits' own keys above, so fa.unread_titles no longer skipping a solOnly row (which
    # pages are due) and fetch_trove.MODULES move neither key.
    "8b12149eb57e604c": "9dad4add12b3b5f8",  # the readKey: laptop_ocr.read_key, warm_first
    "1e08daba3760e22f": "a88ee481f0faede1",  # the same, file_gale_listener's join_key
    # source_rows.PRINTED_COUNT_WRONG gains 13 rows, each on one Azed filed from the Guardian's printable copy. Every
    # reader of the table looks it up by puzzle id (printed_count_wrong, mend_printed_counts, check_printed_counts),
    # so no scanned page's reading or join changes.
    "f7cbd468bef24af2": "9dad4add12b3b5f8",  # the readKey: laptop_ocr.read_key, warm_first
    "caa3b3b6faae584b": "663aa4b944acba21",  # file_gale_listener's join_key
    # provenance.ACQUISITION_BY_SOURCE gains ("cryptic", "trove.nla.gov.au"), a Guardian puzzle filed from the Canberra
    # Times' reprint. Every reader looks a row up by exactly its series and its source url's host (acquired_by,
    # grid_origin, check; file_archive_org_puzzles asks only for "link.gale.com" rows), none goes through the rows, and
    # a puzzle read off a scanned page carries that page's url: only file_trove_puzzles writes a Trove one. It is the
    # one definition either key covers that differs from before the edit.
    "54a9511926775069": "9dad4add12b3b5f8",  # the readKey: laptop_ocr.read_key, warm_first
    "0d8ccfc1b998f2d5": "e2ad59202a88d6be",  # file_gale_listener's join_key, the one master computed then
    # source_rows.PRINTED_COUNT_WRONG gains one row, nation-816's 18-across. The table is looked up by puzzle id only,
    # so no scanned page's reading or join changes.
    "18a045961337d3da": "9dad4add12b3b5f8",  # the readKey: laptop_ocr.read_key, warm_first
    "087073f176730369": "e2ad59202a88d6be",  # file_gale_listener's join_key
    # source_rows.PRINTED_COUNT_WRONG is read from tools/data/printed_count_wrong.json: the same 111 rows, and the one
    # definition either key covers that differs from the commit before, whose own keys these stand as. A new row is
    # data, and moves neither key.
    "abde7706ea4c2313": "146beccd7aa2d288",  # file_gale_listener's join_key, over the commits that landed with it
    "a95f2b47a9f6a167": "132d4b468e791f00",  # the readKey: laptop_ocr.read_key, warm_first
    "ce694d047ba74fc1": "ac7fc36fe1f865ad",  # file_gale_listener's join_key
    # json_merge.write_atomic takes sync and writes through the new atomic(): by default the same bytes, flushed, under the
    # same name, and the same inode returned (tests/test_write_atomic.py). It is the one definition either key covers that
    # differs, atomic() the one it gains; their callers pass no sync.
    "b3973b2d714da3fe": "60b26613ef12cfe2",  # the readKey: laptop_ocr.read_key, warm_first
    "d39af05378a99a23": "146beccd7aa2d288",  # file_gale_listener's join_key
    # puzzle_integrity's audit and date rules moved to integrity_audit and integrity_dates, and the write gate runs its
    # clue checks from the list NEW_CHECKS over new_clues, one loop where each had its own. The old checker against the
    # new: identical findings on 33,403 filed puzzles, with the exception tables and with them emptied, and 476 spoiled
    # or clues-only records refused, or let through, alike (text, flags and lights). So no read or join changes.
    "dba47795896edfe7": "5b0b56b6bee1920d",  # the readKey: laptop_ocr.read_key, warm_first
    "8fba61314770d317": "6833f0c474f8f20e",  # file_gale_listener's join_key
    # wordplay's parser, letter values and answer check moved to wordplay_parse, wordplay_values and wordplay_check: the
    # same definitions under other modules' names, 99 of those either key covers. With the module names left out
    # (code_reach.named_code) both keys' code is equal before and after. The old module against the new on 2,000 hinted
    # puzzles of all 27 papers: identical trees, letters and refusals. So no read or join changes.
    "baf6a4f910513b9c": "5b0b56b6bee1920d",  # the readKey: laptop_ocr.read_key, warm_first
    "4fa46d3f6036ba96": "6833f0c474f8f20e",  # file_gale_listener's join_key
    # A puzzle filing `digits: true` keeps its figures wherever an answer or entry is compared
    # (source_rows.held_letters), with or without a preamble, and a stated 6x6 Playfair implies the flag. Every
    # changed comparison is the old one unless the puzzle holds the flag, which no scanned page's does before a
    # solve files it (tests/test_digit_fills.py), so no read or join changes.
    "db0cf30fc13cc853": "3e42edf2176a5f12",  # the readKey: laptop_ocr.read_key, warm_first
    "4325bd99f22fcd9b": "ce97dbce78e42200",  # file_gale_listener's join_key
    # held_letters takes its letters-only reading from the caller (source_rows may not import validate_base), and a
    # `deletion` step reads a figure entered where the word holds none as the dropped letters (Genius 204), as
    # before the figures were kept. No scanned page's reading or join changes.
    "e6566830b864df11": "00047c62e0f157c0",  # the readKey: laptop_ocr.read_key, warm_first
    "1d45d61c2e8ca41f": "5fe597a5bcefc7cc",  # file_gale_listener's join_key
    # PUBLISHED_WRONG loses the rows of listener-1782, 2659 and 3060, whose findings are no longer made: lookups by
    # the id of three filed puzzles, so no scanned page's reading or join changes.
    "a9cb2927a31a10f9": "949af17f02649338",  # the readKey: laptop_ocr.read_key, warm_first
    "164e524fc01b9cfb": "76bc62093820b87c",  # file_gale_listener's join_key
    # file_gale_listener.unread keeps the words of a typed reading's clue whose count is not its light's (typed=). Only
    # file_typed_pages.listener_puzzle's readings carry "typed"; run() joins the stored page readings, which have no such
    # key and join as they did.
    "27ce7caffbdd83ca": "b2ae5fcb55301008",  # file_gale_listener's join_key
    # ios_barred.agreement counts each light's cells once instead of listing them per clue (the same score), pinned in
    # _SOLUTION_PINS and _SOLVED_PINS; file_gale_listener.build keeps the enumeration typed for a light whose clue is not
    # printed (noCluePrinted), which a stored page reading never carries. So no read or join changes.
    "106cceed928f2a95": "7d58117a6e786072",  # the readKey: laptop_ocr.read_key, warm_first
    "369d7b9a12fe1f49": "d946937a5ed42a1a",  # file_gale_listener's join_key
    # validate_base.letters moved to az_letters.letters, the same definitions under another module's name. So no read
    # or join changes.
    "be1c137b6c460b5c": "7d58117a6e786072",  # the readKey: laptop_ocr.read_key, warm_first
    "bd51dbcc0137778c": "d946937a5ed42a1a",  # file_gale_listener's join_key
    # Squares that take several letters (full_squares): each changed check takes its old path unless the puzzle holds
    # `fullSquares` or an entry's `split`, which no scanned page's reading has. So no read or join changes.
    "20be6b21633ba422": "9d7ad5e68fe29874",  # the readKey: laptop_ocr.read_key, warm_first
    "a21850f6367a1deb": "4898aedefccb1d1a",  # file_gale_listener's join_key
    # The write checks take a looseClues puzzle (puzzle_integrity.check_loose, groups.off_grid, source_rows.number_clues,
    # puzzle_schema's `lines: []`): each branch asks for the flag or a key only such a puzzle holds, and no reader of a page
    # files one. So no read or join changes.
    "1e63de49fbcdfa1f": "9d7ad5e68fe29874",  # the readKey: laptop_ocr.read_key, warm_first
    "852205848423e8c1": "4898aedefccb1d1a",  # file_gale_listener's join_key
    # lightPaths (a light lists its own squares, groups.cells, check_paths): each changed check takes its old path unless
    # the puzzle holds `lightPaths` or an entry's `cells`, `route` or `label`, which no scanned page's reading has. So no
    # read or join changes.
    "a48203535165921c": "1890420cb1cf768b",  # the readKey: laptop_ocr.read_key, warm_first
    "cf8c72cb8f491e41": "3e3639aad85e03a1",  # file_gale_listener's join_key
    # alsoLeads on a light with no `group` (groups.holders, group_of, spread, see_clue's split lights, check_groups): each
    # changed check gives its old answer unless a light holds that shape, which the write checks refused until now, so no
    # stored reading has it. On the 11 filed puzzles with alsoLeads, old against new: the same findings, links and pages.
    # So no read or join changes.
    "f451026fbf284b39": "4671fd8001f14ac0",  # the readKey: laptop_ocr.read_key, warm_first
    "c4e8337e9a69d078": "259f3a8320ea658f",  # file_gale_listener's join_key
    # validate_shape_folds.misplaced_indicators passes a word that says how a charade's pieces join (_joins_pieces and its
    # two helpers, over validate_committed's SELECT_NOUNS and SELECT_ADVERBS): the only definitions either key covers that
    # differ. The rule reads a hint's wordplay tree, which no scanned page's reading has. So no read or join changes.
    "eae52a1c0ee6901f": "eaa589fcd33b3838",  # the readKey: laptop_ocr.read_key, warm_first
    "4ff878552cc76537": "6c0bdb077da2c84b",  # file_gale_listener's join_key
    # The same rule asks an inner op for a word of its own type (_lacks_role) and a place word to stand between the pieces
    # or move one. The rule reads a hint's wordplay tree, which no scanned page's reading has. So no read or join changes.
    "c485edf221edaa48": "eaa589fcd33b3838",  # the readKey: laptop_ocr.read_key, warm_first
    "05f2b446dc5f3254": "6c0bdb077da2c84b",  # file_gale_listener's join_key
    # errata.CORRECTED no longer takes "a misprint that must be corrected before solving" for the paper's own
    # correction (Listener 4111, 4180; tests/test_errata.py): errata.find, old against new, differs on none of the
    # 1898 preambles filed or in tools/data/preambles.json, and no scan or grid code covers it.
    "f169e06d130f5d90": "9ad03440d8c0445d",  # the readKey: laptop_ocr.read_key, warm_first
    "be2c58a6c94f89c8": "2ede33623f981f11",  # file_gale_listener's join_key
    # The errata rule above, as joined onto this master (batch-1229a): the two pins above were computed on the branch's own
    # base and name neither key here. tools/ with master's errata.py gives master's keys, so errata.py alone moves them;
    # errata.find, old against new, differs on 2 of 1944 preambles filed or in tools/data/preambles.json, those of
    # Listener 4111 and 4180, which this batch files.
    "8b5cbcea6c3b03a1": "ba207f8a758f4812",  # the readKey: laptop_ocr.read_key, warm_first
    "ed99a9fd537ba597": "dd9b3a1096039e3d",  # file_gale_listener's join_key
    # A fill files the squares it proves (full_squares.worked_out, asked by apply_solution and of a `fullSquares` that changed),
    # and the hint checks read a letter dropped throughout an `alteration` and a clue less its `spare` letters
    # (hidden_messages, validate_annotations). Each needs a fill, a `preambleGrants` or a hint, which no scanned page's
    # reading has. So no read or join changes.
    "8d8ede7a2ef0976c": "9cc0d3859754709d",  # the readKey: laptop_ocr.read_key, warm_first
    "4583a409f5db53b8": "bf3019aa8ad5c3ff",  # file_gale_listener's join_key
    # The errata rule above, on master 270792106a9: tools/ with master's errata.py gives master's keys, so errata.py alone
    # moves them.
    "9240f9c106cbe457": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "a786b1b7b060ead5": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # puzzle_integrity checks a `marked` square's text and shading (619d0d871e8): only a typed page (MARKS_SEEN) has any, so
    # no scanned page's reading or join changes.
    "f5048c9d49ceb413": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "e8b74da4d1191ea2": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # The same, with source_rows.COUNTS_STATED reading more ways a preamble says a count is not the light's length: with
    # master's source_rows.py the tree computes the keys above, and the rule, old against new, differs on none of the 820
    # preambles filed or in tools/data/preambles.json.
    "25ad9f51863814f1": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "ad8b38375b061ffa": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # puzzle_integrity.check_length takes a count of squares where a light has a `split` (aaa4987637f), and content_hash
    # adds the clues printed off the grid (`offGrid`): no scanned page's reading has either. So no read or join changes.
    "197763199a46333d": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "194ce3ff894c1506": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # puzzle_write.check_not_copy also refuses a new book or newspaper id whose clues are the other's cut short (cut_copies).
    # It is asked when a puzzle is filed, never while a page is read or joined. So no read or join changes.
    "28f42fc0f9471517": "f53a9f5697b268e0",  # the readKey: laptop_ocr.read_key, warm_first
    "93c0b46374c5e401": "063db360834da9f8",  # file_gale_listener's join_key
    # The three rules above together (marked squares, split and off-grid lights, cut_copies), on one tree.
    "7617337dba81d572": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "cb51afe33db16cd9": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # source_rows.counts_waived also waives the counts of the ten pages tools/data/listener_counts_altered.tsv names, looked up
    # by puzzle id, and errata.CORRECTED no longer takes "corrected letters" or "corrected misprints" for an erratum: old
    # against new, no preamble of tools/data/preambles.json with "corrected" in it differs. So no other page's read or join
    # changes.
    "92c0362d1cdd7ecc": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "2e61f6a40f227e49": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # Rules for typed pages on top of the above (more preamble wordings in source_rows.COUNTS_STATED, square labels and
    # clueless lights in puzzle_integrity.py, rows in the Listener tables looked up by puzzle id): asked when a typed
    # puzzle is filed or checked, never of a scanned page's own reading. So no read or join changes.
    "7c8e175476054840": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "4cad7d6d71ed43bb": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # source_rows.symbols_waived asks for the `symbols` flag alone, and puzzle_integrity.check_symbols takes it without a
    # preamble where two crossing answers both give each symbol. Only a solved puzzle files the flag, never a scanned
    # page's reading. So no read or join changes.
    "1c719d3476295d3e": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "bbdcdd6ad5744a5a": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # puzzle_integrity.check_extra_cells takes a text in a black square that says it is `black`, and checks a `dotted`
    # line. Both keys come from rows typed by hand for a typed page, never from a scanned page's reading, and a mark
    # without `black` is judged as before. So no read or join changes.
    "1868fc1ca1981b18": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "d378bcbebbec8f37": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # source_rows' table of counts a preamble alters takes more rules, and its rows are looked up by puzzle id. It is
    # asked only when a typed puzzle is filed or checked, never as a scan is read or joined. So no read or join changes.
    "9fc8fa2131243b27": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "106f1799a01d8379": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # A mark may be a `stroke` across a square: the typed marks table reads it and check_extra_cells refuses one in a
    # black square. Marks come from rows typed by hand for a typed page, never from a scanned page's reading. So no read
    # or join changes.
    "62b7b44e71288cff": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "716394cfb7e4b3f2": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # The counts a preamble alters are let off light by light, as their row says, no longer the whole page. Only pages in
    # the table, looked up by puzzle id, are judged otherwise, when a typed puzzle is filed or checked, never as a scan is
    # read or joined; the date checks (integrity_dates) that moved with them judge a filed puzzle too. So no read or join
    # changes. The readKey is the one warm_first._own_read_key hashes, by read_edition's reach.
    "795e2f658ec8c329": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "4d601c95032c1a9b": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # A typed puzzle may hold `blank` and `drawn`, read off a typed page's eye table and checked by check_extra_cells.
    # Nothing a scan is read or joined by changes. (Each stands for the key the code had just before.)
    "9bf4e9c3be9d4114": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "750403af4f0c72b4": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # Two typed Listener forms (alternate entries clued, numbers inside their lights), and a filed puzzle's numbersInside
    # check. Both are asked only when a typed puzzle is filed or checked; no scanned page's reading sets either. So no
    # read or join changes.
    "a277f2e49383e380": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "d34ad3af8d1ff33d": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # ocr_clues.lone_printed takes a letter beside an equation's sign two readers typed (Listener 3839's "'s + x = ?"), and
    # file_gale_listener.blocked leaves out the cells outside a shaped grid (No 3770): both only let through a page typed
    # clues file; no reading changes, and no other refused number is rejoined.
    "14b5974f1382106e": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "3f5880d267d25288": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # Rules for typed pages on top of the above (more preamble wordings in source_rows.COUNTS_STATED, square labels and
    # clueless lights in puzzle_integrity.py, rows in the Listener tables looked up by puzzle id): asked when a typed
    # puzzle is filed or checked, never of a scanned page's own reading. So no read or join changes.
    "c522d38a927a1c44": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    # puzzle_integrity.PRINTED_TWICE gains the clue Listener 3778 prints under two lights, and check_paths a step over an
    # ignored column of a puzzle with `lightPaths`: both judge a typed puzzle by its id or its own paths. The rest that
    # moved loads less for the same answers (ocr_clues.word_counts are clue_lm's words without its pairs; the ledgers' and
    # the clue store's `only`, `numbers`, `keep`). So no read or join changes.
    "fb991da65769a280": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "86f24eb003798f1b": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # A clue may name another light by its number ("What 37D may do"), a counts_altered row may cap its number, and a typed
    # puzzle's counts are judged with its preamble. No read changes. A joined clue is only let through where it was
    # refused before, never refused anew, so the joins that stand hold; one refused so far waits for its next join.
    "a144ba0e9d30b2b3": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "c0619756af6f6bf4": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # puzzle_integrity also asks `clueGroups` (the page's own clue headings) to list every light once, and holds the numbers
    # of `unnumbered` lights to reading order. Both keys are only ever on a puzzle filed from typed pages; the checks return
    # at once for any other. So no read or join changes.
    "7d92d87eed552abe": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "a0162621664a5419": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # puzzle_integrity.no_number_faults adds up the lights with no clue of a puzzle with `unnumbered` lights by its
    # preamble's counts (unclued_counts, taken out of file_typed_pages). Only a puzzle filed from typed pages has such a
    # light; the check returns at once for any other. So no read or join changes.
    "132a867a88c99fc6": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "2b24acf697df6f72": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # unclued_counts reads a count of one ("one further grid entry is unclued"); reached only by the same check.
    "544c464da0980c75": "091804815e438dfb",  # the readKey: laptop_ocr.read_key, warm_first
    "416cfebc13084a88": "52284f98c3f1cb89",  # file_gale_listener's join_key
    # The checks of `unnumbered` lights add the count a printed solution shows where the preamble gives none
    # (paper_notes.mended), and count a light whose number is printed with no clue. Only a puzzle with such lights reaches
    # either, and only typed pages file one. The keys named are those of master before the edit.
    "8067081645be7423": "4b8cb5ce5f057f96",  # the readKey: laptop_ocr.read_key, warm_first
    "86daaa8cb7133d16": "c908e8654f9fe2e6",  # file_gale_listener's join_key
    # A grid that is no rectangle (`board`): its checks act only on a puzzle with `board`, which no reader files. The
    # check for stars also reads a loose clue's line (`offGrid`), and the one for names printed in the squares skips
    # `unnumbered` lights, which only typed pages file. The keys named are those of master before the edit.
    "199071bfeaf6f1e3": "3ee31afbb34075da",  # the readKey: laptop_ocr.read_key, warm_first
    "202c58ed3530226e": "f7512dc956ba30eb",  # file_gale_listener's join_key
    # Clues in running text or verse (`runningClues`, `clue.breaks`), `figures` beside the grid, a `clueGroups` group with no
    # heading and a label by the grid's edges: the checks and the code that moves `breaks` with a clue's words act only on a
    # puzzle with those keys, which only typed pages file. The keys named are those of master before the edit.
    "d5e426185f0c93d6": "1ba5cc90bc367062",  # the readKey: laptop_ocr.read_key, warm_first
    "cdc54580bee88288": "c914f5844ea3d54c",  # file_gale_listener's join_key
    # unclued_counts.loose_misfit counts no lights by a page's one line of running text: asked of a typed puzzle's unnumbered
    # lights alone. The keys named are those of master before the edit.
    "1c34e273f8c9b026": "7f7be99709419357",  # the readKey: laptop_ocr.read_key, warm_first
    "2e055d158b262f2d": "2826a92c61d3be65",  # file_gale_listener's join_key
    # A light's label may open with the page's marks (puzzle_integrity.number_label): asked of a puzzle with labels, which only
    # typed pages file. The keys named are those of master before the edit.
    "efca7e425ae8f12b": "9e295d4d159078cc",  # the readKey: laptop_ocr.read_key, warm_first
    "a84e87d2a7dff187": "2379938d54d6b8cc",  # file_gale_listener's join_key
    # Listeners 700, 2701, 1531 and 1589: italic clues, printed dots and an `offGrid` line's `after` (puzzle_integrity,
    # groups.line_name): asked when a typed puzzle is filed or checked, never of a scanned page's own reading. The keys
    # named are those of master before the edit.
    "a597b61380a3d32c": "876b614f6e474861",  # the readKey: laptop_ocr.read_key, warm_first
    "365f7abf13ebdb6d": "0ac68fc579af448e",  # file_gale_listener's join_key
    # openGrid's way `string`, its printed bars, and a label by a whole row's edge name (open_grid, puzzle_integrity.own_label):
    # asked only of a puzzle with those keys, which only typed pages file. The keys named are those of master before the edit.
    "87562a14cfb39cbd": "68393bc61c276bf2",  # the readKey: laptop_ocr.read_key, warm_first
    "306f2a2e194485f2": "5a50316587858264",  # file_gale_listener's join_key
    # A linked light the page prints no line for may stand in two groups (validate_committed.check_groups,
    # puzzle_io.prints_no_line), and unclued_counts leaves such a light out of the lights a loose line is for: only a page
    # filed with "silent" lights reaches either. No reading changes; a number refused for two such groups is not joined
    # again by itself. The keys named are those of master before the edit.
    "92f28a84fcd4d023": "95f2dafb468cd74c",  # the readKey: laptop_ocr.read_key, warm_first
    "b6c9bf92ed375b4e": "78e1245e6e873e83",  # file_gale_listener's join_key
    # A `lightPaths` page that prints no numbers (Listener 4246): puzzle_integrity.check_paths takes `noNumbers` in place of
    # `squareLabels`. Asked of a puzzle with `lightPaths` only, which only typed pages file. The keys named are those of
    # master before the edit.
    "ee44346d7bd36f1e": "95f2dafb468cd74c",  # the readKey: laptop_ocr.read_key, warm_first
    "1e1eff02776fdd4c": "78e1245e6e873e83",  # file_gale_listener's join_key
    # definitions.removed_word_device reads "an extraneous word" and removed_word_span finds the word inside a definition:
    # asked of a hint alone. source_rows.PRINTED_COUNT_WRONG gains Listener 3432's row, found by its id. So no read or join
    # changes. The keys named are those of master before the edit.
    "4382965fdfbf0dd7": "68e01793edf48877",  # the readKey: laptop_ocr.read_key, warm_first
    "d78a1ef3d0095801": "911eed5aa6232433",  # file_gale_listener's join_key
    # definitions.misplaced_definitions may be asked of one list of clues, and read_preamble refuses a clueElsewhere it
    # rules out: both are asked of a themed puzzle's preamble when a fill or a reading of it is judged, never of a page's
    # own reading. So no read or join changes. The keys named are those of master before the edit.
    "a216f5267df08afb": "ef1c5a8c6bb46607",  # the readKey: laptop_ocr.read_key, warm_first
    "f9b020793db7a6ad": "3a513b58ac8045f2",  # file_gale_listener's join_key
    # apply_solution lets a person's fill leave a light unsolved, and puzzle_integrity.loose_faults says more of a line no
    # light names: asked of a fill, and of a puzzle with looseClues, never of a page's own reading. So no read or join
    # changes. The keys named are those of master before the edit.
    "84bf10f0fdd860b2": "bba924e07c1dbc4d",  # the readKey: laptop_ocr.read_key, warm_first
    "d7e5d1d9f8fb8392": "ae84a17fb16d403a",  # file_gale_listener's join_key
    # az_letters.letters reads a text of another alphabet's capitals alone as those letters: an English page has none, and
    # any text with an A-Z letter reads as before. So no read or join changes. The keys named are those of master before the
    # edit.
    "03c25a38639940e2": "bba924e07c1dbc4d",  # the readKey: laptop_ocr.read_key, warm_first
    "8fb199488da6b313": "ae84a17fb16d403a",  # file_gale_listener's join_key
    # apply_solution.main takes the withheld note off a light a retry fills only where it has one: asked of a solve's fill,
    # never of a page's own reading. So no read or join changes. The keys named are those of master before the edit.
    "7eed532638c12517": "bba924e07c1dbc4d",  # the readKey: laptop_ocr.read_key, warm_first
    "f25868118e931080": "ae84a17fb16d403a",  # file_gale_listener's join_key
    # A clue that only points at the preamble is told by one test, preamble_grants.only_points, which source_rows.duplicated_clues
    # asks too: it also takes "special instructions", "Unclued - see preamble" and a count in words. A page's own reading
    # that prints such words on two lights is no longer refused for it; that number is not joined again by itself. The hint
    # checks that moved with it are asked of a hint alone. The keys named are those of master before the edit.
    "5ff34be477aad920": "bba924e07c1dbc4d",  # the readKey: laptop_ocr.read_key, warm_first
    "6142bb2aa47d5aec": "ae84a17fb16d403a",  # file_gale_listener's join_key
    # errata keeps a setter's sentence on what was done to the clues as a set, and source_rows.duplicated_clues tells clues of
    # digits and gaps apart by their gaps: only pages printed so move (Listener 2368, 3695, 3802, filed from typed pages);
    # refused numbers elsewhere are not rejoined. The keys named are those of master before the edit.
    "6319ada964bc5bf8": "bba924e07c1dbc4d",  # the readKey: laptop_ocr.read_key, warm_first
    "af59070ce30f57b2": "ae84a17fb16d403a",  # file_gale_listener's join_key
    # definitions.REMOVED_WORD knows more preambles' words for a clue's surplus word, reads a report of one, and cuts a
    # definition back from it; the noIndicator and linkVocab findings say the line to write: asked of a hint alone, and a page
    # being read has none. So no read or join changes. The keys named are those of master before the edit.
    "28b1f578125760da": "6b7a179cf0b27b74",  # the readKey: laptop_ocr.read_key, warm_first
    "94ee0ed035cf9ec5": "2d069ff8141d47f2",  # file_gale_listener's join_key
    # Refusals loosened for typed pages: a heading or lone letters seen printed, a clue all symbols, a plural "s" after a blank,
    # stub and notation clues on two lights, a count in words, a setter's rule in errata. With them, the refusals and typed links
    # master loosened after its last pin (85212ead8c9, db34c0652e5, 6151203ff4f and later). Refused numbers are not rejoined
    # by themselves. The keys named are those the results stand under, as in the pins above.
    "dc95941570a84891": "bba924e07c1dbc4d",  # the readKey: laptop_ocr.read_key, warm_first
    "84402f1faf4796fc": "ae84a17fb16d403a",  # file_gale_listener's join_key
    # The same loosened refusals with REMOVED_WORD's hint checks above, and labels opening with a pair's number: typed pages only.
    # The keys named are those the results stand under, as in the pins above.
    "e9793e968e49ec1a": "bba924e07c1dbc4d",  # the readKey: laptop_ocr.read_key, warm_first
    "81dd6146f2f7384b": "ae84a17fb16d403a",  # file_gale_listener's join_key
    # Clues with letters the print lost (`clue.damaged`, damaged_print), `drawn` lines beside the grid, a label across both clue
    # columns and a label that opens with a short word: asked of a puzzle with those keys or that mark, which only typed pages
    # file. So no read or join changes. The keys named are those of master before the edit.
    "5258d339098e8bfd": "22ffa50c36ff30d3",  # the readKey: laptop_ocr.read_key, warm_first
    "843223c69e3de8a2": "3777833bab6014b5",  # file_gale_listener's join_key
    # Coded letters, misprinted clue numbers, a box of lines and captions in halves (puzzle_integrity): asked only of a puzzle
    # with those keys, which only typed pages file; and rows of 3091 in the misprint tables, looked up by its id. So no read or
    # join changes. The keys named are those the results stand under.
    "c25522921eaf5760": "03fb8288189b3bbe",  # the readKey: laptop_ocr.read_key, warm_first
    "c9d9d4636c40d124": "68e5a4fcbac29d28",  # file_gale_listener's join_key
    # Clue lines that name their lights (`offGrid` `lights`: puzzle_integrity.named_faults, groups.line_lights) and a light that
    # bends from its number: asked only of a puzzle with those keys, which only typed pages file. So no read or join changes.
    # The keys named are those the results stand under.
    "78957bee326bbde8": "7679fb82223cc4d6",  # the readKey: laptop_ocr.read_key, warm_first
    "52f7f2033e8897d7": "fd7887cd9d1f8586",  # file_gale_listener's join_key
    # groups.line_lights looks lights up by id only for a line that names its own, and named_faults asks one thing more: a puzzle
    # with those keys alone reaches either. So no read or join changes. The keys named are those the results stand under.
    "5c9bafa12ee92e86": "1d509f9e412eaa2a",  # the readKey: laptop_ocr.read_key, warm_first
    "05f24c269d5d1720": "f40fcba316a46e32",  # file_gale_listener's join_key
    # A preamble that says every entry is a number files `numeric` (source_rows.numbers_stated, puzzle_write.prepared,
    # puzzle_integrity.check_numeric), and such a puzzle's counts may be its clued words' (words_counted). The writer sets the
    # flag before the check asks for it, so nothing read or joined is refused or changed; the filed Listeners it holds of have
    # it. The keys named are those of master before the edit.
    "d32c59bee59da598": "c0bfad24322faf5e",  # the readKey: laptop_ocr.read_key, warm_first
    "f9d4c529c790c11e": "15a497beefa1ebac",  # file_gale_listener's join_key
    # A label of a mark alone keeps it (puzzle_integrity.check_paths): asked only of a puzzle with `lightPaths`. So no read or
    # join changes. The keys named are those the results stand under.
    "edaf19f2ad6c3faa": "8aa3e3263e50baa9",  # the readKey: laptop_ocr.read_key, warm_first
    "8fba539a5b56c130": "d06fc725bd12d049",  # file_gale_listener's join_key
    # definitions.misplaced_definitions knows one more wording and preamble_grants.without_misplaced is asked of a fresh
    # reading of a preamble: both of a themed puzzle's fill or reading, never of a page's own. So no read or join changes.
    # The keys named are those the results stand under.
    "15c365fc10568240": "2ea2debeb2cb76e5",  # the readKey: laptop_ocr.read_key, warm_first
    "d91f73dbc49c210f": "2cdf9c5c816153df",  # file_gale_listener's join_key
    # ring_lights reads and holds what a preamble says the outer squares spell: asked only of a puzzle with startHidden,
    # which only typed pages file. So no read or join changes. The keys named are those the results stand under.
    "35d932c78acb4a21": "2ea2debeb2cb76e5",  # the readKey: laptop_ocr.read_key, warm_first
    "2409fc20a419ad07": "2cdf9c5c816153df",  # file_gale_listener's join_key
    # ring_lights holds a light that may take its number's own square (startHidden `centreIn`): asked only of a puzzle with
    # startHidden, which only typed pages file. So no read or join changes. The keys named are those the results stand under.
    "275dc9a03ae2cbf5": "6145bbba77f27eac",  # the readKey: laptop_ocr.read_key, warm_first
    "791c33de77f7ae42": "4822eb505cc704b6",  # file_gale_listener's join_key
    # ring_lights, cube, grid_parts and line_squares hold the net of a dodecahedron (startHidden `anticlockwise`, edgesMatch as a
    # list of cells, a `jumbled` line with its number's own square): asked only of a puzzle with those keys, which only typed pages
    # file; and apply_solution takes a letter met over an edge as crossed, puzzle_integrity an unclued light's squares as white for a
    # line with squares of its own. So no read or join changes. Reasoned, not measured on kept results. The keys named are those of
    # master before the edit.
    "c9fe9f0ae3f741a7": "a6754745a1726a68",  # the readKey: laptop_ocr.read_key, warm_first
    "6b0c1792ef092ae6": "dc1ad6bb114312df",  # file_gale_listener's join_key
    # ring_lights goes round a thick line (round_line), and places letters by the alphabet (startHidden `beside`, `way` any): asked only
    # of a puzzle with startHidden, which only typed pages file. So no read or join changes. The keys named are those the results stand under.
    "f62d1ae333b2886e": "98395c743562dfd6",  # the readKey: laptop_ocr.read_key, warm_first
    "9f7e4ab6a9b93ce4": "dc1ad6bb114312df",  # file_gale_listener's join_key
    # Four more signs (SYMBOL_NAMES) and sharedSigns: asked only of a puzzle with symbols true, which a solve's fill files,
    # never a page's own reading. So no read or join changes. The keys named are those the results stand under.
    "044cea7759055c0e": "881ed2873053cae4",  # the readKey: laptop_ocr.read_key, warm_first
    "dfc421c9cf743b24": "ac4681181d1a9888",  # file_gale_listener's join_key
    # openGrid's ways `edge` and `sum`, and `blocksToAdd` (open_grid, full_squares.fill_finds, puzzle_integrity.added_blocks_faults,
    # and ADDS_BARS, asked of `barsToAdd` alone): only of a puzzle with those keys, which only typed pages file. So no read or join
    # changes. The keys named are those the results stand under.
    "bf7c961b5143cfc5": "881ed2873053cae4",  # the readKey: laptop_ocr.read_key, warm_first
    "33ee632655f3275e": "ac4681181d1a9888",  # file_gale_listener's join_key
    # openGrid's way `heading` and its options (open_grid, and full_squares and puzzle_integrity through it): asked only of a
    # puzzle with that key, which only typed pages file. So no read or join changes. The keys named are those of master before
    # the edit.
    "a011342af11b18a7": "881ed2873053cae4",  # the readKey: laptop_ocr.read_key, warm_first
    "bfca9135583a03be": "ac4681181d1a9888",  # file_gale_listener's join_key
    # A second character of blank: asked only of a puzzle with blank, which a person's rows file. So no read or join
    # changes. The keys named are those the results stand under.
    "077ad717011dd506": "881ed2873053cae4",  # the readKey: laptop_ocr.read_key, warm_first
    "b11b1b37ae910467": "ac4681181d1a9888",  # file_gale_listener's join_key
    # NUMBERS_STATED takes "commences with zero" (source_rows), which no filed Listener's preamble says, and ADDS_BARS "partition"
    # (puzzle_integrity), asked of `barsToAdd` alone. So no read or join changes. The keys named are those of master before the edit.
    "d5dd754049245ed2": "7dc3ee6d3a604f09",  # the readKey: laptop_ocr.read_key, warm_first
    "b12be0935dd7bf9e": "f56e2ba6d9b7f319",  # file_gale_listener's join_key
    # groups.read_in and marked_in (a light a linked answer reads backwards): asked only where a holder has backwards, which
    # typed pages file. So no read or join changes. The keys named are those the results stand under.
    "53acce62ef20bc71": "be976b6fcc571379",  # the readKey: laptop_ocr.read_key, warm_first
    "aaa5f65d34c93204": "ce6775b677da444a",  # file_gale_listener's join_key
    # Grids in parts (grid_parts, and puzzle_integrity, groups and open_grid through it): asked only of a puzzle with
    # `numberedParts`, an openGrid of way `block` or a `notEntered` line, which only typed pages file. So no read or join changes.
    # The keys named are those the results stand under.
    "b547811a7d3a1f35": "be976b6fcc571379",  # the readKey: laptop_ocr.read_key, warm_first
    "8bc32f99e24b260a": "ce6775b677da444a",  # file_gale_listener's join_key
    # check_paths lets plain numbers stand beside link labels: asked only of a puzzle with lightPaths. So no read or join
    # changes. The keys named are those the results stand under.
    "02f158cdc68fd434": "b150e7d04c76e37c",  # the readKey: laptop_ocr.read_key, warm_first
    "f06578033c34e6ad": "4e11d1c53fda6ec9",  # file_gale_listener's join_key
    # ADDS_BARS reads one more wording: asked only of a puzzle with `barsToAdd`, which only typed pages file. So no read or join
    # changes. The keys named are those of master before the edit.
    "07fed91efecd5edf": "920390185d31ad2c",  # the readKey: laptop_ocr.read_key, warm_first
    "b930443934156f9c": "4f6ab13852d0ea72",  # file_gale_listener's join_key
    # A fullSquares grant by the page's counts (preamble_grants, full_squares): asked only of a puzzle with that grant,
    # which two typed rows file. So no read or join changes. The keys named are those the results stand under.
    "bb6e9c17b067e2c0": "920390185d31ad2c",  # the readKey: laptop_ocr.read_key, warm_first
    "9d7a0cd85658d737": "4f6ab13852d0ea72",  # file_gale_listener's join_key
    # puzzle_integrity asks added_blocks_faults of a puzzle: it says nothing of one without `blocksToAdd`, which only typed pages file.
    # So no read or join changes. The keys named are those the results stand under.
    "c8a3cdfdd96bdeb5": "bbafdb729893836d",  # the readKey: laptop_ocr.read_key, warm_first
    "2bf77824361d92d0": "f6f79eb42c00968b",  # file_gale_listener's join_key
    # Clue lines named by a grid's parts are judged with the loose lines (puzzle_integrity.loose_faults): asked only of a puzzle with
    # `numberedParts`. So no read or join changes. The keys named are those the results stand under.
    "5941032494ff4c39": "bbafdb729893836d",  # the readKey: laptop_ocr.read_key, warm_first
    "6678c06eb6ce711a": "f6f79eb42c00968b",  # file_gale_listener's join_key
    # A list for each part of a grid (grid_parts.list_faults, outside, unnumbered lights): asked only of a puzzle with `numberedParts`,
    # which only typed pages file. So no read or join changes. The keys named are those the results stand under.
    "95943adb577cf437": "bbafdb729893836d",  # the readKey: laptop_ocr.read_key, warm_first
    "8cc1d43b6cd2a610": "f6f79eb42c00968b",  # file_gale_listener's join_key
    # Bars a page must include or rearrange, lines named by their first squares, starred numbers, and "A: 3-5" (open_grid,
    # file_typed_pages.open_puzzle, ADDS_BARS): asked only of a puzzle with `openGrid` or `barsToAdd`, which only typed pages
    # file. So no read or join changes. The keys named are those the results stand under.
    "12401d86bc2c66af": "bbafdb729893836d",  # the readKey: laptop_ocr.read_key, warm_first
    "ca056a63c1ec96f8": "f6f79eb42c00968b",  # file_gale_listener's join_key
    # held_files keeps a puzzle file's entry by its git blob (file_archive_org_puzzles.held_rows): where it is kept, never
    # what it is. So no read or join changes. The key named is that of master before the edit.
    "5a9996e93bdb32e3": "61ec272c1ca80705",  # the readKey: laptop_ocr.read_key, warm_first
    # A clue that gives no words (preamble_grants.pointed_at, see_clue.pointer)
    # is asked only as a puzzle's hints are checked and filed: no read or join
    # changes. The keys named are those the results stand under.
    "b6e2a8818e643e1f": "c1827f42676b9d01",  # the readKey: laptop_ocr.read_key, warm_first
    "b3b12ed13e94c77c": "ffdd614fbbbb9abb",  # file_gale_listener's join_key
    # Two-part answers that trade their second parts (entry_method.traded, through puzzle_integrity.check_alterations): asked
    # only of a puzzle whose preamble says so, as it is filed or checked, after its page is read and joined. So no read or join
    # changes. The keys named are those the results stand under.
    "bd13882969d1b861": "3a916c459f12747f",  # the readKey: laptop_ocr.read_key, warm_first
    "f0d27ae80fa822b3": "afb2a412914e4ee3",  # file_gale_listener's join_key
    # Labels with square brackets or a star inside them and an "anag." typed twice (typed_forms, puzzle_integrity.check_paths),
    # and Greek capitals in an unclued light (check_extra_cells): asked as a typed page is filed or a puzzle checked, and no
    # plain puzzle is judged otherwise. So no read or join changes. The keys named are those of master before the edits.
    "bede09ebdebf4933": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "f998a4c67526bf2b": "4044fb570cf52d91",  # file_gale_listener's join_key
    # And a star after a way letter's round brackets, "(14[R])*" (puzzle_integrity.check_paths): asked only of a `lightPaths` puzzle.
    "3f8e233d61a6fe8b": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "5f09c42c2c45fb54": "4044fb570cf52d91",  # file_gale_listener's join_key
    # Squares counted where the lines of a page that states their paths conflict (open_grid.conflicts, full_squares): asked only of a
    # puzzle with `openGrid`, which only typed pages file. So no read or join changes. The keys named are those of master before the edits.
    "72830ff0364f4c84": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "eb2a355ff3bcdd0e": "4044fb570cf52d91",  # file_gale_listener's join_key
    # listener-4059, 2026-12-31: lines that start at printed marks, and lists priced apart, on a heading page; no other page has either
    "e1de8f607ac20ff7": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "a2cc850d3e665527": "4044fb570cf52d91",  # file_gale_listener's join_key
    # listener-861, 2026-12-31: a third way of `sums`, a clue the product of its answer's letter values, set on a puzzle by a person
    "c57f230459f13b12": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "70f5c28bb2ee22e6": "4044fb570cf52d91",  # file_gale_listener's join_key
    # listener-3451, 2026-12-31: a line may take part of a full square on a page that counts squares (`partSquares`); no other page has it
    "2d87876a13d62892": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "63b71d956a31bae2": "4044fb570cf52d91",  # file_gale_listener's join_key
    # listener-1615, 2026-12-31: typed `[printed *N]`, and a `shared` rule of listener_counts_altered.tsv stamping `overlap`
    # as a typed page is filed; no earlier typed form or row has either, so no kept read or join changes
    "8b48f482aafaf5d9": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "3d2e45736173868a": "4044fb570cf52d91",  # file_gale_listener's join_key
    # Twixt joins the elisions that keep a quote mark and an apostrophe (punctuation.TWO_APOSTROPHES). A read's votes ask
    # only whether a clue has faults once mended, and a clue so opened has none mended or not, so they choose alike; only the
    # text of such a clue differs, as it is filed. So no kept read or join changes.
    "5072164eab2f346a": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "aa72a721ff9ec07b": "4044fb570cf52d91",  # file_gale_listener's join_key
    # openGrid's way `spiral` (open_grid.spiral_faults and spiral_page_faults): asked only of a puzzle with that way, which only
    # typed pages file. So no read or join changes. The keys named are those the results stand under.
    "824d9867d258ae7f": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "9be3dbd39ddd46ae": "4044fb570cf52d91",  # file_gale_listener's join_key
    # listener_counts_altered.tsv's rule `common` in place of `shared`, and no stamping of `overlap`: no row of the table had
    # `shared`, and only a typed page's filing asks. So no kept read or join changes. The keys named are those the results stand under.
    "3c2b81dca18c7e2b": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "08b9a8645b4da457": "4044fb570cf52d91",  # file_gale_listener's join_key
    # A link label with a word between two lights ("6 the 35"), and "Anag. 19" or "Rev. 19" as a light's label: only a typed page's shape
    # row lays the first, and puzzle_integrity's label check lets the second by. No kept read or join holds such a label, so none changes.
    # The keys named are those the results stand under.
    "4d2874fff2970f29": "15aaeb2e938b2974",  # the readKey: laptop_ocr.read_key, warm_first
    "9135493297df7ac7": "4044fb570cf52d91",  # file_gale_listener's join_key
    # ocr_clues.lone_printed takes a Greek word of one letter two readers typed (Listener 400's article). No read of a scan
    # types Greek with a breathing mark, so no kept read or join changes. The keys named are those of master before the edit.
    "e5fa4ea21afdd234": "b40bbcc67682b2c4",  # the readKey: laptop_ocr.read_key, warm_first
    "24106300ddb79665": "16f36ffb48486129",  # file_gale_listener's join_key
    # puzzle_integrity's label check lets "28. anag." and "32B anag." by (Listeners 396 and 422): only a typed page's shape row
    # lays such a label. No kept read or join holds one, so none changes. The keys named are those the results stand under.
    "7b356bda77c18951": "54c6e003c873e6c8",  # the readKey: laptop_ocr.read_key, warm_first
    "bf8b4a92b2c35b2b": "16f36ffb48486129",  # file_gale_listener's join_key
    # NOT_ENTERED (puzzle_integrity) takes a preamble that clues the shorter of two words and leaves the longer unclued
    # (Listener 3454), asked only of a `notEntered` line, which only typed pages file. So no read or join changes. The keys
    # named are those the results stand under.
    "55c37f08b311ea11": "54c6e003c873e6c8",  # the readKey: laptop_ocr.read_key, warm_first
    "e3e1be387c19d32f": "16f36ffb48486129",  # file_gale_listener's join_key
    # puzzle_integrity's label check lets an across and a down light of one number print one label (Listener 422's "(24)*"):
    # asked as a lightPaths puzzle is written, after its page is read and joined, and it only lets by what was refused. So
    # no kept read or join changes. The keys named are those the results stand under.
    "997270bc012fadbe": "9951bf8b7c76ef22",  # the readKey: laptop_ocr.read_key, warm_first
    "7bd9d629d6925f0b": "4975ef4242e46e46",  # file_gale_listener's join_key
    # A clue that says only "Unclued" is one that only points at the preamble (preamble_grants.POINTER):
    # asked as hints are checked and filed, and by source_rows.duplicated_clues, which no longer refuses a
    # page printing it on two lights. So no kept read or join changes. The keys named are master's without the edit.
    "db60e58dc8c728d0": "9951bf8b7c76ef22",  # the readKey: laptop_ocr.read_key, warm_first
    "e228429cf00bf811": "4975ef4242e46e46",  # file_gale_listener's join_key
    # Clue lines under two numbers of one word (groups.word_pairs, listener-1583) and
    # a line's `backwards`: asked only of a line that names its lights, which only typed
    # pages file. So no read or join changes. The keys named are those the results stand under.
    "347d633c89e84ca2": "9951bf8b7c76ef22",  # the readKey: laptop_ocr.read_key, warm_first
    "1bcc60b4fbbfea11": "4975ef4242e46e46",  # file_gale_listener's join_key
    # Sets of clues a space alone parts (`gap` of a clueGroups group, listener-3224): asked only
    # of clueGroups, which only typed pages and held copies file, after a page is read and joined.
    # So no read or join changes. The keys named are those the results stand under.
    "d8e92d24bee01daa": "9951bf8b7c76ef22",  # the readKey: laptop_ocr.read_key, warm_first
    "991812dff701f9fb": "4975ef4242e46e46",  # file_gale_listener's join_key
    # loose_grid and loose_numbering fit a loose page under its printed numbers and loose_faults lets letter-keyed lines by;
    # all act as a typed page is filed, after its page is read and joined, so no read or join changes. The keys named are
    # those the results stand under.
    "7ac1f96cdb76d85d": "a6548a3fab6bc688",  # the readKey: laptop_ocr.read_key, warm_first
    "ee89134aad0c22ca": "864478899b99e355",  # file_gale_listener's join_key
    # openGrid's way `joined` (barred_lights.joined_faults, listener-832), the total of a word's letters (`sums`, listener-1207), a
    # cipher in pairs (listener-3240), `setterNote` and the lights that may share a `label`: each is asked only of a puzzle with
    # that key, which no reader or join writes. A joined label or a star after a count is read as a typed page is filed. So no
    # read or join changes. The keys named are those the results stand under.
    "92683c65aa846339": "a6548a3fab6bc688",  # the readKey: laptop_ocr.read_key, warm_first
    "52cb3d2e53fab539": "864478899b99e355",  # file_gale_listener's join_key
    # A loose page's numbered clue may be for two lights, a loose line's count may be of the word clued, and U = up turns a
    # down light (listener-1727): no scan is read or joined otherwise.
    "142be76755a1d504": "a6548a3fab6bc688",  # the readKey: laptop_ocr.read_key, warm_first
    "398928bcf77d95c4": "864478899b99e355",  # file_gale_listener's join_key
    # source_rows.counts_others: on a page whose preamble says its italicised clues are anagrams with the number of letters
    # in each, a clue wholly in italics counts other words than its light (Listener 1594); no other page's reading or join
    # changes.
    "6af81f37d2ee1eb6": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "4ceee1c5a4a060b9": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    # A numberedLists list that goes on from the one before (listener-3248), and startHidden's `pair` with the bars of a
    # ring page (listener-3201): both are read as a typed page is filed, or asked of a puzzle with that key, which no reader
    # or join writes. So no read or join changes. The keys named are those the results stand under.
    "47672399611101c2": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "3069535bcf338445": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    "6d63ff24019df554": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "0e6f1f7ef4edfaff": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    # Words lying somewhere down the columns (`columnWords`, listener-1192): asked only of a typed page whose preamble says so and of
    # a puzzle with the key, which only typed pages file, after a page is read and joined. So no read or join changes. The keys
    # named are those of master before the edits.
    "bd349ddec6713549": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "ea6d9ff563bbb458": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    # The `columnWords` form (listener-1192) and the diagram-number rule (listener-3323), put back after a commit took them
    # out by mistake: asked only of typed pages and of puzzles with those keys, after a page is read and joined. So no read
    # or join changes.
    "07b8634157ede297": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "f2421b4dd4986d5d": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    # A story's spelt count of its unclued lights and one count after two of its lights (listener-2085): asked only of a
    # typed page whose clues are running text, after a page is read and joined. So no read or join changes.
    "87e12fee03fa75bf": "2dc776f28fd62076",  # the readKey: laptop_ocr.read_key, warm_first
    "ba15b102c0f1690a": "5fb36882975454bf",  # file_gale_listener's join_key
    # Listener 3177 (a centred page's line may name two lights that hold half its answer each): no page read or joined
    # before has such a label
    "f43461af41b8e2ef": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "47accb050dd7e2ee": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    # letter_sums knows two more kinds, "order" and "code", which source_rows.number_clues passes by: asked only of a puzzle
    # with `sums`, which a typed page or a person files. So no read or join changes. The keys named are those of master.
    "f45cceb3f5c2c56e": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "ed084b3a093fe7b7": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    # enumeration.left_count keeps a line uncounted_clues.json quotes whole, asked for by puzzle and light only as a typed page
    # is built, filed or checked: no read or join names a puzzle to it. So none changes, and both stand where the last pin put them.
    "0dffb3db28323e44": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "eeca7d25079ac952": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    # Listener 3095: strips of several diagrams, and a one-triangle strip
    "7662c3700e61d6f6": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "13ea6f5cfeeb4303": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    # The names a card-sum page's running text has for its squares and their words (open_grid.text_cites, sum_faults): asked
    # only of a puzzle with `openGrid`, which only typed pages file. So no read or join changes.
    "b9be32a673394fb9": "2a1caf882793b6c2",  # the readKey: laptop_ocr.read_key, warm_first
    "5ae13064802707a4": "1748bd79f1c5ab2a",  # file_gale_listener's join_key
    # validate_shape_folds.misplaced_indicators passes "finale" set straight after a charade's last piece (_placed_last).
    # The rule reads a hint's wordplay tree, which no scanned page's reading has. So no read or join changes.
    "2343392703a17bff": "db9023ccac4f8dcf",  # the readKey: laptop_ocr.read_key, warm_first
    "d55c65eac47bfe70": "42e96874179f205f",  # file_gale_listener's join_key
    # A square that holds a term of an expression ("terms in x", Listener 822): asked only of a puzzle with `squaresHold`, which a
    # typed page or a person files, after a page is read and joined. So no read or join changes.
    "2e51cf7966a4b342": "db9023ccac4f8dcf",  # the readKey: laptop_ocr.read_key, warm_first
    "a55ce758e672a7ce": "42e96874179f205f",  # file_gale_listener's join_key
    # full_squares.USED_TWICE also reads the wording by halves (Listener 3761), which no other preamble held says, so no
    # read or join changes.
    "f272fdcb861063e6": "db9023ccac4f8dcf",  # the readKey: laptop_ocr.read_key, warm_first
    "77b3c4616bd02f74": "42e96874179f205f",  # file_gale_listener's join_key
    # open_grid walks no path for a `notEntered` line (Listener 2361), which only an openGrid has here, and
    # puzzle_integrity.NOT_ENTERED reads that page's words for it. So no read or join changes.
    "4bc722f9e4bfbf3b": "db9023ccac4f8dcf",  # the readKey: laptop_ocr.read_key, warm_first
    "d16033203de9b73c": "42e96874179f205f",  # file_gale_listener's join_key
    # The `morse` step (Listener 941): only a puzzle that files `inMorse` has it, which a person files after the page is read and
    # joined. So no read or join changes.
    "459a1b2b8ddffee8": "db9023ccac4f8dcf",  # the readKey: laptop_ocr.read_key, warm_first
    "5f014bd468effec3": "42e96874179f205f",  # file_gale_listener's join_key
    # The `turnedOver` step (Listener 2979): only a puzzle that files `turnedAlphabet` has it, which a person files after the page is
    # read and joined. So no read or join changes.
    "35282d750d7a699c": "db9023ccac4f8dcf",  # the readKey: laptop_ocr.read_key, warm_first
    "56e66c1588461055": "42e96874179f205f",  # file_gale_listener's join_key
    # The write gate lets a clue keep two printed counts, the light taking one, and a count printed before a pointer
    # to the preamble. Both forms were refused at the gate, and no kept read or join holds one, so none changes. The
    # keys named are those of master before the edit.
    "badbdb8da2e2d34d": "c254501a3c6b748f",  # the readKey: laptop_ocr.read_key, warm_first
    "0e8d183d0dbde2ff": "6e6ac20ba121f2b1",  # file_gale_listener's join_key
    # An either-or count may offer the same numbers parted two ways, "(5, 3 or 5-3)". The write gate refused it, so no
    # kept read or join holds one. The keys named are those of master before the edit.
    "8193cd6627bd26ce": "f16abbf8542fa032",  # the readKey: laptop_ocr.read_key, warm_first
    "aea8f974abc38250": "c006d0a86999e1be",  # file_gale_listener's join_key
    # a number after a quoted clue is not read as its count
    "acf3554ccd6bacdb": "248eb828dae8af65",  # the readKey: laptop_ocr.read_key, warm_first
    "b8db15cb1f0afadf": "2f5a73de47ff3055",  # file_gale_listener's join_key
    # "shaded": "unsure" is a value the filer and the checks know: no kept read or join holds one, so none comes out otherwise
    "0054647563c68854": "2c548e3eb0b512e1",  # the readKey: laptop_ocr.read_key, warm_first
    "c3bf5ae67518b8a6": "8c4f2e055b32cb60",  # file_gale_listener's join_key
    # solutions.visits is a key only a published answer of hand_answers has: no kept read or join holds one, so none comes out otherwise
    "e772e4bc4e2ebfaf": "002974fd0a3c6c02",  # the readKey: laptop_ocr.read_key, warm_first
    "278333a1b006c7ec": "7737bae4d4e98a9e",  # file_gale_listener's join_key
    # The `otherAnswer` grant (canberra-840213) is asked only of a puzzle holding that grant, filed by a person after its page is read and joined: no kept read or join comes out otherwise
    "67ecee8fe9027471": "98a1b5451cc9465f",  # the readKey: laptop_ocr.read_key, warm_first
    "4ab9247e8764d125": "da86a9495e3d01e8",  # file_gale_listener's join_key
    # The rule for a number printed one square off its light is gone. Listener 3323 alone used it, and its diagram lacks two bars
    # (diagram_bar_wrong.json), so no kept read or join came of it. The keys named are those of master before the edit.
    "4127ddd06232d667": "98a1b5451cc9465f",  # the readKey: laptop_ocr.read_key, warm_first
    "b52efd7704d914ed": "da86a9495e3d01e8",  # file_gale_listener's join_key
    # A `twoSteps` grant may quote a solutionNote's rule of entry (Listener 3769): asked only of a puzzle holding such a grant, which a
    # person files after its page is read and joined, so no kept read or join comes out otherwise
    "6db7df71eb79e9d0": "98a1b5451cc9465f",  # the readKey: laptop_ocr.read_key, warm_first
    "f77c068998c524d3": "da86a9495e3d01e8",  # file_gale_listener's join_key
    # The `feet` way of an openGrid (Listener 3320): asked only of a puzzle given that way, which a person gives after its page is read
    # and joined, so no kept read or join comes out otherwise
    "92ba1495397b8737": "98a1b5451cc9465f",  # the readKey: laptop_ocr.read_key, warm_first
    "93df2cd6e3b59ba0": "da86a9495e3d01e8",  # file_gale_listener's join_key
    # provenance.SOURCE_CARRIED gains "articleUnread", which only a Canberra article filed with no cached text carries, so a
    # rewrite keeps it. No read or join changes. The keys named are those of master before the edit.
    "33ba9d6269b59b8b": "79828ee3473bcb59",  # the readKey: laptop_ocr.read_key, warm_first
    "31ab074465abe67c": "1f8388077033fd94",  # file_gale_listener's join_key
    # provenance.SOURCE_CARRIED gains "readNote", which only a puzzle with a tools/data/typed_marks.tsv row carries, so a rewrite
    # keeps it. No read or join changes. The keys named are those of master before the edit.
    "fc7b0b83bc1e025b": "a2d651b89aacd638",  # the readKey: laptop_ocr.read_key, warm_first
    "225fb67c662b998f": "2c6c2bba07cdcac9",  # file_gale_listener's join_key
    # A lettered square's name may be Greek, underlined or carry a figure below, a loose list may be numbered in Roman, and
    # two readers' spacing of a sum is no difference: asked only of a typed page's .numbers and .loose lines, as it is filed.
    # No read or join changes. The keys named are those of master before the edit.
    # Its two keys stand, as those before the edit below: the names changed between are these.
    "c414f6a9df8fe71c": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "4f99a4983d3ed1fe": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # enumeration.ALTERNATIVE_COUNT takes a comma before the "or" and a note on the words. Its one way in, either_or_kept, asks
    # it only of a clue marked `pairedCount`, which only typed pages, Trove and blog pages are filed with; and no clue of the
    # Listener's kept readings prints such a count. The own names of an open grid's list and two numbers in one of its squares
    # (open_grid, groups.off_grid_count) are asked only of a puzzle with openGrid, a typed page. No read or join changes.
    "4e4b06fe13505e39": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "48c473f7294ee440": "a49103fcb0d52d51",  # file_gale_listener's join_key
    "29a23fa93294fd6b": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "fcca2b8e65d02872": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # ocr_clues.lone_printed takes a letter the clue dots or crosses ("dot more than one i"): asked, as before, only of a token
    # in `asPrinted` and of what two readers typed. No read of a scan or join changes.
    "bc201f8093406e39": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "174a541549aefd8b": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # openGrid's way `coordinates` (label_squares, through open_grid and apply_solution, listener-2086): asked only of a puzzle with
    # that key, which a typed page alone files, after its page is read. So no read or join changes. Reasoned, not measured on kept results.
    "da57f14801f74a68": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "a2ab635a6afc3f82": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # openGrid's `partSquares` on a page whose full squares hold a list (open_grid, listener-3634 and 3638): asked only of a puzzle with
    # that key, set by hand once its page is read. These keys also cover 36f5bd30ddb, which moved them with no pin: a count that prints
    # "6,-3" is taken, which was refused before. So no kept read or join changes. Reasoned, not measured on kept results.
    "2c11ec2bc7b70469": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "123139a691035ce1": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # openGrid's way `bends` (open_grid.bend_faults, listener-1430): asked only of a puzzle with that way, which a typed page alone files, after
    # its page is read. So no kept read or join changes. Reasoned, not measured on kept results.
    "901ebf51445c852c": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "54e91dd4ec380d9e": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # content_hash counts a looseClues puzzle's noAnswer lines: it compares filed puzzles, and no page is read or joined with it. These
    # keys also cover 19bd23ea0d4, which moved them with no pin (errata.ITALICS_FITTED, which matches no preamble of
    # tools/data/preambles.json). So no kept read or join changes.
    "9f0ff5ff05ced1b7": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "65f239d84edc0cf7": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # openGrid's ways `walk` (open_grid.walk_faults, listener-2614) and `cube` (cube_faults, listener-2165): asked only of a puzzle with that
    # way, which a typed page alone files, after its page is read. So no kept read or join changes. Reasoned, not measured on kept results.
    "e45da5250090315f": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "46d420ab0eceac94": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # openGrid's `twoFills` (open_grid, full_squares, Listener 1486): asked only of a puzzle that has the key, which no reading writes, so
    # no kept read or join changes. Reasoned, not measured on kept results.
    "55c536e2452e648c": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "57c53a3564422ecc": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # openGrid's way `rows` (open_grid.row_faults, listener-1604): asked only of a puzzle with that way, which a typed page alone files, after its
    # page is read. So no kept read or join changes. Reasoned, not measured on kept results.
    "1fbcd88d32943010": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "af62c952922ee9d5": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # openGrid's `apart` and the count of an entry that skips letters (open_grid, barred_lights.length_of, source_rows.SKIPPED_COUNTED,
    # Listener 4230): asked only of a page with that key or those preamble words, or whose bars are marked and a count is in words, after its page
    # is read. So no kept read or join changes. Reasoned, not measured on kept results.
    "cde88613e12d05de": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "c3f78a6eb75cc871": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # A numerical's figures above nine (highFigures, Listener 1547 and 4321): no puzzle on file had the key, so
    # no reading already made changes.
    "c4968c1d9ef73bf0": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "567f9e80a535d318": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # openGrid's `offset` and the full squares whose names several lines make (open_grid, Listener 3588): asked only of a puzzle with `partSquares`,
    # which no reading writes. So no kept read or join changes. Reasoned, not measured on kept results.
    "0da384b10400987e": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "759c92fa2f0c129e": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # Lines any of six ways on a board of hexagons (open_grid's `sixways`, typed_boards, Listener 3527): a way no puzzle had, and boards come
    # only from --boards. So no kept read or join changes. Reasoned, not measured on kept results.
    "00dc8499f4a6d06e": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "55b0471f9a5cf8ff": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # Two bishops who answer one clue each their own way (open_grid's `bishops`, puzzle_integrity, Listener 873): asked only of that way, which no
    # puzzle had and no reading writes. So no kept read or join changes. Reasoned, not measured on kept results.
    "608adbc49cecc999": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "f9ba1b4b1f4659c8": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # preamble_grants.two_step_faults counts the answers of clue lines too (Listener 3086) and asks no balance of letters of a chain
    # that both loses and gains (Listener 3017): asked only of a puzzle with a `twoSteps` grant, which a person files after its page is
    # read and joined, so no kept read or join comes out otherwise. The keys named are those of master before the edit.
    "41073168a258286e": "51954d5dd3abf6d5",  # the readKey: laptop_ocr.read_key, warm_first
    "15838c4266e52da3": "a49103fcb0d52d51",  # file_gale_listener's join_key
    # "See heading" is a pointer at the preamble (preamble_grants.POINTER, telegraph-16914): asked as hints are checked and filed,
    # and by source_rows.duplicated_clues, which no longer refuses a page printing it on two lights. Refused numbers are not
    # rejoined by themselves. The keys named are those the results stand under.
    "55e908b8442362fa": "e2ea77ff7b60150d",  # the readKey: laptop_ocr.read_key, warm_first
    "db28e01ddfb319ef": "8b2375b8c300641a",  # file_gale_listener's join_key
    # puzzle_integrity.check_rewrite counts a light laid from its other end, no square changed, as an answer kept
    # (turned_in_place, Listener 1037): asked only as a held puzzle is rewritten that way, which no reading does. So no kept
    # read or join changes. The keys named are those the results stand under.
    "69c500a5eb3b15cc": "e2ea77ff7b60150d",  # the readKey: laptop_ocr.read_key, warm_first
    "a2aeb0c244819303": "8b2375b8c300641a",  # file_gale_listener's join_key
    # Master moved under that edit before it landed, so the two keys above are not the ones it made: these are, pinned to
    # what laptop_ocr.read_key and join_key answered on the commit before it.
    "9fe468dbcdfc6ac5": "84bf0504df22f05b",  # the readKey: laptop_ocr.read_key, warm_first
    "c2fbbe14f5a7deaa": "a0d1f757c0daea63",  # file_gale_listener's join_key
    # ocr_clues.strays and bled let stand a doubled word and "solution to puzzle" in a clue seen printed
    # (source_rows.seen_print). No PRINTED_LETTERS row held either before the edit (every row run through strays and
    # PAGE_TEXT), so no kept read changes.
    "3f31a21736205375": "e7b6b0b09aecc584",  # the readKey: laptop_ocr.read_key, warm_first
    # Forms of five Listeners a solve withdrew (1612, 1832, 3146, 3498, 3571): each acts only on a page that has the
    # sentence or the lines it reads. Keys named are those of master before the edit.
    "621fae3155775921": "e7b6b0b09aecc584",  # the readKey: laptop_ocr.read_key, warm_first
    "7fda6d18b4e4e670": "e392ad1e81e492b6",  # file_gale_listener's join_key
    # downloads.NATION_SCANS and BLOG_PREFETCH read through page_folder: which copy of a file is opened on a machine that
    # keeps those folders itself, never what is in it. Reasoned: with no page_folders every path is what it was. The
    # join_key does not move.
    "266ac67f189d336c": "e7b6b0b09aecc584",  # the readKey: laptop_ocr.read_key, warm_first
    # dashes.normalise reaches a number puzzle's loose clues and closed-up minus, and enumeration.rewrite_entry keeps a
    # listed mark in asPrinted. Both act as a puzzle is written, which every write does again, and change no word read off a
    # page; no kept read or join changes. Reasoned, not measured on kept results.
    "44c8f50bea6642e6": "a058c00078e4fd4e",  # the readKey: laptop_ocr.read_key, warm_first
    "d544a6a131f5cf45": "5ff3a4f462d883e4",  # file_gale_listener's join_key
    # downloads.local_copy and read_bytes read a page its page_folders folder lacks singly off the media disk, and the
    # archive and Gale folders resolve through page_folder. Reasoned: a held page is the same bytes from the same file,
    # and with no page_folders entry every path is what it was.
    "29625a7efc206935": "a885221d5d88e2e5",  # the readKey
    "bc9b4c0273dc5a9c": "1ab038cccf800552",  # scan_anywhere
    "baaf0f945a6c4b85": "6681e5cad55f6314",  # the Gale Listener join_key
    # ocr_clues.strays sees a word doubled after an em dash ("going\u2014wubba wubba"), with the same pair floor and the
    # same pass for a clue seen printed. Only a clue of that shape is judged otherwise. Reasoned, not measured on kept results.
    "159b66d18eadee17": "332f1f6d3444a10e",  # the readKey: laptop_ocr.read_key, warm_first
    "71ef7fc22f19354b": "5462f5d6d833fc3a",  # file_gale_listener's join_key
    # ADDS_BARS reads "put in ... as well as the (180 degree) rotationally symmetrical bars" (Listener 3304): asked only of a
    # puzzle with `barsToAdd` or an open grid, which only typed pages file. So no read or join changes. The keys named are those the results stand under.
    "aefb547c6449c0a8": "f981656b5c274eba",  # the readKey: laptop_ocr.read_key, warm_first
    "75a7e845c2f80709": "aef6d65f92e3f11c",  # file_gale_listener's join_key
    # unnumbered_puzzle files a page whose preamble names its only placed clues (Listeners 1521, 1563) as `numberedAlone`,
    # with `halvedLights`, which unclaimed_sizes counts as two lines each. Both keys are new and need that sentence, which
    # no scan read or join holds. Reasoned, not measured on kept results.
    # unnumbered_puzzle files a page whose preamble names its only placed clues (Listeners 1521, 1563) as `numberedAlone`,
    # with `halvedLights`, which unclaimed_sizes counts as two lines each. Both keys are new and need that sentence, which
    # no scan read or join holds. Reasoned, not measured on kept results.
    "7907075ba70076c0": "f981656b5c274eba",  # the readKey: laptop_ocr.read_key, warm_first
    "a2b62a6363af4e82": "aef6d65f92e3f11c",  # file_gale_listener's join_key
    # A rung ladder (unclued_counts.RUNG_LADDER): loose_misfit, loose_faults and idle_twos act another way only on a
    # preamble that tells one, which only a typed Listener page prints. So no kept read or join changes. Reasoned, not
    # measured on kept results. The keys named are those of master before the edit.
    "91716f71dfed80d9": "8168dee22a89dede",  # the readKey: laptop_ocr.read_key, warm_first
    "3e943ba3ec249017": "de2f0e299553957f",  # file_gale_listener's join_key
    # The same ladder, told two more ways (unclued_counts.ladder_of, Listeners 885 and 2212): again only typed Listener
    # pages print either. So no kept read or join changes. Reasoned, not measured on kept results. The keys named are those
    # of master before the edit.
    "5289ec46bec7cbc6": "458d5193b73ecf97",  # the readKey: laptop_ocr.read_key, warm_first
    "eda8c236cf27b9cb": "6fa907fc1f7b8fb7",  # file_gale_listener's join_key
    # dashes._TAKES_AWAY leaves a dash only for a/A/I or a digit a word follows, and blank_rows words one refusal by `barred`.
    # The first acts as a puzzle is written, which every write does again; the second changes a reason, no puzzle. Reasoned,
    # not measured on kept results. The keys stood as are those computed on master before the edit, themselves unpinned.
    "4f1a1e6996e32882": "b2dbcbfd363a0f77",  # the readKey: laptop_ocr.read_key, warm_first
    "e2ba3e05c7746999": "3e1070521de4c2fb",  # file_gale_listener's join_key
    # dashes._TAKES_AWAY looks for the article before the letter it takes, not after it, so the exemption above holds at all
    # ("Square \u2014 a multiple of D"). It acts as a puzzle is written, which every write does again. Reasoned, not measured on
    # kept results. The keys stood as are those computed on master before the edit, themselves unpinned.
    "7e109bf750e80e17": "6145bbba77f27eac",  # the readKey: laptop_ocr.read_key, warm_first
    "0de78b907bafe2b0": "4822eb505cc704b6",  # file_gale_listener's join_key
    # The preamble says by itself that squares are blacked out (source_rows.blocks_stated, open_grid.UNUSED and
    # HALF_TURN): asked only of an openGrid page, which only typed pages file, so no read or join changes. Reasoned, not
    # measured on kept results. The keys named are those the results stand under.
    "17368cc63e4f95d2": "6145bbba77f27eac",  # the readKey: laptop_ocr.read_key, warm_first
    "51fb8ddf4b97333d": "4822eb505cc704b6",  # file_gale_listener's join_key
    # A stored reading of a preamble gains what the code has since learnt to read (preamble_grants.behind): asked only of
    # a puzzle with preambleGrants, which no scan read or join holds, so none changes. Reasoned, not measured on kept
    # results. The keys named are those the results stand under.
    "ebe981e2bbdaaf7c": "6145bbba77f27eac",  # the readKey: laptop_ocr.read_key, warm_first
    "b2e0fc716306d73e": "4822eb505cc704b6",  # file_gale_listener's join_key
    # source_rows.NUMBER_WORDS gains "rev" ("= P (rev)²", Listener 1642): number_clues marks a Listener of sums numeric as
    # it is written, which every write does again, so no kept read or join changes. Reasoned, not measured on kept results.
    # The keys named are those the results stand under.
    "11663440d14f9073": "6145bbba77f27eac",  # the readKey: laptop_ocr.read_key, warm_first
    "76c40ace9d6f6dcc": "4822eb505cc704b6",  # file_gale_listener's join_key
    # paired_squares reads four Listener preambles' rules for full squares, and a fill of bare figures marks a numerical:
    # neither is part of what these readers ask or keep. Reasoned, not measured on kept results. The keys named are those
    # the results stand under.
    "66bb7a4afddaeb6b": "98395c743562dfd6",  # the readKey: laptop_ocr.read_key, warm_first
    "05f5443a6292ace2": "dc1ad6bb114312df",  # file_gale_listener's join_key
    # A Listener whose every clue is in Greek letters alone has the alphabet filed (alphabet_clued): no page these readers
    # hold has such clues, and what they ask or keep of any other is as it was. Reasoned, not measured on kept results.
    # The keys named are those the results stand under.
    "b0c94777970f02de": "98395c743562dfd6",  # the readKey: laptop_ocr.read_key, warm_first
    "0fbb2ffb145b0e25": "dc1ad6bb114312df",  # file_gale_listener's join_key
    # open_grid reads a line's answer as two crossing lights on a page whose preamble says so (Listener 2778): a check of
    # a solved page, no part of what these readers ask or keep. Reasoned, not measured on kept results. The keys named are
    # those the results stand under.
    "fd2167eac1969e30": "98395c743562dfd6",  # the readKey: laptop_ocr.read_key, warm_first
    "8418f278a36e082a": "dc1ad6bb114312df",  # file_gale_listener's join_key
    # The crossword beside the page told from ours, the down lights of second answers and the count of one word of two
    # (Listener 3746): the filer's reading of typed pages, no scan key's.
    "585ce1169acec99d": "98395c743562dfd6",  # the readKey: laptop_ocr.read_key, warm_first
    "5bf65ae76b1c810c": "dc1ad6bb114312df",  # file_gale_listener's join_key
    # Two words of one clue, each with its count, kept on the words where the page's own rule makes its light of them, and
    # the lights one way that form a text (Listener 1210): a form only a clue the typed-page filer marks has, no scan's.
    "75ae5836c041cf5c": "dd3267d0ad15d4f3",  # the readKey: laptop_ocr.read_key, warm_first
    "d13f8d63fa03cd41": "d70555c8bb528fdb",  # file_gale_listener's join_key
    # Signs and several numbers in a square of an open grid, and a cited page's small row letters (Listeners 1049, 2407,
    # 1586): only the typed-page filer asks; no scan's. Reasoned, not measured on kept results. The keys named are those
    # the results stand under.
    "36225ed02294bd4d": "98395c743562dfd6",  # the readKey: laptop_ocr.read_key, warm_first
    "0751c83e59d8ce03": "dc1ad6bb114312df",  # file_gale_listener's join_key
    # The quotation quiz mark (quotations: true) in puzzle_io, puzzle_integrity and the index: no reading of a page changes.
    "f92ade0e52293170": "6a06546dcb656d52",  # the readKey: laptop_ocr.read_key, warm_first
    "c69561e9f0fd651c": "f44cef662d82fe8f",  # file_gale_listener's join_key
    # Words whose letters go round their number in any order, and words about boxes of a grid with no number (Listeners 3487,
    # 3642): only the typed-page filer asks; no scan's. Reasoned, not measured on kept results. The keys named are master's before it.
    "31b24894eae913a7": "8fd7641b87b61fb5",  # the readKey: laptop_ocr.read_key, warm_first
    "a5ddbeaec09eec92": "8f0fccbe76051e87",  # file_gale_listener's join_key
    # Answers that drift below a printed line, and starred ones clumped in a hexagon (Listeners 3418, 3527), and master's edits
    # since the last pin (a ladder's tagged rungs, letters in any order round a number, the quotation quiz): each needs its own
    # page's words or key, which no scan's page has. Reasoned, not measured on kept results. The keys named are those the results stand under.
    "c85468b334a80736": "98395c743562dfd6",  # the readKey: laptop_ocr.read_key, warm_first
    "425e3a1642a1a8cd": "dc1ad6bb114312df",  # file_gale_listener's join_key
    # Lines that name some of a page's lights, beside verses whose blanks are its unclued ones (Listener 3496): only the typed-
    # page filer asks; no scan's. Reasoned, not measured on kept results. The keys named are those master answers before it.
    "dfafbea8e981e0db": "98395c743562dfd6",  # the readKey: laptop_ocr.read_key, warm_first
    "ce0f7a8ae9f0c7ba": "dc1ad6bb114312df",  # file_gale_listener's join_key
    # A bracketed number that counts a letter's uses stays on its clue's words (letter_uses): read only of a typed page
    # whose preamble says so, which no scan's reading is.
    "5f6dc2cf6a2e3f4b": "10934f293394e477",  # the readKey: laptop_ocr.read_key, warm_first
    "dd2dcb20a4d88f35": "6a782a1b2cb42bb1",  # file_gale_listener's join_key
    # The note printed after a clue's count (clue.countNote, count_notes): no clue of the scanned papers' results holds the
    # field, and a clue without it is read, joined and checked as before.
    "f581a10491baec55": "10934f293394e477",  # the readKey: laptop_ocr.read_key, warm_first
    "c60b4970f7e426c9": "6a782a1b2cb42bb1",  # file_gale_listener's join_key
    # A ladder told backwards, and the notes under one (unclued_counts.RUNG_BACK, RUNG_NOTES, Listener 252): loose_misfit and
    # ladder_lines act another way only on a typed Listener page whose preamble tells a ladder.
    "58e4218f63265815": "10934f293394e477",  # the readKey: laptop_ocr.read_key, warm_first
    "7d2f09c03486c435": "6a782a1b2cb42bb1",  # file_gale_listener's join_key
    # Word squares whose corners overlap (word_squares) and half-column clues (half_columns): read only of a page whose
    # preamble says so
    "064bcb8e5de8ff41": "10934f293394e477",  # the readKey: laptop_ocr.read_key, warm_first
    "6d7720658d4e16dd": "6a782a1b2cb42bb1",  # file_gale_listener's join_key
    # The magic square beside a numerical's grid (magic_square), and the squares seen boxed in told to a typed lettered page
    # (lettered_pages.form): the first needs its preamble's own words, the second a typed page, and no scan's page has either.
    "f2f211b6a8617fc9": "10934f293394e477",  # the readKey: laptop_ocr.read_key, warm_first
    "f5e2dd24caa36bd2": "6a782a1b2cb42bb1",  # file_gale_listener's join_key
    # Spirals, a ring cut by one black square, boards whose edges meet (seam) and nets with loose clues: asked only of a
    # typed page whose grid reading has those keys, which no scan's has. Reasoned, not measured on kept results.
    "4ca5b6510c2d871b": "10934f293394e477",  # the readKey: laptop_ocr.read_key, warm_first
    "88b239ada5a340cc": "6a782a1b2cb42bb1",  # file_gale_listener's join_key
    # Listener 4114: a page whose clue lines are sums of lights named by letter and length is filed by a rule of its own,
    # and only such a page's light may cross nothing. It reads no other page another way.
    "65b4aabccd642d66": "10934f293394e477",  # the readKey: laptop_ocr.read_key, warm_first
    "93a2c113e8c2b05d": "6a782a1b2cb42bb1",  # file_gale_listener's join_key
    # Sums on lettered lights (lettered_sums), radials that read in and out by turns, a whole radius over nested rings as a
    # straight run, and solutions.workedOut: each needs its own page's preamble, a round board's rings or the key, which no
    # scan's page has. Reasoned, not measured on kept results.
    "47424d2181cc2d64": "10934f293394e477",  # the readKey: laptop_ocr.read_key, warm_first
    "1f0dc620a8cd739c": "6a782a1b2cb42bb1",  # file_gale_listener's join_key
    # A page whose openGrid is a bare true is asked nothing about drift (open_grid.unclued_said): it raised before, and no
    # scan's page has openGrid.
    "cf8ff8befdeff101": "10934f293394e477",  # the readKey: laptop_ocr.read_key, warm_first
    "fc89f6f7f972cdd7": "6a782a1b2cb42bb1",  # file_gale_listener's join_key
    # Pages of one figure (figure_pages), a light whose start the page draws (startHidden `told`) and one aslant between its two
    # numbers (tiles.between_numbers): asked only of a typed page with those keys. And errata keeps a preamble's "as to how the ...
    # has been modified", which Listener 1602 prints. So no read or join of a scan's page changes but for those words.
    # Reasoned, not measured on kept results. The keys named are those of master before the edit.
    "3c4408e0e03adbc4": "09c9a233b61c8756",  # the readKey: laptop_ocr.read_key, warm_first
    "90c685389f9e28e3": "223d20d32ff3a77d",  # file_gale_listener's join_key
    # A Listener whose title has the word Greek among others and whose preamble prints two Greek words has its alphabet
    # (source_rows.alphabet_titled): asked as a file is written or checked, of Listener 664's page alone. No scan read or join changes.
    "9445f98bcd8a50a5": "09c9a233b61c8756",  # the readKey: laptop_ocr.read_key, warm_first
    "526e9016ce9bc052": "223d20d32ff3a77d",  # file_gale_listener's join_key
    # A puzzle's row in blind_misses.json is put back when the write it was graded for is refused (puzzle_write.ungrade): what
    # is noted of a solve, asked of no page's reading or join. Reasoned, not measured on kept results.
    "6d552a73bcb30a92": "09c9a233b61c8756",  # the readKey: laptop_ocr.read_key, warm_first
    "6b14778bb8eed4d4": "223d20d32ff3a77d",  # file_gale_listener's join_key
    # A ring page whose preamble says an equal number of its answers go each way (startHidden `equalWays`, ring_lights, typed_boards):
    # asked only of such a typed page. The key named takes in open_grid's `northing`, of cited pages alone. No scan read or join changes.
    "148f2713d3140cc3": "09c9a233b61c8756",  # the readKey: laptop_ocr.read_key, warm_first
    "7bd24b9ea694166e": "223d20d32ff3a77d",  # file_gale_listener's join_key
    # A page whose clues name the squares of their first and last figures alone (openGrid `firstLast`), and a preamble that says "the
    # answers are numbers of from one to five digits" (source_rows.NUMBERS_STATED): asked of Listener 1049's page alone. No scan read or join changes.
    "e61ae879af49109b": "09c9a233b61c8756",  # the readKey: laptop_ocr.read_key, warm_first
    "41e0fe62bc274035": "223d20d32ff3a77d",  # file_gale_listener's join_key
    # provenance keeps and checks solutions.notes, the words printed beside a solution: a new key, which no scan read or join writes.
    "d048f99af2d0cdb1": "09c9a233b61c8756",  # the readKey: laptop_ocr.read_key, warm_first
    "78c678622ae191c7": "223d20d32ff3a77d",  # file_gale_listener's join_key
    # An answer in the page's own grid needs no workedOut mark, and a narrowing radius is named at its rim: both judge a filed key or board, and no scan's read or join changes.
    "b885d6ddd639cf9e": "74ef668daee939d5",  # the readKey: laptop_ocr.read_key, warm_first
    "5ceccd7727c43efa": "3dc12571dc3ff8dc",  # file_gale_listener's join_key
    # unclued_counts counts the two side columns a preamble leaves unclued (Listener 3361), and file_typed_pages keeps the signs
    # printed in a diagram whose bars are the solvers (3654): only typed pages with those words or rows come there;
    # loose_uncounted asks what it asked before of every other page. Reasoned, not measured.
    "42c558803b84c208": "74ef668daee939d5",  # the readKey: laptop_ocr.read_key, warm_first
    "54327d1f89876ca9": "3dc12571dc3ff8dc",  # file_gale_listener's join_key
    # An `either` page may say its answers read inwards from the edges (`inwards`): a new word of an open row, no page read
    # before says it.
    "48c879d491919d08": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "3394e8baf78c3bbd": "60ee618e91e476d7",  # file_gale_listener's join_key
    # A word ladder's rungs off the grid are held by their neighbours, and a clue line follows its light (hand_answers, Listener 664):
    # asked as a printed solution is filed. No scan read or join changes.
    "e07dc79811de343c": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "4a177f1009981058": "60ee618e91e476d7",  # file_gale_listener's join_key
    # letter_uses holds the words of a page whose clues each give one letter to a square (Listener 1308): asked only of a filed page whose
    # preamble says so, once every word is known, which no scan's reading is. Reasoned, not measured.
    "bc4e22ec550ccaf5": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "91726e6e75302b3e": "60ee618e91e476d7",  # file_gale_listener's join_key
    # openGrid's way `cube` on a page worded as Listener 2316: asked only of a puzzle with that way, which a typed page
    # alone files, after its page is read. So no kept read or join changes. Reasoned, not measured on kept results.
    "632b05b532e4351c": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "9f19d0ba0aaeebfb": "60ee618e91e476d7",  # file_gale_listener's join_key
    # A grade's rows of source_answer_wrong go back with its blind_misses row when the write it was made for is refused
    # (puzzle_write._lay_typos): what is noted of a solve, asked of no page's reading or join. Reasoned, not measured.
    "a91ea7e4318ed7d3": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "41ce51a40bf64716": "60ee618e91e476d7",  # file_gale_listener's join_key
    # openGrid's way folds (open_grid.fold_faults, Listener 3124) and the filer's reading of such a list: asked only of a
    # puzzle with that way, which a typed page alone files, after its page is read. So no kept read or join changes.
    # Reasoned, not measured on kept results.
    "c4e8ad8c3c6827df": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "0f2cb9d1ba4f8b0a": "60ee618e91e476d7",  # file_gale_listener's join_key
    # openGrid's way `batches` and squares that hold "1 to 36" (Listener 1219): asked only of an open grid whose preamble says
    # a magic square with its clues in batches, a row each. No scan read or join changes. Reasoned, not measured on kept results.
    "cf583e4da7afe3de": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "3cb91b6c2639d0db": "60ee618e91e476d7",  # file_gale_listener's join_key
    # A line's `spare` and groups_said judge a typed page whose row says `paragraphs` (Listener 3995), and a round board has no
    # square where `blank` says so: no scanned page has a round board or such lines. Reasoned, not measured.
    "f9255179817ce4ec": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "06d6b7ac9b8542d8": "60ee618e91e476d7",  # file_gale_listener's join_key
    # A square the page prints with several letters in it (Independent 6,809's OF): the count of a light through it, asked only of a
    # puzzle with both `printed` and `fullSquares`, which no scan read or join lays. Reasoned, not measured on kept results.
    "6135ff461bcdb333": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "28df7d92a1dfa714": "60ee618e91e476d7",  # file_gale_listener's join_key
    # The `labelled` form of an open grid (Listener 2100, names entered as index marks): asked only of a preamble that says the puzzle
    # explains in what form its names are inserted, when the puzzle is written. No scan read or join changes. Reasoned, not measured on kept results.
    "820c824465040710": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "f18dbba2111f7bb5": "60ee618e91e476d7",  # file_gale_listener's join_key
    # Jumping lights (jumping_lights, frameBars): a form of its own for one page (Listener 2266); no other page reads or
    # files otherwise.
    "db6ce846929bde37": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "79d878680176dd81": "60ee618e91e476d7",  # file_gale_listener's join_key
    # Squares that hold whole numbers and halves, and the sums on them (Listener 2023): asked only of an open grid whose preamble
    # says a magic square with two letters to each square. No scan read or join changes. Reasoned, not measured on kept results.
    "874ece8abf302f2d": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "fa34e09f49beda24": "60ee618e91e476d7",  # file_gale_listener's join_key
    # Lights that run back and up from their numbers (back_lights, Listener 1914): asked only of a typed page whose preamble has
    # those words. Reasoned, not measured on kept results.
    "0d747f0718e1f9d6": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "ca5dbe5ab5ec9b90": "60ee618e91e476d7",  # file_gale_listener's join_key
    # A sign only the printed solution shows (unannounced_signs, Listener 2849), and the sign of Leo among those a square may
    # hold: asked only of a puzzle with the mark put on it by hand, or with `symbols`. No scan read or join changes. Reasoned, not
    # measured on kept results.
    "eea09d74306bf7c4": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "2f9a3eb98aacf14e": "60ee618e91e476d7",  # file_gale_listener's join_key
    # Words round the shaded squares of a cube's net (ring_lights.ROUND_SHADED, Listener 1405): asked only of a typed page whose
    # preamble has those words, and the check for an empty row reads a light's own squares. Reasoned, not measured on kept results.
    "01628c4050a8cc1b": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "cd35f65d0ef9e19b": "60ee618e91e476d7",  # file_gale_listener's join_key
    # A puzzle of loose clue lines whose preamble says each clue is two, one answer at its across number and one as an intersecting down
    # (Listener 3746): only the typed-page filer makes one, and no scan read or join does. Reasoned, not measured on kept results.
    "a969bcc9a814237c": "b22c4cc87b63d312",  # the readKey: laptop_ocr.read_key, warm_first
    "27a54613cd35dbca": "60ee618e91e476d7",  # file_gale_listener's join_key
    # Head lights typed among the loose lines (head_letters.placed), and a letter printed in an annex's square (annex): asked
    # only of a page whose preamble says headLetters or that has an <id>.annex, which only typed pages file. So no read or join
    # changes.
    "fd1ac8cc4b6890db": "ee3be92dd251424c",  # the readKey: laptop_ocr.read_key, warm_first
    "13d0fc6cd2624f97": "fa190ad2988ed38d",  # file_gale_listener's join_key
    # listener-1068, -1119 and -1171, 2027-01-01: letter_sums knows one more wording of the total of a light's letters, and a
    # clue that is a number with a full stop. It is asked only of a puzzle with `sums`, which a person files. So no read or join changes.
    # listener-3487 and -1308: a missing letter of a numbered alphabet names no device of the clues, and a quotation quiz may show one
    # gap as dots. Neither is asked of a page being read or joined.
    "657d0f6753e879c0": "ee3be92dd251424c",  # the readKey: laptop_ocr.read_key, warm_first
    "26b4e879114eb73d": "fa190ad2988ed38d",  # file_gale_listener's join_key
    # listener-2892 and -4269, 2027-01-01: the checks of an alteration take one more value of `builds`, which a person files, and the
    # mends of a hint reach the lines of no light. Neither is asked of a page being read or joined.
    "844d1ba652dd5312": "ee6c8e22f6924598",  # the readKey: laptop_ocr.read_key, warm_first
    "d7c279aa6c9f774b": "b0a92e553130a531",  # file_gale_listener's join_key
    # A run over a cube's net goes on at a corner of the cube (open_grid.fold_run, Listener 3124): asked only of a page of the way
    # `folds`, which a person files. So no read or join changes.
    "451548c080c8304d": "ee6c8e22f6924598",  # the readKey: laptop_ocr.read_key, warm_first
    "e960ef9ecd27e965": "b0a92e553130a531",  # file_gale_listener's join_key
    # Lights along a closed knight's tour (knight_tours), the label of a clue at its light's centre and a quotation in the numbered
    # squares (ring_lights): asked only of a page whose preamble has those words. Reasoned, not measured on kept results.
    "dd8fd795ac055dc6": "ee6c8e22f6924598",  # the readKey: laptop_ocr.read_key, warm_first
    "3eda1f5edadb37c5": "b0a92e553130a531",  # file_gale_listener's join_key
    # The surface of a ball as a board (football, Listener 3617), and a hidden start with more than one answer round one light
    # (`startHidden.words`): asked only of a typed page whose row names the figure. So no read or join changes.
    "d68d7c0352b03770": "ee6c8e22f6924598",  # the readKey: laptop_ocr.read_key, warm_first
    "3330f779ef9e3bc7": "b0a92e553130a531",  # file_gale_listener's join_key
    # Lights clued in a passage (passage_lights, Listener 1485): asked only of a typed page whose preamble has those words. No
    # scan read or join changes. Reasoned, not measured on kept results.
    "e818b56b7fa7b53b": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "9671b09ea95b7af9": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # Loose answers that go "some into one space and some into two" (unclued_counts.ONE_OR_TWO, ftcryptic-6655): asked only of a
    # preamble with those words on a page of loose lines, which only the typed-page filer makes. Reasoned, not measured on kept results.
    "63a3cd2b80d1a6d3": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "214cdd703a44e27c": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # Clashes that name their square's column and row (preamble_grants.COORDINATES) and an answer at another word's heart (this_clue):
    # asked only of a preamble with those words, or of a solve's fill. Reasoned, not measured on kept results.
    "0ebf0962c840b9c2": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "69b7da6d1ec781d8": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # A daily page of a blank diagram (daily_open, and the words ADDS_BLOCKS and HALF_TURN take, ftcryptic-8340), and a story that
    # cites the numbers of a diagram (barred_lights.marked_faults, full_squares, Listener 1790): asked only of a typed page or a
    # preamble with those words. No scan read or join changes. Reasoned, not measured on kept results.
    "31216f703cc8acc4": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "c0fbfd1fa91da345": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # A globe in two round maps as a board (the net `globe`, Listener 1444), its form and the refusal of a page that says no globe: only a
    # puzzle with that net or a row with that key meets them, so no page read or filed before is read another way.
    "1ec456e21b84b70a": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "829f88834cf9ab3f": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # The shaded areas of a drawn board read clockwise round it (tiles.shaded_round, Listener 2766): asked only of a puzzle on a `tiles`
    # board whose preamble has those words, in a check of the filed puzzle. Reasoned, not measured on kept results.
    "0045961ddd0949aa": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "e85bf9d537e16205": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # A light of one square on the folded net is left out of the crossing proof, as its clue names its square (open_grid.fold_faults, Listener
    # 3124): asked only of a solved `folds` page. Reasoned, not measured on kept results.
    "c6a86f203d1a22de": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "510fe8dbabf737ef": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # The `kings` form of an open grid (Listener 3279), and the typed grid of such a page kept bars and all: asked only of a page
    # whose row of listener_open_eye says `kings`, which no filed page has.
    "399f5f8288b5b605": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "ad05cd9412e54944": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # ring_lights lays and holds a light whose start and way the page draws, and one a thick side keeps from closing
    # (startHidden `told`, `open`): asked only of a puzzle with startHidden, which only typed pages file. So no read or join
    # changes. The keys named are those the results stand under.
    "78732eef3998b150": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "99d6282e0107b519": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # Clue lines that are triads of the lights' numbers (root_triads) are held on a page whose preamble says so, which no filed
    # page's does, and a preamble that calls the lights' letters numbers files numeric: no scan is read or joined otherwise.
    "926e48ad94175b79": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "cbe53fdc70d079c9": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # Words that step about an open grid by the increments printed at its edges (open_grid.steps_by_edges, Listener 1929), and rings of a
    # page with no numbers counted by where they stand unsolved (ring_lights.stands, Listener 3642): asked only of a typed page whose
    # preamble has those words, or that is both `startHidden` and `noNumbers`. Reasoned, not measured on kept results.
    "469424b61d4bcbb8": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "afa3526c0b5a3716": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # One whole side of a drawn board as an unclued light (tiles.side_line, Listener 3186): asked only of a puzzle on a tiles board
    # whose preamble speaks of its perimeter lines, in a check of the filed puzzle. Reasoned, not measured on kept results.
    "7f573466aeda8969": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "357b3362f5c1a542": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # Two clues at one number whose answers make one entry, and down answers that are moved (openGrid `pairs`, `moved`, Listener 4317): asked
    # only of a page whose row of listener_open_eye says so, which no filed page has. Reasoned, not measured on kept results.
    "bc5e6fcfa474a891": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "5661ea0e21237b1b": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # a headed list's answers are held to go end to end round its circles; no scan reads that rule
    "06a58af7f179e293": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "00bc99524310bf11": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # two answers of a line are held to read apart in order of number; no scan reads that rule
    "0d42ad50ab204fc6": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "d35f840c953031b6": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # a loose line's count may be of its across light, by words only this preamble has; no kept read has them
    "f395da98c290db00": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "90473af74ae84f59": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # A hand of bridge alters its answers (bridge_tricks): asked only of a looseClues puzzle whose preamble says so, Listener 3185
    # alone.
    "fd800e78dc28057c": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "762f77a0a72aac8d": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # The one new row is of listener-1405.
    "a2579c0789a20987": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "a74cbaa3276d88e2": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # Several ciphers in one clueCode (clue_reads.ciphers): asked only of a clueCode that is a list, which no filed puzzle has yet.
    "7d11bb43499da970": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "53b4915c97e4fc88": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # chess_game.faults holds the lights of a puzzle that says chessGame or whose preamble says its clues are a game's men (Listener 3486), and
    # boilerplate.scraps takes three or more chess moves in a row for no clue lines. No other kept page is known to print a game.
    # Reasoned, not measured on kept results.
    "7ad937cf9309710d": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "4efbe598b2e2a6be": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # A clue held to a consecutive letter mixture where the preamble promises one (definitions.consecutive_mixture_fault, Listener
    # 3361), and the place of an edge label beside the holes of a grid: both are checks of a filed puzzle, and only typed pages have
    # edge labels. Reasoned, not measured on kept results.
    "9274b12411f44f34": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "d4d53b3d538947fc": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # bridge_tricks.ADDED: a hand of bridge whose answers gain their cards' letters (Listener 3376), on loose clue lines under that
    # page's own sentence, which no other kept page has. Also nets.ICOSAHEDRON and a grid spec's `icosahedron` (Listener 2443), new
    # words read only there, landed before this without a pin. Reasoned, not measured on kept results.
    "363850982cbbcffb": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "e0a8d9f72a9aff12": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # football._word_faults: what is asked of a ball's lights once they are solved (Listener 3617); every solved light of a ball was
    # refused before, and an unsolved one reads as it did. No kept read or join changes. Reasoned, not measured.
    "4164a2b9840ab018": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "5b4645421660fe34": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # ring_lights gained the edge of a hexagon board and the check that a quotation the preamble puts round it is held; only a hexagon
    # board whose preamble has those words (Listener 3050) reads any different, and no scan does.
    "c98bbbf1b3a7cc7b": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "efac9df6cd1b5d64": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # Three counts of loose clue lines (unclued_counts.headed_sizes, one_change, beside_perimeter): asked only of a typed page
    # whose clues have no numbers, never of a scan.
    "810066201028ea96": "8f6697c3e48c19ff",  # the readKey: laptop_ocr.read_key, warm_first
    "1fbdf7abf8ffdf8a": "e5856e5e5eb60375",  # file_gale_listener's join_key
    # Listener 3628 joined rings is a new form, tried before the layout
    "3c60679fb25771ca": "55c48ec7c0fffcc9",  # the readKey: laptop_ocr.read_key, warm_first
    "635f898f13a3d0b7": "9c64a043ecd0ef5d",  # file_gale_listener's join_key
    # A number puzzle is never annotated and is complete without hints (puzzle_io.number_puzzle, puzzle_is_annotated,
    # hints_complete, index_build): what the site says of a puzzle, no reading of a page. Reasoned, not measured on kept results.
    "3da3911c13971aeb": "6cee5f9eae3e77b1",  # the readKey: laptop_ocr.read_key, warm_first
    "4391ae2ed82e9086": "3dcbb18a717d2520",  # file_gale_listener's join_key
    # only reads pages whose preamble names a function or lights by their end letters
    "9d2a0a6224f54855": "2bf7a348bf25580e",  # the readKey: laptop_ocr.read_key, warm_first
    "390a3664a8c4bd12": "4e0dffff793807eb",  # file_gale_listener's join_key
    # italics laid on a page typed as lists, and a printed line with words after its blank: no scan is read otherwise
    "4be5247900120234": "62d3c9a3fa8f2047",  # the readKey: laptop_ocr.read_key, warm_first
    "b3442fda2267f761": "654cb5974e3f3b4f",  # file_gale_listener's join_key
    # Two lists of clues in hexagon tiles whose start is hidden (Listener 2877: ring_lights, typed_boards, puzzle_integrity).
    # Measured: all 3883 pages with a preamble among 136588 files read as before.
    "64ff2b6f36f361dd": "9c74583767e7902b",  # the readKey: laptop_ocr.read_key, warm_first
    "6a0cb2de577c6a0c": "ca87426656a53a8a",  # file_gale_listener's join_key
    # a clue off the grid that only points ("See 22") is not counted as one waiting for a hint (groups.points_on, in
    # puzzle_io.unannotated): no reading of a page. The keys named are those master answers before the edit, so what
    # other edits moved stays moved. Reasoned, not measured on kept results.
    "8817fc2270f81ee4": "bb9f7c0263c1c1f4",  # the readKey: laptop_ocr.read_key, warm_first
    "ae1e4c3744d0daf3": "01d9ee6afe46b46e",  # file_gale_listener's join_key
    # grid_parts.unplaced_lists: a list of a diagram of printed numbers whose lines have letters alone (sundaytel-410) is for that
    # diagram's lights, and a page in parts of no route lays its loose lines' italics. Measured: none of the 33 filed puzzles in
    # parts that the code, docs and tests name has such a list, and one typed so was held before.
    "a48572cbd3602ee0": "cb13732f8c15c206",  # the readKey: laptop_ocr.read_key, warm_first
    "4a5be8bb057dc253": "1e4a0e80f10b8759",  # file_gale_listener's join_key
    # Clues that are games, letters with a number, and keywords apart (Listeners 2906, 705, 2949): none of 136606 filed puzzles,
    # 3897 with a preamble, has words or squares these read, and every filed page with an empty way has its openGrid.
    "0a7c1d758daa76c2": "41ad9019a9088a30",  # the readKey: laptop_ocr.read_key, warm_first
    "356f41d875d07b8c": "41cec7d05018196a",  # file_gale_listener's join_key
    # Lights listed on a board of cells its words name, `squareNames` (Listener 1610), and the four hands of a deal, `cardHands` (Listener 1262):
    # checks of a whole puzzle, and nothing a read or a join reaches writes either key. Measured from f5375ac286a to d72c7592afb with this
    # edit: 136586 filed puzzles get the same answers of check_geometry, check_paths, check_grid and board_faults, and 2958 kept Listener
    # readings join the same with the same grids. To f8a554c228b loose_faults differs on three, filed since by the edits that let them
    # pass (Listeners 2657, 2834, 2877). Reasoned, not measured: the rest of d72c7592afb to f8a554c228b (grid_parts, groups, the chessmen, puzzle_io.unannotated,
    # validate_shape_ops), whole-puzzle and hint checks, and the edits the pin above names, which landed beside others and so moved on.
    "8433535d4bac2e65": "41ad9019a9088a30",  # the readKey: laptop_ocr.read_key, warm_first
    "5dbd37def12cf940": "41cec7d05018196a",  # file_gale_listener's join_key
    # A third tour the preamble tells of, and lay(), which finds the knights' ways for a printed solution (Listeners 2512, 2579, 2868): asked
    # only of a puzzle whose openGrid way is `tours`, 5 filed, and only once its letters are in: no kept read or join comes out otherwise
    "4251b800ec8228ed": "41ad9019a9088a30",  # the readKey: laptop_ocr.read_key, warm_first
    "4c13d1167f761897": "41cec7d05018196a",  # file_gale_listener's join_key
    # A fleet of ships to black out (tools/fleet.py, Listener 1919): added_blocks_faults and loose_faults, checks of a whole puzzle. Reasoned,
    # not measured: both edits act only where fleet.stated() finds an `either` page with `blocksToAdd` and its three sentences, and there only
    # once a clue line is `notEntered` or the page is solved, which a read or a join writes on no page.
    "968e3b7404121148": "41ad9019a9088a30",  # the readKey: laptop_ocr.read_key, warm_first
    "4b4efafeb2f1032e": "41cec7d05018196a",  # file_gale_listener's join_key
    # A wholly empty row held as no `solution` and a stroke at every letter's edge (full_squares.bare, answered,
    # as_filled; Listener 2761): each changed check takes its old path unless the puzzle holds `fullSquares` or an entry's
    # `split`, which no scanned page's reading has. So no read or join changes. Reasoned, not measured.
    "34d819a678b643bd": "81dc258d91e29f85",  # the readKey: laptop_ocr.read_key, warm_first
    "b66bff8ef65d2860": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # Answers that turn at each L and R (tools/handed_turns.py, Listener 3633): open_grid acts on the key `openGrid.handed` alone, which only
    # hand_answers writes, with a printed solution, and no read or join. Reasoned, not measured, over that one edit: the keys at the right are
    # what the commit before it stands as.
    "a7a3ba77f6823ecf": "b9969d68a44e1861",  # the readKey: laptop_ocr.read_key, warm_first
    "420bd9069b9af8a8": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # A grid no page prints (openGrid `built`, tools/built_grid.py, Listener 3713), and a light's name typed "15a" (settled_grid). Reasoned,
    # not measured: open_grid.plain_faults and full_squares.fill_finds act otherwise only on a puzzle whose openGrid says `built`, which none
    # filed does, and unnumbered_clues is asked only of a grid the settled table names: no kept read or join comes out otherwise.
    "036e641e2ef973a3": "b16b88240d6044eb",  # the readKey: laptop_ocr.read_key, warm_first
    "bf5d68b571c79977": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # The maze a solver completes (maze_walls) and the signs of named squares (named_signs): each is read only on a page whose preamble
    # has the solver complete a maze or a name symbolically, and no scan reading is either. Reasoned, not measured.
    "35f7abbc52e83ca3": "2ff14cbebd4ac030",
    "9323632c0d66594f": "e39d6d7ce5bf5b92",
    # A label that names barred lights (open_grid.label_lights, Listener 782): open_grid acts on `openGrid.lightRefs` alone, which no scanned
    # read writes, and the typed-page filer sets it only on an `ownNames` page every label of which names lights of its diagram. Reasoned, not
    # measured.
    "ac453965ef3c075c": "718cd81c5b825b25",  # the readKey: laptop_ocr.read_key, warm_first
    "cf82ccb57da621a3": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # An open grid with no squareLabels is one that prints none (handed_turns.stated): it raised a KeyError, so no kept read or join came
    # of it. Reasoned, not measured.
    "ef8b3b9f158091a8": "9ba6207795d4beb2",  # the readKey: laptop_ocr.read_key, warm_first
    "ad053a2223d565ef": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # Answers that begin at arrows and lose a letter (arrowed_starts, Listener 3647): asked only of an open grid whose preamble says all five
    # of its sentences, which no other page does, and that page's read and join were filed before. Reasoned, not measured.
    "57a93b5001efe676": "9ba6207795d4beb2",  # the readKey: laptop_ocr.read_key, warm_first
    "8782dce63308c955": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # Lights displaced at bars, circled, cycled or on a folded cube (page_rules.laid_bits; Listeners 1981, 2154, 3313, 2305): open_grid and loose_faults
    # ask only of an `openGrid` page whose preamble has those sentences, and only once its lines are solved, which a read or a join writes on no
    # page. Reasoned, not measured: the keys at the right are what the commit before stands as.
    "83ae0f89eb5cb5a3": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "0ba14e79695823ee": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # provenance.check takes two letters for a square of `solutions.proved` where its answers clash (Listener 4294). It asks only of a file with
    # that key, which hand_answers writes and no read or join does, and says what it said where the answers agree. Reasoned, not measured.
    "7d236646390f8661": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "8eba46324ec598d0": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # The outlines a solver draws round printed pieces (open_grid.outlines, lay_pentominoes, Listener 3685): asked only by hand_answers of a
    # `pentominoes` page, one filed; pentomino_faults asks for its clues' sums only of a solved one, as
    # does provenance.unprinted_lines. Reasoned, not measured.
    "66b7a83ae042d61b": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "250bc8e25e74e537": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # A queen's walk and her dog's round a garden (garden_walk, Listener 2488): open_grid, full_squares and hand_answers ask for it only where the
    # preamble has the dog's sentence, as one filed puzzle's does, and no read or join makes its paths. Reasoned, not measured.
    "97044c8afb60dd2d": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "533c1f9001d5ce10": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # The printed solution of a page whose starred answers clump letters (clumped_print, Listener 3527): open_grid asks for its list only where
    # the file's solutions hold `clumps`, and provenance carries that key alone; no read or join makes it. Reasoned, not measured.
    "d4f779b82cff0933": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "aa090a6339f11fc2": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # The above with a square its readers dispute (disputed_square, provenance): provenance.check acts on `solutions.disputed` alone, which
    # hand_answers writes and no read or join does. Reasoned, not measured.
    "dfc3cef69e93c6d1": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "2c160ca3a77a892a": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # A cuboid in layers (cuboid, Listener 4176) and a built strip with a half turn (built_grid.strip, Listener 3713): open_grid, full_squares and
    # source_rows ask for the first only where `openGrid` has that way, as one filed page does, and for the second only of a solved page that has
    # its key. A read or a join writes neither. Reasoned, not measured.
    "6361a009776a56af": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "328edd37beee0c92": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # Clues whose answers go in no square (stowaways, Listener 3403), a total printed in letters (letter_sums.coded, 1236) and `overlap` on a light
    # that names its clue line (3577): the first needs two whole sentences of its preamble, the second `sums`, and the third `overlap`, which a
    # person or a solve files and no read or join does. Every other puzzle takes the old path. Reasoned, not measured.
    "9edd72c0550719a0": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "b63883ccb3129dd8": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # provenance.check is handed apply_solution.hint_proves by puzzle_integrity, where disputed_square imported it: the same proof, asked of
    # `solutions.disputed` alone, which no read or join writes. Reasoned, not measured.
    "135a05c2dbfbfdfc": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "ca82fb0464e3bd17": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # Drawn words settled in the gap they stand in (drawn_art.settled, Listener 4176): of the checks only runs_out asks, which a read or a join
    # reaches through figure_faults alone, for a page with both `drawn` words and a box under its grid. Reasoned, not measured.
    "659d97c931a75a73": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    "561246486f5bddfd": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    # half_columns.read_alike: apply_solution.check_geometry lets a page of half-columns (Listener 1711) off the share of
    # crossed squares where two readers' typings of its grid are on record and alike. settled_grid takes its record's path
    # from there, the same file. Reasoned: only a page whose preamble says half-column is asked, and none has been filed.
    "65f1e1618570bc94": "b43115edca77cfd8",  # the readKey: laptop_ocr.read_key, warm_first
    "354dee3384b079a1": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # The disputed square's proof is in the deps of the integrity rows that have one, not in their key (row_cache.DISPUTED_PROOF): which rows
    # are made again, never what one says. Since the drawn words' pins a read or a join reaches one change but that and the half-columns':
    # page_numbers_fault's numbers out of their places (scattered_numbers, Mephisto 2155), asked of `squareLabels` alone, which neither
    # writes. So what was read before stands, under the key it was read with, and the join's pin above says that one too. Reasoned, not measured.
    "0a64e087b9f3e1ea": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    # Crossed double-letter squares (paired_squares.CROSSED, Listener 2242): a page with that sentence in its preamble, a
    # full-squares grant by counts, or a count slip on record takes the new paths; a read or a join writes none of those. Reasoned, not measured.
    "063de82b2fc1ffde": "b37a2bf7454f7798",  # the readKey: laptop_ocr.read_key, warm_first
    "428eb275c9286c74": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # A ring's squares that a line cuts in two (`halved`, ring_lights, typed_boards, Listener 3689) and answers stirred before entry
    # (stirred_lights): no seen row has the first yet, and no other preamble on record the words of the second. Reasoned, not measured.
    "007e79610148fe9d": "4f62b3a713f98434",  # the readKey: laptop_ocr.read_key, warm_first
    "b05105fbc99ab828": "e39d6d7ce5bf5b92",  # file_gale_listener's join_key
    # A restored place of `clue.damaged` may be a whole word (damaged_print), and ocr_clues.suspect passes a word that holds its
    # mark, which no reading writes: only typing does. So no read or join changes. The keys named are those the results stand under.
    "5b317619dc848e17": "c61f9fd135cbffb1",  # the readKey: laptop_ocr.read_key, warm_first
    "0b22594f8da94858": "e8ecff210efa60a9",  # file_gale_listener's join_key
    # leaf_address reads a "docId=GALE%7C..." edition address as it does a permalink, so a later leaf of a Times Gale edition
    # is linked to its own document. A read differs only on such a leaf, where the date's address could refuse it as a page
    # another number holds; no kept read that stood changes but for that link. Reasoned, not measured on kept results.
    "8f70d24707e7349d": "6cbc519ff11c7f0c",  # the readKey: laptop_ocr.read_key, warm_first
    # puzzle_integrity.check_paths lets an across light go on from the right edge to the left one on a page whose preamble says
    # "solutions are continued into a second line". Only a filed light with `cells` comes there, and no reading of these pages
    # writes one on such a page. Reasoned, not measured on kept results.
    "427835b4b8d09ef8": "4d7b0064cda3031f",  # the readKey: laptop_ocr.read_key, warm_first
    "d4c9f003f14359e8": "2c954b40c179e35a",  # file_gale_listener's join_key
    # A shared head's further clue (alsoLeads) names in `selfClued` its lights that print clues of their own, and check_groups
    # refuses one left unnamed. No read differs: the item gains a key on the filed puzzle only. Reasoned, not measured on kept results.
    "48103b6116a7a259": "b9d7ca3078b0766b",  # the readKey: laptop_ocr.read_key, warm_first
    "6b4088e7421dfb1b": "b3c31e5c8b74d0b0",  # file_gale_listener's join_key
    # puzzle_integrity passes a number on no light's start that `idleNumbers` names (idle_fault, Mephisto 1815). Only the filer of
    # typed Mephistos writes that key, and a puzzle without it is judged as before. Reasoned, not measured on kept results.
    "641c96f4e63dfe07": "781deaeb5153dd19",  # the readKey: laptop_ocr.read_key, warm_first
    "24becba665be7dee": "ce0ddecb732bee9e",  # file_gale_listener's join_key
    # square_values.lay, which puzzle_write.prepared now reaches, makes a page of squares holding 0 to 11 only where its
    # preamble says 10 and 11 are reckoned as digits in the duodecimal scale. It acts as such a puzzle is filed, after its
    # page is read and joined, so no kept read or join changes. The keys named are those of master before the edit.
    "50c255388d57db3e": "781deaeb5153dd19",  # the readKey: laptop_ocr.read_key, warm_first
    "8dd9674ab3da9e18": "ce0ddecb732bee9e",  # file_gale_listener's join_key
    # preamble_grants.sound_entered grants noDefinition where a preamble says every word entered sounds like its clue's answer
    # and means another thing. It is asked only as a preamble is read, so no kept read or join changes. The keys named are
    # those of master before the edit.
    "cbe1ed49192afb62": "781deaeb5153dd19",  # the readKey: laptop_ocr.read_key, warm_first
    "cff4fd58e43b869a": "ce0ddecb732bee9e",  # file_gale_listener's join_key
    # openGrid way `spans` (barred_lights.spans_faults, puzzle_integrity's line key `noCount`): checks asked only of a page
    # listener_open_eye.tsv tells `spans`, and no kept read or join has one. Reasoned, not measured on kept results.
    "51f02f1d5b8aafdf": "781deaeb5153dd19",  # the readKey: laptop_ocr.read_key, warm_first
    "e53781d8d210a60c": "ce0ddecb732bee9e",  # file_gale_listener's join_key
    # annotation.alteration_from joins the sources of a linked answer whose lights are each reversed. It judges only an
    # annotation's wordplay, so no kept read or join changes. The keys named are those of master before the edit.
    "43b48db1bc2a8881": "781deaeb5153dd19",  # the readKey: laptop_ocr.read_key, warm_first
    "e0a3745dcdb640b8": "ce0ddecb732bee9e",  # file_gale_listener's join_key
    # source_rows.COUNTS_STATED reads "Number of letters refers to surname only" (Listener 805, the light a first name): counts_waived
    # answers differently only for a preamble with those words. Reasoned, not measured on kept results.
    "22edffaa67985128": "781deaeb5153dd19",  # the readKey: laptop_ocr.read_key, warm_first
    "9d10c7f1e03bb8bf": "ce0ddecb732bee9e",  # file_gale_listener's join_key
    # groups.marked_in answers for a clue that opens "(After 40U)" in a group of two, and puzzle_io.links_printed passes over the "R."
    # before "See 32 Dn.": a group of two so marked was refused before, and a line without either reads as it did. Reasoned, not
    # measured on kept results: seven stored Listener clues open so, none in a group.
    "da24d49b57c6fd82": "781deaeb5153dd19",  # the readKey: laptop_ocr.read_key, warm_first
    "469757e09384d2a5": "ce0ddecb732bee9e",  # file_gale_listener's join_key
    # puzzle_integrity.number_label takes a stop after the bracket of the pair's number, "(1). 1" (Listener 3101), which it refused
    # before: only typed labels have one. Reasoned, not measured on kept results.
    "2ca45e8958107393": "781deaeb5153dd19",  # the readKey: laptop_ocr.read_key, warm_first
    "8048ebdb5b9754ad": "ce0ddecb732bee9e",  # file_gale_listener's join_key
    # hidden_messages.SURPLUS takes "extraneous", puzzle_integrity.NOT_ENTERED one ladder's words and apply_solution.STEP_WORDS
    # "followed by two dummy letters" (Listeners 3101, 3083, 3127): only typed Listener preambles say them, and the last is
    # asked only as a fill is filed. So no kept read or join changes. Reasoned, not measured on kept results. The keys stood
    # as are those computed on master before the edit.
    "ed078e7c2ec88ca4": "4aa815694daac8dc",  # the readKey: laptop_ocr.read_key, warm_first
    "c0881e893fc767bc": "29c689b67bc33172",  # file_gale_listener's join_key
    # dashes._minused takes a number puzzle's dash between two terms for a minus (Listeners only are marked numeric): no scan of a
    # newspaper page changes, and the filed puzzles it moves were rewritten with the edit. Reasoned, not measured on kept results.
    "a879ad98d20062dc": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "382b5388becbad1c": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # letter_sums reads the total of a light's letters in one more wording and after the squares a word runs between (Listener
    # 916): asked only of a puzzle with `sums`, which a person files. So no read or join changes. Reasoned, not measured on kept
    # results. The keys stood as are those computed on master before the edit.
    "6142d0cbe09eead2": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "7114cc527b9064c3": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # open_grid's `aslant` answers, ring_lights' scattered rings, tiles' typed rows and groups.names_squares (Listeners 1222, 1676,
    # 2307): asked only of a puzzle with `openGrid`, `startHidden` or `board`, which typed pages alone have. So no kept read or
    # join changes. Reasoned, not measured on kept results.
    "07a638727360b028": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "87f536144410d0c5": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # The two edits above with 10e91d8d28e's and 1046a981435's together, as master carries them. The sources at 8cead1ab81d
    # answer the keys named here unpinned, and what the two reach has changed since only in dashes._minused (numeric puzzles),
    # letter_sums (`sums`), open_grid (`openGrid`), tiles (`board`), groups.names_squares (`openGrid` aslant) and, for the
    # readKey, index_build's `later` (puzzle_io.stuck_unsolved: a field of the index row, no reading). So no kept read or join
    # changes. Reasoned, not measured on kept results.
    "b31ad18c793eb2f8": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "e95d8cb50d166933": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # A clue line that is its lights in brackets, and "See 6a" beside it (open_grid.as_light_refs, Listener 943): asked only of an
    # `ownNames` page, which typed pages alone have. groups.pointed_lines no longer links two lines that both only point on
    # ("See 7u"), which puzzle_write alone asks as a file is written. So no kept read or join changes. Reasoned, not measured on
    # kept results.
    "b5e5de2cc2b80b18": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "7c6115212caa3f47": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # 709802d0b30 and f91024d5947 as master carries them: letter_sums reads a spaced total (only a puzzle with `sums`), and
    # hidden_messages.alteration_letter takes an annotated answer's first step (only an annotation has `alteration`). So no kept
    # read or join changes. Reasoned from the two diffs, not measured on kept results.
    "332af08793d1ea8c": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "3b54dc4508d278d7": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # Those with open_grid's `lightRefs` answers (`openGrid`) and groups.pointed_lines' "See 6a" (`offGrid` lines), which typed
    # pages alone have. Reasoned, not measured on kept results.
    "7f53e34060e7e0da": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "36ac7e1b2f7f642e": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # enumeration.left_count leaves a bracketed figure that the clue's closing quote shuts in (`stark ----' (8)"`) where the clue's
    # asPrinted names it. Only enumeration.quoted_count lays such a token, for clues two typings give alike:
    # ocr_clues.suspect, which every other writer of asPrinted goes by, never flags one. So no kept read or join changes. Reasoned, not measured on kept results.
    "f6abf06a0c297b57": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "a563554c428f1919": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # ADDS_BARS reads "Entries submitted should include bars" (Azed Carte Blanche 2245): asked only of a puzzle with
    # `barsToAdd`, and of a typed page that leaves its bars to the solver. Reasoned, not measured on kept results.
    "5f3d494224ff8e57": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "5285951ee1276fbf": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # style_profile._matches takes `when.weekday`, which one band has (the Canberra Times Sundays of 1987-1990, a hint's
    # anagram rule): no read or join of a scan is asked of it. Reasoned, not measured on kept results. The keys named are
    # those master answers before the edit.
    "339f90c6b836bd37": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "e323711d9afa4e1e": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # fa_clues.own_lines, lost_ops and cut_short, with shortened_held: a clue already held keeps its text where a re-read lost its
    # words to a column's heading (times-3916 12a). Asked only as a reading is merged into a held puzzle, so what is read of a
    # page is the same; a merge can only keep more held words. Reasoned, not measured on kept results.
    "dbac445a4e19a700": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "2563ef7027ede10d": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # clue_answer_fit.puzzle_misfit reads a light's count through source_rows.meant_count. Only a light with a
    # printed_count_wrong row, or a second number after its length (never tested either way), reads differently, and no
    # reading of a page asks it; a join's write can only refuse less. Reasoned, not measured on kept results.
    "c5ab2f4ffef1b2c0": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "86695d9673e3616f": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
    # source_rows.drop_stale_breaks and lost_word_breaks, with countFrom in puzzle_io.CLUE_KEYS: a word break we laid on a
    # grid-given count goes when its answer is corrected (telegraph-2532 34a). It runs as a puzzle is written, on counts marked
    # as the grid's; what is read of a page and how its lines join are the same. Reasoned, not measured on kept results.
    "04454895200731fa": "6e79ef1dde103e84",  # the readKey: laptop_ocr.read_key, warm_first
    "2aaa3107a291804b": "de9b4a56c3bf1aa4",  # file_gale_listener's join_key
}


def main(argv=None):
    """Print the pins, each key with what it stands as. Read only: a pin changes in this file alone."""
    import argparse
    ap = argparse.ArgumentParser(description=main.__doc__)
    ap.add_argument("--print", action="store_true", required=True, dest="shown", help="a line a pin: key<TAB>stands as")
    ap.parse_args(argv)
    for key, stands in STANDS.items():
        print(f"{key}\t{stands}")


if __name__ == "__main__":
    main()
