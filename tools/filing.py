"""The tail every filer shares once it has read a page: the reprint check, the write, the refusal."""
import file_blog_puzzles
import puzzle_integrity
from puzzle_write import write_puzzle_file
from source_rows import correct_source_answers


def place(puzzle, path, generator, *, held=None, write=True, correct=True, check_dry=False, unfit=None):
    """File `puzzle` at `path`: None when it filed (`write` False: would have), else the held id it
    reprints (a str), what `unfit()` said of it, or the ValueError the write refused it with.
    `held`: () -> {content_hash: id}, asked only now and told of what files; None, no reprint check.
    `correct`: put SOURCE_ANSWER_WRONG's letters in first. `check_dry`: a dry run runs the write's checks."""
    if held:
        on_disk, key = held(), puzzle_integrity.content_hash(puzzle)
        if key in on_disk:
            return on_disk[key]
    if unfit and (why := unfit()):      # the filer's own refusal, after the reprint check
        return why
    if write or check_dry:
        try:
            if correct:
                correct_source_answers(puzzle["id"], puzzle["entries"])
            write_puzzle_file(path, puzzle, generator=generator, dry_run=not write)
        except ValueError as e:     # puzzle_integrity's write check
            return e
    if held:
        on_disk[key] = puzzle["id"]
    return None


def reason(refused, width=None):
    """What a filer says of what place() returned."""
    if isinstance(refused, str):
        return f"reprint of {refused}"
    return f"refused on write: {str(refused).split(': ', 1)[-1][:width]}"


def unsolved(series, category, number, page, entries, date, url, **build):
    """(puzzle, None) or (None, why not): `page`'s grid and clues filed with no answers."""
    rec = {"post_id": None, "link": url, "date": None, "series": category, "number": number,
           "setter": page["setter"], "entries": entries}
    row = {"grid": page["grid"], "number": number, "how": page["origin"]}
    puzzle, why = file_blog_puzzles.build(rec, row, series, date, page["setter"], **build)
    if why:
        return None, why
    if page["preamble"]:
        puzzle["preamble"] = page["preamble"]
    puzzle["source"] = {"url": url, "gridOrigin": "published"}
    return puzzle, None
