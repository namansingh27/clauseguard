"""Load contracts (PDF, DOCX, TXT) and split them into paragraphs that keep
their character offsets in the original text, so every finding can point back
to the exact place in the document."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

MIN_CHARS = 150    # merge fragments shorter than this into the next one
MAX_CHARS = 1500   # split paragraphs longer than this


@dataclass
class Paragraph:
    idx: int
    start: int
    end: int
    text: str  # whitespace normalised text used by models
    page: int | None = None


@dataclass
class Document:
    name: str
    text: str
    page_starts: list[int] = field(default_factory=list)  # char offset where each page starts

    def page_of(self, offset: int) -> int | None:
        if not self.page_starts:
            return None
        page = 1
        for i, s in enumerate(self.page_starts):
            if offset >= s:
                page = i + 1
        return page


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- loaders
def load_document(name: str, data: bytes) -> Document:
    low = name.lower()
    if low.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        parts, starts, pos = [], [], 0
        for p in reader.pages:
            t = (p.extract_text() or "") + "\n\n"
            starts.append(pos)
            parts.append(t)
            pos += len(t)
        return Document(name, "".join(parts), starts)
    if low.endswith(".docx"):
        import docx

        d = docx.Document(io.BytesIO(data))
        return Document(name, "\n\n".join(p.text for p in d.paragraphs))
    return Document(name, data.decode("utf-8", errors="ignore"))


# ---------------------------------------------------------------- splitter
def _raw_blocks(text: str):
    """Yield (start, end) for blocks separated by blank lines (or single newlines
    when the text has no blank lines, as in some PDF extractions)."""
    sep = r"\n\s*\n" if re.search(r"\n\s*\n", text) else r"\n"
    pos = 0
    for m in re.finditer(sep, text):
        if text[pos:m.start()].strip():
            yield pos, m.start()
        pos = m.end()
    if text[pos:].strip():
        yield pos, len(text)


def _split_long(text: str, s: int, e: int):
    """Split a long block at sentence ends, keeping offsets."""
    cur = s
    while e - cur > MAX_CHARS:
        window = text[cur:cur + MAX_CHARS]
        cut = max(window.rfind(". "), window.rfind("; "))
        cut = cut + 2 if cut > MAX_CHARS // 3 else MAX_CHARS
        yield cur, cur + cut
        cur += cut
    if text[cur:e].strip():
        yield cur, e


LINE_BREAK_RE = re.compile(
    r"(?<=[.:;])[ \t]*\n(?=\s*\S)"                      # line ends a sentence
    r"|\n(?=[ \t]*(\d+(\.\d+)*\.?\s+[A-Z(]|\(?[a-z]\)\s|[A-Z][A-Z ,&-]{4,}\s*$))",  # next line is a heading or item
    re.M)


def _blocks(text: str, resplit_above: int = MAX_CHARS):
    """Blank-line blocks; very long blocks (typical of PDF pages) are split
    again at line breaks that end a sentence or start a numbered heading."""
    for s, e in _raw_blocks(text):
        if e - s <= resplit_above or "\n" not in text[s:e]:
            yield s, e
            continue
        pos = s
        for m in LINE_BREAK_RE.finditer(text, s, e):
            if text[pos:m.start()].strip():
                yield pos, m.start()
            pos = m.end()
        if text[pos:e].strip():
            yield pos, e


def split_paragraphs(doc: Document) -> list[Paragraph]:
    text = doc.text
    merged: list[list[int]] = []
    buf = None
    # PDF text has no reliable blank lines, so re-split shorter blocks too
    for s, e in _blocks(text, 600 if doc.page_starts else MAX_CHARS):
        if buf is None:
            buf = [s, e]
        else:
            buf[1] = e
        if len(norm(text[buf[0]:buf[1]])) >= MIN_CHARS:
            merged.append(buf)
            buf = None
    if buf is not None:
        if merged and len(norm(text[buf[0]:buf[1]])) < MIN_CHARS:
            merged[-1][1] = buf[1]
        else:
            merged.append(buf)

    out: list[Paragraph] = []
    for s, e in merged:
        for s2, e2 in _split_long(text, s, e):
            t = norm(text[s2:e2])
            if t:
                out.append(Paragraph(len(out), s2, e2, t, doc.page_of(s2)))
    return out


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.;:])\s+(?=[A-Z(\"]|\d+(?:\.\d+)+\s)", text)
    return [p.strip() for p in parts if len(p.strip()) > 20] or [text]
