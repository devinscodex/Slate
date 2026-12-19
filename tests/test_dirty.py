"""Unsaved-edit tracking and the temp-file handling around sign/encrypt."""
import os
import sys

import fitz

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import slate  # noqa: E402


def _pdf(path, pages=2):
    d = fitz.open()
    for _ in range(pages):
        d.new_page()
    d.save(path)
    d.close()


def test_doc_dirty_follows_edits(tmp_path):
    p = str(tmp_path / "a.pdf")
    _pdf(p)
    d = fitz.open(p)
    assert not slate.SlateApp._doc_dirty(d)
    d[0].set_rotation(90)
    assert slate.SlateApp._doc_dirty(d)
    d.save(str(tmp_path / "b.pdf"))
    assert slate.SlateApp._doc_dirty(None) is False


def test_page_ops_make_doc_dirty(tmp_path):
    import merge_split
    p = str(tmp_path / "a.pdf")
    _pdf(p, 3)
    d = fitz.open(p)
    merge_split.move_pages(d, [2], 0)
    assert slate.SlateApp._doc_dirty(d)
