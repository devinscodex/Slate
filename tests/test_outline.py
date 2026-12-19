import os
import sys

import fitz

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import outline  # noqa: E402


def _doc(pages):
    d = fitz.open()
    for items in pages:
        p = d.new_page()
        y = 60
        for text, size in items:
            p.insert_text((72, y), text, fontsize=size)
            y += size + 14
    return d


BODY = ("body text line here for volume " * 3, 11)


def test_levels_from_sizes_and_pages():
    d = _doc([
        [("Introduction", 24), BODY, BODY, ("Background", 16), BODY],
        [BODY, BODY, ("Method", 24), BODY],
        [("Details", 16), BODY, BODY],
    ])
    toc = outline.generate_outline(d)
    assert toc == [
        [1, "Introduction", 1], [2, "Background", 1],
        [1, "Method", 2], [2, "Details", 3],
    ]
    d.set_toc(toc)  # must be accepted by PyMuPDF


def test_running_header_and_page_numbers_are_not_headings():
    pages = []
    for i in range(4):
        items = [("ACME CONFIDENTIAL", 18), BODY, BODY]
        if i == 1:
            items.insert(1, ("Real Heading", 18))
        items.append((f"Page {i + 1}", 18))
        pages.append(items)
    toc = outline.generate_outline(_doc(pages))
    assert [t[1] for t in toc] == ["Real Heading"]


def test_no_headings_gives_empty_and_long_lines_are_skipped():
    d = _doc([[BODY, BODY], [BODY]])
    assert outline.generate_outline(d) == []
    d = _doc([[(" ".join(["ab"] * 16), 14), BODY, BODY]])
    assert outline.generate_outline(d) == []


def test_levels_never_skip_and_start_at_one():
    d = _doc([[("Small Heading", 14), BODY, BODY, ("Huge Heading", 30), ("Mid Heading", 20), BODY]])
    toc = outline.generate_outline(d)
    assert toc[0][0] == 1
    assert all(b[0] - a[0] <= 1 for a, b in zip(toc, toc[1:]))
