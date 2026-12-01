#!/usr/bin/env python3
"""Print a paper's pages as numbered paragraphs, so reading help can quote and cite exact places.

PDF text comes out as visual lines: words stuck together, end-of-line hyphens, two columns. This
rebuilds paragraphs and headings in reading order and labels each one [p<page>¶<n>], for example
[p3¶2]. Use the labels when explaining or translating: the reader can find the place on the page,
and an answer that cannot point to a label is not grounded in the paper.

The original text is never rewritten (only line breaks and end-of-line hyphens are joined).

Text extraction uses the first library available: PyMuPDF, pypdf, pdfplumber, then the pdftotext
command (Poppler). Install one with `python -m pip install pymupdf` if none is found.

Examples:
    python paper_text.py paper.pdf --pages 1-2
    python paper_text.py --arxiv 2605.23497v2 --pages 3      # downloads to <vault>/00_inbox/pdfs/ first
    python paper_text.py paper.pdf --pages 4 --json
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import helper_paper_config as cfg  # noqa: E402

MAX_SEGMENT = 1600
SENTENCE_END = re.compile(r'[.!?。！？;；)\]”"’]$')
NUMBERED_HEADING = re.compile(r'\d+(?:\.\d+)*\.?\s+[A-Z][^.!?。]{0,60}')
TITLE_LINE = re.compile(r'[A-Z][^.!?。,;]{0,70}')
KNOWN_HEADINGS = {'abstract', 'introduction', 'references', 'acknowledgments', 'acknowledgements', 'appendix',
                  'conclusion', 'conclusions', 'limitations', 'related work', 'discussion', 'background',
                  'method', 'methods', 'methodology', 'experiments', 'results', 'evaluation'}
ARXIV = re.compile(r'(\d{4}\.\d{4,5})(v\d+)?')
# "Abstract. In this paper ..." on one line: the heading and the paragraph that follows it.
INLINE_HEADING = re.compile(r'^(Abstract|Keywords|Index Terms)\s*[.:—–-]\s*(\S.*)$', re.I)


def is_heading(line: str, after_paragraph: bool) -> bool:
    words = line.split()
    if line.lower().rstrip(':：') in KNOWN_HEADINGS:
        return True
    if len(words) <= 7 and NUMBERED_HEADING.fullmatch(line) and not SENTENCE_END.search(line):
        return True
    # A Title Case line counts only after a paragraph has ended, so a wrapped body line stays put.
    return after_paragraph and len(words) <= 9 and bool(TITLE_LINE.fullmatch(line)) and line.istitle()


def join(current: str, line: str) -> str:
    if not current:
        return line
    if current.endswith('-') and len(current) > 1 and current[-2].isalpha() and line[:1].islower():
        return current[:-1] + line
    if current.endswith(('-', '/', '‐', '–')):
        return current + line
    return current + ' ' + line


def segments(text: str) -> list[tuple[str, bool]]:
    """(paragraph, is_heading) in source order, each at most MAX_SEGMENT characters."""
    lines = [line.strip() for line in str(text).replace('\r\n', '\n').replace('\r', '\n').split('\n')]
    widths = sorted(len(line) for line in lines if len(line) >= 25)
    full = widths[int(len(widths) * 0.75)] if widths else 80
    paragraphs: list[tuple[str, bool]] = []
    current = ''
    for line in lines:
        if not line:
            if current:
                paragraphs.append((current, False))
            current = ''
            continue
        inline = INLINE_HEADING.match(line)
        if inline:
            if current:
                paragraphs.append((current, False))
            paragraphs.append((inline.group(1), True))
            current = inline.group(2)
            continue
        if is_heading(line, not current or bool(SENTENCE_END.search(current))):
            if current:
                paragraphs.append((current, False))
            paragraphs.append((line, True))
            current = ''
            continue
        current = join(current, line)
        if SENTENCE_END.search(line) and len(line) < full * 0.82:
            paragraphs.append((current, False))
            current = ''
    if current:
        paragraphs.append((current, False))
    result: list[tuple[str, bool]] = []
    for paragraph, heading in paragraphs:
        paragraph = paragraph.strip()
        while len(paragraph) > MAX_SEGMENT:
            cut = max(paragraph.rfind('. ', 0, MAX_SEGMENT), paragraph.rfind('。', 0, MAX_SEGMENT))
            if cut < MAX_SEGMENT // 3:
                cut = paragraph.rfind(' ', 0, MAX_SEGMENT)
            if cut <= 0:
                cut = MAX_SEGMENT - 1
            result.append((paragraph[:cut + 1].strip(), False))
            paragraph = paragraph[cut + 1:].strip()
        if paragraph:
            result.append((paragraph, heading))
    return result


def page_texts(pdf: Path, pages: list[int]) -> tuple[dict[int, str], int, str]:
    """{page: text}, total page count, and the extractor used."""
    try:
        import pymupdf  # type: ignore
    except ImportError:
        try:
            import fitz as pymupdf  # type: ignore
        except ImportError:
            pymupdf = None
    if pymupdf is not None:
        with pymupdf.open(pdf) as doc:
            return {p: doc[p - 1].get_text() for p in pages if 1 <= p <= doc.page_count}, doc.page_count, 'pymupdf'
    try:
        from pypdf import PdfReader  # type: ignore
        reader = PdfReader(str(pdf))
        total = len(reader.pages)
        return {p: reader.pages[p - 1].extract_text() or '' for p in pages if 1 <= p <= total}, total, 'pypdf'
    except ImportError:
        pass
    try:
        import pdfplumber  # type: ignore
        with pdfplumber.open(pdf) as doc:
            total = len(doc.pages)
            return {p: doc.pages[p - 1].extract_text() or '' for p in pages if 1 <= p <= total}, total, 'pdfplumber'
    except ImportError:
        pass
    tool = shutil.which('pdftotext')
    if tool:
        info = shutil.which('pdfinfo')
        total = 0
        if info:
            out = subprocess.run([info, str(pdf)], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
            match = re.search(r'^Pages:\s+(\d+)', out, re.M)
            total = int(match.group(1)) if match else 0
        texts = {}
        for p in pages:
            run = subprocess.run([tool, '-f', str(p), '-l', str(p), '-enc', 'UTF-8', str(pdf), '-'],
                                 capture_output=True, text=True, encoding='utf-8', errors='replace')
            if run.returncode == 0:
                texts[p] = run.stdout
        return texts, total or max(texts, default=0), 'pdftotext'
    raise RuntimeError('No PDF text extractor found. Install one: python -m pip install pymupdf')


def parse_pages(spec: str) -> list[int]:
    pages: list[int] = []
    for part in spec.split(','):
        part = part.strip()
        if '-' in part:
            start, end = (int(x) for x in part.split('-', 1))
            pages.extend(range(start, end + 1))
        elif part:
            pages.append(int(part))
    if not pages or min(pages) < 1 or len(pages) > 50:
        raise ValueError('pages must be 1-based, at most 50 at a time, e.g. "1-3" or "2,5"')
    return sorted(set(pages))


def download_arxiv(arxiv_id: str, vault: Path) -> Path:
    match = ARXIV.fullmatch(arxiv_id.strip())
    if not match:
        raise ValueError('arXiv id looks like 2605.23497 or 2605.23497v2')
    target = vault / '00_inbox' / 'pdfs' / f'{arxiv_id}.pdf'
    if target.is_file() and target.read_bytes()[:5] == b'%PDF-':
        return target
    request = urllib.request.Request(f'https://arxiv.org/pdf/{arxiv_id}', headers={'User-Agent': 'helper-paper/2.0'})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read(80 * 1024 * 1024)
    if data[:5] != b'%PDF-':
        raise ValueError('arXiv did not return a PDF')
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix('.part')
    partial.write_bytes(data)
    partial.replace(target)
    return target


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('pdf', nargs='?', help='path to a PDF')
    parser.add_argument('--arxiv', help='arXiv id to download into the vault when no PDF path is given')
    parser.add_argument('--pages', default='1', help='pages to print, e.g. 1-3 or 2,5 (default 1)')
    parser.add_argument('--vault', help='paper vault root, for --arxiv downloads')
    parser.add_argument('--json', action='store_true', help='print JSON instead of Markdown')
    args = parser.parse_args(argv)
    if bool(args.pdf) == bool(args.arxiv):
        parser.error('give either a PDF path or --arxiv')
    try:
        pages = parse_pages(args.pages)
        pdf = Path(args.pdf) if args.pdf else download_arxiv(args.arxiv, cfg.resolve_vault_root(args.vault))
        if not pdf.is_file():
            parser.error(f'PDF not found: {pdf}')
        texts, total, extractor = page_texts(pdf, pages)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f'[FAIL] {type(exc).__name__}: {exc}', file=sys.stderr)
        return 2
    output = {'pdf': str(pdf), 'pages_total': total, 'extractor': extractor, 'pages': []}
    for page in pages:
        if page not in texts:
            output['pages'].append({'page': page, 'paragraphs': [], 'note': 'page out of range'})
            continue
        paragraphs = [{'id': f'p{page}¶{n}', 'heading': heading, 'text': text}
                      for n, (text, heading) in enumerate(segments(texts[page]), 1)]
        note = '' if paragraphs else 'no extractable text (scanned page or figure); read the PDF image'
        output['pages'].append({'page': page, 'paragraphs': paragraphs, 'note': note})
    if args.json:
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return 0
    print(f'<!-- {pdf.name} · {total} pages · {extractor} -->')
    for page in output['pages']:
        print(f'\n### 第 {page["page"]} 页')
        if page['note']:
            print(f'\n（{page["note"]}）')
        for item in page['paragraphs']:
            text = f'**{item["text"]}**' if item['heading'] else item['text']
            print(f'\n[{item["id"]}] {text}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
