"""Suggest a table of contents for a PDF that has none, from heading-like
lines: text set larger than the document's body size, with running
headers/footers and page numbers filtered out. Returns entries in
PyMuPDF's set_toc shape: [level, title, page] with 1-based pages."""
import re

import fitz

MAX_LEVELS = 3
MIN_RATIO = 1.12  # a heading is at least this much larger than body text
MAX_WORDS = 14
_PAGE_NUMBER = re.compile(r"^(page\s+)?[\divxlc]+(\s+of\s+\d+)?$", re.I)


def _lines(doc):
    """[(page_num, text, size, y0)] for every non-empty text line."""
    out = []
    for page in doc:
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                text = "".join(s["text"] for s in spans).strip()
                if text and spans:
                    out.append((page.number, text, round(spans[0]["size"], 1), line["bbox"][1]))
    return out


def _running_text(lines, page_count):
    """Texts repeated on at least a third of the pages (headers, footers)."""
    pages_by_text = {}
    for page_num, text, _size, _y in lines:
        pages_by_text.setdefault(text.lower(), set()).add(page_num)
    limit = max(3, page_count // 3)
    return {t for t, pages in pages_by_text.items() if len(pages) >= limit}


def generate_outline(doc: fitz.Document) -> list:
    if not doc.is_pdf or doc.page_count == 0:
        return []
    lines = _lines(doc)
    if not lines:
        return []
    chars = {}
    for _p, text, size, _y in lines:
        chars[size] = chars.get(size, 0) + len(text)
    body = max(chars, key=chars.get)
    running = _running_text(lines, doc.page_count) if doc.page_count >= 3 else set()
    sizes = sorted((s for s in chars if s >= body * MIN_RATIO), reverse=True)[:MAX_LEVELS]
    level_of = {s: i + 1 for i, s in enumerate(sizes)}

    entries = []
    for page_num, text, size, _y in lines:
        level = level_of.get(size)
        if not level:
            continue
        low = text.lower()
        if low in running or _PAGE_NUMBER.match(low):
            continue
        if not re.search(r"[A-Za-z]", text) or len(text.split()) > MAX_WORDS:
            continue
        if entries and entries[-1][2] == page_num + 1 and entries[-1][0] == level \
                and entries[-1][3] == size:
            entries[-1][1] += " " + text  # a heading wrapped onto two lines
            continue
        entries.append([level, text, page_num + 1, size])

    result = []
    prev = 0
    for level, title, page, _size in entries:
        level = min(level, prev + 1)  # set_toc forbids skipping a level
        result.append([level, title, page])
        prev = level
    if result and result[0][0] != 1:
        result[0][0] = 1
    return result
