"""Tìm hình minh hoạ theo số thứ tự: "Hình 2", "Figure 3"."""

from __future__ import annotations

import re
from pathlib import Path

from ..models import Figure
from .backend import pymupdf
from .document import PageBlock, PdfDocument

#: Ảnh nằm phía trên chú thích trong khoảng này được coi là hình của chú thích.
IMAGE_MAX_GAP = 100.0
#: Hình vẽ bằng nét (vector) không có khối ảnh: cắt một dải phía trên chú thích.
FALLBACK_BAND_HEIGHT = 280.0
MIN_BAND_HEIGHT = 24.0
#: Đoạn văn rộng hơn 60 % cột chữ là thân bài, không phải nhãn bên trong hình.
BODY_WIDTH_RATIO = 0.6

_LABEL = r"(?:Hình|Hinh|Figure|Fig\.?)"
_CAPTION_START = re.compile(rf"^\s*{_LABEL}\s*(\d+)\s*[:.\-–]", re.I)


def list_figure_numbers(doc: PdfDocument) -> list[int]:
    """Số thứ tự của mọi hình có chú thích trong tài liệu, tăng dần."""
    numbers: set[int] = set()
    for page_index in range(doc.page_count):
        if doc.is_toc_page(page_index):
            continue  # danh mục hình chỉ nhắc lại chú thích
        for block in doc.blocks(page_index):
            match = _CAPTION_START.match(block.text) if block.is_text else None
            if match:
                numbers.add(int(match.group(1)))
    return sorted(numbers)


def find_figure(
    doc: PdfDocument,
    number: int,
    image_dir: str | Path,
    *,
    zoom: float = 2.0,
) -> Figure | None:
    """Cắt hình số ``number`` thành ảnh; ``None`` nếu tài liệu không có hình đó."""
    located = _locate_caption(doc, number)
    if located is None:
        return None
    page_index, caption = located

    blocks = doc.blocks(page_index)
    region = _image_above(blocks, caption) or _band_above(doc, blocks, caption)

    out_path = Path(image_dir) / f"figure_{number}_p{page_index + 1}.png"
    clip = doc.crop(page_index, region, out_path, zoom=zoom)
    return Figure(
        number=number,
        page=page_index + 1,
        caption=" ".join(caption.text.split()),
        image_path=str(out_path),
        width_pt=clip.width,
    )


# --------------------------------------------------------------------------- #
# Nội bộ
# --------------------------------------------------------------------------- #


def _locate_caption(doc: PdfDocument, number: int) -> tuple[int, PageBlock] | None:
    """Khối chú thích của hình: ưu tiên khối mở đầu bằng nhãn "Hình N:".

    Nếu không có, chấp nhận nhãn nằm giữa một khối (chú thích bị gộp với chữ
    khác) — kém chắc chắn hơn vì có thể chỉ là một câu nhắc tới hình.
    """
    anywhere = re.compile(rf"{_LABEL}\s*{number}\s*[:.\-–]\s*\S", re.I)
    fallback: tuple[int, PageBlock] | None = None
    for page_index in range(doc.page_count):
        if doc.is_toc_page(page_index):
            continue
        for block in doc.blocks(page_index):
            if not block.is_text:
                continue
            match = _CAPTION_START.match(block.text)
            if match and int(match.group(1)) == number:
                return page_index, block
            if fallback is None and anywhere.search(block.text):
                fallback = (page_index, block)
    return fallback


def _image_above(blocks: list[PageBlock], caption: PageBlock) -> pymupdf.Rect | None:
    """Khối ảnh gần nhất nằm ngay phía trên chú thích."""
    candidates = [block for block in blocks if block.is_image and 0 <= caption.rect.y0 - block.rect.y1 <= IMAGE_MAX_GAP]
    if not candidates:
        return None
    return pymupdf.Rect(max(candidates, key=lambda block: block.rect.y1).rect)


def _band_above(doc: PdfDocument, blocks: list[PageBlock], caption: PageBlock) -> pymupdf.Rect:
    """Dải trang phía trên chú thích, tính từ đoạn thân bài gần nhất trở xuống."""
    page = doc.page_rect(caption.page_index)
    left = min((block.rect.x0 for block in blocks), default=page.x0)
    right = max((block.rect.x1 for block in blocks), default=page.x1)
    bottom = caption.rect.y0
    top = max(page.y0, bottom - FALLBACK_BAND_HEIGHT)

    column_width = right - left
    for block in blocks:
        is_body = block.is_text and block.rect.width >= BODY_WIDTH_RATIO * column_width
        if is_body and top < block.rect.y1 <= bottom:
            top = block.rect.y1

    if bottom - top < MIN_BAND_HEIGHT:  # chú thích nằm sát đoạn văn: giữ dải mặc định
        top = max(page.y0, bottom - FALLBACK_BAND_HEIGHT)
    return pymupdf.Rect(left, top, right, bottom)
