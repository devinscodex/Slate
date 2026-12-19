"""Redaction -- the highest-risk module (DESIGN.md). Genuinely removes
content, not just visually covers it. Every write here goes through
io_pdf.safe_save; there is no fast path.
"""
import os
import re

import fitz
import pikepdf

import io_pdf

# images=1: remove ALL overlapping images entirely, not just blank pixels
# (PyMuPDF's own default, images=2, only blanks pixels -- not destructive
# enough for a "full redact" per DESIGN.md). graphics=2: remove ALL
# overlapping vector graphics, not just ones fully contained. text=0:
# remove text (already PyMuPDF's default).
FULL_REDACT_OPTIONS = dict(images=1, graphics=2, text=0)


def mark_region(page: fitz.Page, rect: fitz.Rect, label: str = ""):
    """Mark a rectangular region on a page for redaction. Nothing is
    removed until apply_all() runs."""
    page.add_redact_annot(rect, text=label if label else None, fill=(0, 0, 0))


def apply_all(doc: fitz.Document):
    """Apply every pending redaction annotation on every page, using the
    strongest destructive options (see FULL_REDACT_OPTIONS above)."""
    for page in doc:
        if page.first_annot is not None:
            page.apply_redactions(**FULL_REDACT_OPTIONS)


def strip_metadata(doc: fitz.Document):
    """Clear document metadata (XMP + info dict) as part of a full
    redact -- metadata is exactly the kind of place sensitive content
    can survive a content-stream-only redaction (DESIGN.md)."""
    doc.set_metadata({})
    if doc.xref_xml_metadata():
        doc.del_xml_metadata()


class RedactVerifyError(Exception):
    """The redacted output failed verification. Nothing was written to
    the target path and the caller's open document is unchanged."""

    def __init__(self, failures):
        self.failures = list(failures)
        super().__init__("redaction verification failed: " + "; ".join(self.failures))


_WS = re.compile(r"\s+")
_MIN_TOKEN = 4


def _norm(text: str) -> str:
    return _WS.sub(" ", text).strip().lower()


def _needles(texts) -> set:
    """Strings that must not survive anywhere outside page content: each
    whole marked string plus its tokens of _MIN_TOKEN or more characters."""
    out = set()
    for t in texts:
        n = _norm(t)
        if len(n) >= 3:
            out.add(n)
        out.update(tok for tok in n.split(" ") if len(tok) >= _MIN_TOKEN)
    return out


def foreign_redactions(doc: fitz.Document) -> list:
    """(page_num, rect) of every Redact annotation already in the file."""
    found = []
    for page in doc:
        for annot in page.annots(types=[fitz.PDF_ANNOT_REDACT]):
            found.append((page.number, fitz.Rect(annot.rect)))
    return found


def images_under_regions(doc: fitz.Document, regions: list) -> list:
    """Sorted 1-based page numbers where a marked region overlaps an
    image. FULL_REDACT_OPTIONS removes such images whole, so the caller
    should tell the user before applying."""
    pages = set()
    for page_num, rect in regions:
        page = doc[page_num]
        for info in page.get_image_info():
            if fitz.Rect(info["bbox"]).intersects(rect):
                pages.add(page_num + 1)
                break
    return sorted(pages)


def _drop_foreign(doc: fitz.Document):
    for page in doc:
        for annot in list(page.annots(types=[fitz.PDF_ANNOT_REDACT])):
            page.delete_annot(annot)


def _is_content_stream(pdf: pikepdf.Pdf) -> set:
    skip = set()
    for page in pdf.pages:
        c = page.obj.get("/Contents")
        if c is None:
            continue
        for s in (list(c) if isinstance(c, pikepdf.Array) else [c]):
            skip.add(s.objgen)
    return skip


def _decode_string(obj) -> list:
    raw = bytes(obj)
    out = [raw.decode("latin-1")]
    if raw[:2] == b"\xfe\xff":
        out.append(raw[2:].decode("utf-16-be", "ignore"))
    return out


