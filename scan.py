"""Scan for financial/PII-shaped content (bank account/routing numbers,
SSNs, credit card numbers) -- helps decide what needs redacting.

Scope: catches specific NUMBER-SHAPED patterns only (SSN, ABA routing,
labeled account numbers, Luhn-valid card numbers). Does NOT catch
general PII (a name, phone number, or address with no account-shaped
context), business-confidential content, or anything in an image-only/
scanned PDF with no text layer (OCR gap, out of scope). A page with 0
extracted characters is flagged as UNSCANNABLE rather than silently
reported clean -- an image-only page is not the same claim as "checked,
nothing sensitive found".
"""
import re

import fitz

SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
ROUTING_LABEL = re.compile(r"(?:ABA|Routing)", re.I)
ACCOUNT_LABEL = re.compile(r"Account\s*(?:Number|No\.?|#)", re.I)
BARE_9_DIGIT = re.compile(r"^\D*(\d{9})\D*$")
BARE_ACCOUNT_DIGITS = re.compile(r"^\D*(\d{6,17})\D*$")
CARD_CANDIDATE = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def _luhn_ok(digits: str) -> bool:
    d = [int(c) for c in digits]
    checksum = 0
    for i, val in enumerate(reversed(d)):
        if i % 2 == 1:
            val *= 2
            if val > 9:
                val -= 9
        checksum += val
    return checksum % 10 == 0


def _aba_ok(digits: str) -> bool:
    """ABA routing checksum: 3(d1+d4+d7) + 7(d2+d5+d8) + (d3+d6+d9) = 0 mod 10."""
    if len(digits) != 9 or not digits.isdigit():
        return False
    d = [int(c) for c in digits]
    return (3 * (d[0] + d[3] + d[6]) + 7 * (d[1] + d[4] + d[7]) + (d[2] + d[5] + d[8])) % 10 == 0


def _next_nonblank(lines, start, window=4):
    """PDF text extraction often puts a label and its value on SEPARATE
    lines (e.g. 'Account Number:' / blank / '9825039777', each its own
    line) -- a same-line-only regex misses this, so look forward a few
    non-blank lines instead of just the current one."""
    found = 0
    for j in range(start, min(start + window, len(lines))):
        if lines[j].strip():
            found += 1
            yield j, lines[j]
            if found >= 2:  # label line itself + up to one value line
                return


def scan_page_text(text: str):
    """Returns a list of (line_index, kind, matched_value, context)."""
    hits = []
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        for m in SSN.finditer(line):
            hits.append((idx, "ssn", m.group(), line.strip()[:100]))
        for m in CARD_CANDIDATE.finditer(line):
            digits = re.sub(r"[ -]", "", m.group())
            if 13 <= len(digits) <= 19 and _luhn_ok(digits):
                hits.append((idx, "card-number", m.group().strip(), line.strip()[:100]))
        if ROUTING_LABEL.search(line):
            for j, cand in _next_nonblank(lines, idx + 1):
                m = BARE_9_DIGIT.match(cand)
                if m:
                    note = "" if _aba_ok(m.group(1)) else " (checksum fails; may not be a routing number)"
                    hits.append((j, "routing-number", m.group(1), f"{line.strip()[:50]} -> {cand.strip()}{note}"))
        if ACCOUNT_LABEL.search(line):
            for j, cand in _next_nonblank(lines, idx + 1):
                m = BARE_ACCOUNT_DIGITS.match(cand)
                if m:
                    hits.append((j, "account-number", m.group(1), f"{line.strip()[:50]} -> {cand.strip()}"))
    return hits


def scan_document(doc: fitz.Document):
    """Returns a list of dicts: {page, kind, value, rect, context}.
    `rects` lists every place the value was located on the page (via
    search_for); `rect` is the first of them, or None when it could not
    be located -- callers (e.g. the UI's
    "mark for redaction" action) should handle a missing rect instead
    of assuming one always exists. A page that extracts 0 characters
    is reported as its own {"page": n, "kind": "unscannable", ...} entry
    rather than silently producing zero hits -- an image-only page is
    NOT the same claim as "checked, nothing sensitive found"."""
    results = []
    for page_num in range(doc.page_count):
        page = doc[page_num]
        text = page.get_text()
        if not text.strip():
            results.append(
                {
                    "page": page_num,
                    "kind": "unscannable",
                    "value": None,
                    "rect": None,
                    "context": "page has no extractable text (image-only? needs OCR, out of v1)",
                }
            )
            continue
        # One hit per distinct (kind, value) on a page, carrying EVERY
        # place the value appears; the same value on three lines is one
        # finding with three rects, not three findings sharing one rect.
        merged = {}
        for _lineidx, kind, value, context in scan_page_text(text):
            if (kind, value) in merged:
                continue
            rects = list(page.search_for(value))
            merged[(kind, value)] = {
                "page": page_num,
                "kind": kind,
                "value": value,
                "rect": rects[0] if rects else None,
                "rects": rects,
                "context": context,
            }
        results.extend(merged.values())
    return results


def scan_directory(dir_path: str, pattern="*.pdf"):
    """Batch mode: returns {filename: [scan_document results]} for every
    PDF with at least one hit (including unscannable pages) -- files
    with nothing found at all are omitted."""
    import pathlib

    root = pathlib.Path(dir_path)
    out = {}
    for p in sorted(root.glob(pattern)):
        try:
            doc = fitz.open(str(p))
        except Exception as e:
            out[p.name] = [{"page": None, "kind": "could-not-open", "value": None, "rect": None, "context": str(e)}]
            continue
        hits = scan_document(doc)
        doc.close()
        if hits:
            out[p.name] = hits
    return out
