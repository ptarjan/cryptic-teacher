"""The one PDF affine-matrix product, for every reader that walks a page's content stream
(ft_pdf_puzzles, andlit_azed, azed_solution_grid, listener_puzzles)."""


def mul(a, b):
    """The affine product a·b, PDF order [a b c d e f]."""
    return [a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]]