def _hidden_surface_hits(path: str, needles: set) -> list:
    """Second engine (pikepdf/QPDF): walk every object except page content
    streams and report where a needle appears. Covers Info, XMP, outline
    titles, annotation text, form values, embedded files and anything else
    a content-stream-only redaction would leave behind."""
    hits = []
    if not needles:
        return hits
    with pikepdf.open(path) as pdf:
        skip = _is_content_stream(pdf)

        def check(label, text):
            low = text.lower()
            for n in needles:
                if n in low:
                    hits.append(f"marked text found in {label}")
                    return

        for obj in pdf.objects:
            if isinstance(obj, pikepdf.Stream):
                if obj.objgen in skip:
                    continue
                try:
                    data = obj.read_bytes()
                except Exception:
                    continue
                if len(data) > 8_000_000:
                    continue
                label = f"stream {obj.objgen[0]}"
                if "/Subtype" in obj and str(obj.get("/Subtype")) == "/XML":
                    label = "XMP metadata"
                check(label, data.decode("latin-1") + "\n" + data.decode("utf-16-be", "ignore"))
                obj = obj.stream_dict
            if isinstance(obj, pikepdf.Dictionary):
                for key, val in obj.items():
                    if isinstance(val, pikepdf.String):
                        for t in _decode_string(val):
                            check(f"{key} (object {obj.objgen[0] or '?'})", t)
    return hits


def verify_output(out_path: str, regions: list, texts: list) -> list:
    """Return a list of failure strings (empty = pass):
    1. no text left inside any redacted region (PyMuPDF),
    2. no marked text anywhere outside page content (pikepdf)."""
    failures = []
    with fitz.open(out_path) as out:
        for page_num, rect in regions:
            left = out[page_num].get_text("text", clip=rect).strip()
            if left:
                failures.append(f"page {page_num + 1}: text still inside a redacted area")
    needles = _needles(texts)
    failures.extend(_hidden_surface_hits(out_path, needles))
    return failures


def redact_and_save(doc: fitz.Document, regions: list, out_path: str, label: str = "",
                    include_foreign: bool = False):
    """High-level entry point: regions is a list of (page_num, fitz.Rect).
    Works on a copy of doc so a failure leaves the caller's document
    untouched: marks each region, applies redactions, strips metadata,
    saves through safe_save to a sibling temp file, verifies the temp
    file, then moves it into place. Redact annotations already in the file
    are dropped unless include_foreign is True. Raises RedactVerifyError
    (and writes nothing) if verification fails. Returns a list of check
    descriptions that passed."""
    target = os.path.abspath(out_path)
    src = getattr(doc, "name", "") or ""
    if src and os.path.exists(src) and os.path.exists(target) and os.path.samefile(src, target):
        raise ValueError("output path is the source file; choose a new name")

    texts = []
    for page_num, rect in regions:
        t = doc[page_num].get_text("text", clip=rect)
        if t.strip():
            texts.append(t)
    if include_foreign:
        for page_num, rect in foreign_redactions(doc):
            t = doc[page_num].get_text("text", clip=rect)
            if t.strip():
                texts.append(t)

    work = fitz.open("pdf", doc.tobytes())
    tmp = target + ".slate-tmp"
    try:
        if not include_foreign:
            _drop_foreign(work)
        for page_num, rect in regions:
            mark_region(work[page_num], rect, label=label)
        apply_all(work)
        strip_metadata(work)
        io_pdf.safe_save(work, tmp)
        work.close()
        failures = verify_output(tmp, regions, texts)
        if failures:
            raise RedactVerifyError(failures)
        os.replace(tmp, target)
    except BaseException:
        if not work.is_closed:
            work.close()
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return [
        "no text left inside the redacted areas",
        "document info and XMP cleared",
        "no marked text in bookmarks, forms, annotations or attachments",
    ]
