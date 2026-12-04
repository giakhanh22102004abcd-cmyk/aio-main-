"""Trang mục lục: nhận diện và trích xuất."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from ..models import TocEntry
from .headings import parse_section_id
from .text import clean_display_text, normalize

if TYPE_CHECKING:  # tránh import vòng: document.py dùng looks_like_toc_text
    from .document import PdfDocument

# "III.2. Chunking . . . . . . 7" hoặc "III.2. Chunking ........ 7"
_DOT_LEADER_LINE = re.compile(r"(?:\.\s*){5,}\d+\s*$")
_ENTRY_WITH_PAGE = re.compile(r"^(?P<title>.+?)\s*(?:\.\s*){3,}(?P<page>\d+)\s*$")

MIN_DOT_LEADER_LINES = 5
TOC_TITLE_WINDOW = 500
_TOC_TITLES = {"muc luc", "table of contents", "contents"}


def looks_like_toc_text(page_text: str) -> bool:
    """Trang là mục lục nếu mở đầu bằng chữ "Mục lục" hoặc có nhiều dòng chấm dẫn.

    Chỉ dựa vào mật độ tiêu đề là không đủ: một trang nội dung có nhiều mục con
    (IV, IV.1, IV.2) sẽ bị nhận nhầm và khiến các mục đó không tìm được.
    """
    raw = str(page_text or "")
    if "muc luc" in normalize(raw[:TOC_TITLE_WINDOW]):
        return True
    leader_lines = sum(1 for line in raw.splitlines() if _DOT_LEADER_LINE.search(line))
    return leader_lines >= MIN_DOT_LEADER_LINES


def extract_toc(doc: PdfDocument) -> list[TocEntry]:
    """Các dòng của trang mục lục, theo thứ tự in; rỗng nếu tài liệu không có."""
    entries: list[TocEntry] = []
    for page_index in range(doc.page_count):
        if not doc.is_toc_page(page_index):
            continue
        for block in doc.blocks(page_index):
            for row in block.rows:
                entry = parse_toc_line(row.text)
                if entry is not None:
                    entries.append(entry)
    return entries


def parse_toc_line(line: str) -> TocEntry | None:
    """Tách một dòng mục lục thành tên mục và số trang.

    >>> parse_toc_line("III.2. Chunking . . . . . . . 7")
    TocEntry(title='III.2. Chunking', page='7', level=2)
    """
    text = " ".join(str(line or "").split())
    match = _ENTRY_WITH_PAGE.match(text)
    title = clean_display_text(match.group("title") if match else text)
    if not title or normalize(title) in _TOC_TITLES:
        return None  # dòng trống, hoặc chính chữ "Mục lục" ở đầu trang
    section_id = parse_section_id(title)
    return TocEntry(
        title=title,
        page=match.group("page") if match else "",
        level=section_id.count(".") + 1 if section_id else 1,
    )
