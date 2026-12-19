"""The redaction gate: redact_and_save works on a copy, verifies the saved
file with a second engine, and writes nothing if anything survives."""
import os
import sys

import fitz
import pikepdf
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import redact  # noqa: E402

CANARY = "SLATE-CANARY-9z7q"
RECT = fitz.Rect(72, 72, 400, 100)


def _make(path, title=None, bookmark=None, field=None, annot_note=None, foreign=False):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 90), CANARY, fontsize=12)
    page.insert_text((72, 300), "ordinary text that stays", fontsize=12)
    if title:
        doc.set_metadata({"title": title})
    if bookmark:
        doc.set_toc([[1, bookmark, 1]])
    if field:
        w = fitz.Widget()
        w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        w.field_name = "f1"
        w.field_value = field
        w.rect = fitz.Rect(72, 400, 300, 420)
        page.add_widget(w)
    if annot_note:
        page.add_text_annot((300, 200), annot_note)
    if foreign:
        page.add_redact_annot(fitz.Rect(72, 290, 400, 310), fill=(0, 0, 0))
    doc.save(path)
    doc.close()


def _open_live(path):
    return fitz.open(path)


def test_clean_redaction_passes_and_removes_text(tmp_path):
    src, out = str(tmp_path / "a.pdf"), str(tmp_path / "out.pdf")
    _make(src)
    doc = _open_live(src)
    checks = redact.redact_and_save(doc, [(0, RECT)], out)
    assert checks
    with fitz.open(out) as o:
        assert CANARY not in o[0].get_text()
        assert "ordinary text that stays" in o[0].get_text()
    assert not os.path.exists(out + ".slate-tmp")


@pytest.mark.parametrize("kind", ["bookmark", "field", "annot"])
def test_survivor_outside_page_content_blocks_save(tmp_path, kind):
    src, out = str(tmp_path / "a.pdf"), str(tmp_path / "out.pdf")
    kw = {"bookmark": {"bookmark": f"Section {CANARY}"},
          "field": {"field": CANARY},
          "annot": {"annot_note": f"note {CANARY}"}}[kind]
    _make(src, **kw)
    doc = _open_live(src)
    annots_before = len(list(doc[0].annots()))
    with pytest.raises(redact.RedactVerifyError) as e:
        redact.redact_and_save(doc, [(0, RECT)], out)
    assert e.value.failures
    assert not os.path.exists(out)
    assert not os.path.exists(out + ".slate-tmp")
    assert CANARY in doc[0].get_text()  # live document unchanged
    assert len(list(doc[0].annots())) == annots_before
    assert not doc[0].first_annot or doc[0].first_annot.type[0] != fitz.PDF_ANNOT_REDACT


def test_metadata_title_is_stripped_not_a_failure(tmp_path):
    src, out = str(tmp_path / "a.pdf"), str(tmp_path / "out.pdf")
    _make(src, title=f"Report {CANARY}")
    redact.redact_and_save(_open_live(src), [(0, RECT)], out)
    with pikepdf.open(out) as pdf:
        assert CANARY.lower() not in repr(pdf.docinfo).lower()


def test_output_equal_to_source_is_refused(tmp_path):
    src = str(tmp_path / "a.pdf")
    _make(src)
    with pytest.raises(ValueError):
        redact.redact_and_save(_open_live(src), [(0, RECT)], src)
    with fitz.open(src) as d:
        assert CANARY in d[0].get_text()


def test_foreign_redact_annots_only_applied_when_asked(tmp_path):
    src = str(tmp_path / "a.pdf")
    _make(src, foreign=True)
    out1, out2 = str(tmp_path / "o1.pdf"), str(tmp_path / "o2.pdf")
    assert len(redact.foreign_redactions(_open_live(src))) == 1
    redact.redact_and_save(_open_live(src), [(0, RECT)], out1)
    redact.redact_and_save(_open_live(src), [(0, RECT)], out2, include_foreign=True)
    with fitz.open(out1) as a, fitz.open(out2) as b:
        assert "ordinary text that stays" in a[0].get_text()
        assert "ordinary text that stays" not in b[0].get_text()


def _scan_pdf(path):
    import io
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (600, 800), "white")
    ImageDraw.Draw(im).text((100, 100), "SSN 123-45-6789", fill=(200, 0, 0))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(page.rect, stream=buf.getvalue())
    doc.save(path)
    doc.close()


def _red_pixels(doc):
    imgs = doc[0].get_images(full=True)
    if not imgs:
        return 0
    pix = fitz.Pixmap(doc, imgs[0][0])
    return sum(1 for x in range(pix.width) for y in range(0, pix.height, 2)
               if pix.pixel(x, y)[0] > 150 and pix.pixel(x, y)[1] < 100)


def test_scanned_page_redaction_leaves_no_recoverable_pixels(tmp_path):
    """images=2 (blank pixels) was measured to leave the marked pixels in
    the image data; the shipped options remove the image instead."""
    src, out = str(tmp_path / "s.pdf"), str(tmp_path / "o.pdf")
    _scan_pdf(src)
    region = fitz.Rect(60, 95, 300, 125)
    live = fitz.open(src)
    assert _red_pixels(live) > 0
    assert redact.images_under_regions(live, [(0, region)]) == [1]
    redact.redact_and_save(live, [(0, region)], out)
    with fitz.open(out) as o:
        assert _red_pixels(o) == 0
