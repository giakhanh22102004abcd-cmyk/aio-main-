"""Dựng nội dung một mục theo đúng thứ tự trong PDF: văn bản → hình/mã/khung → văn bản.

Văn bản thường được giữ dạng chữ (đọc, tìm, sao chép được). Những thứ mà trích
xuất chữ sẽ làm hỏng bố cục — hình, khung mã có đánh số dòng, khung ghi chú —
được cắt nguyên vùng thành ảnh, kèm văn bản thay thế để vẫn sao chép được.
"""

from __future__ import annotations

import contextlib
import statistics
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

from ..models import ContentBlock, Heading, ImageBlock, SectionContent, SectionRange, TextBlock
from .backend import pymupdf
from .classify import (
    is_bullet,
    is_callout_title,
    is_caption,
    is_code_block,
    is_code_panel_title,
    is_numbered_line,
)
from .document import PageBlock, PdfDocument
from .headings import should_end_section
from .sections import primary_headings

# Khoảng cách tính bằng point PDF. Hai ngưỡng toạ độ x được tinh chỉnh cho mẫu
# tài liệu AI VIET NAM (lề trái 72 pt).
CAPTION_MAX_GAP = 90.0  # chú thích nằm cách đáy hình tối đa chừng này
PANEL_CONTINUATION_GAP = 16.0  # dòng nối tiếp trong khung mã
PANEL_MAX_INDENT_X = 135.0  # dòng nối tiếp phải bắt đầu bên trái toạ độ này
CALLOUT_MAX_GAP = 60.0  # khoảng trống tối đa giữa các đoạn trong khung ghi chú
CALLOUT_BODY_MIN_X = 70.0  # thân khung ghi chú bắt đầu từ toạ độ này trở đi
STRONG_MAX_LENGTH = 120  # đoạn in đậm ngắn hơn mức này được coi là tiêu đề phụ
MIN_WIDTH_SAMPLE = 4  # hàng mã ngắn hơn mức này không dùng để đo bề rộng ký tự

#: (khối đang xét, khoảng cách tới đáy nhóm, nhóm đã có thành viên chưa) → nhận?
_Accept = Callable[[PageBlock, float, bool], bool]


def build_section_content(
    doc: PdfDocument,
    section: SectionRange,
    image_dir: str | Path,
    *,
    headings: Sequence[Heading],
    zoom: float = 2.0,
) -> SectionContent:
    """Duyệt các khối của mục và trả về chuỗi khối văn bản/ảnh đan xen."""
    builder = _SectionBuilder(doc, Path(image_dir), zoom)
    blocks = doc.blocks_in_range(section)
    heading_ids = {_key(h.page_index, h.y0): h.section_id for h in primary_headings(headings)}

    def is_heading(block: PageBlock) -> bool:
        return _key(block.page_index, block.rect.y0) in heading_ids

    consumed: set[int] = set()
    for index, block in enumerate(blocks):
        if index in consumed:
            continue

        # Hình: cắt riêng phần ảnh; chú thích ngay bên dưới được giữ dạng chữ.
        if block.is_image:
            caption = ""
            follower = _next_on_page(blocks, index)
            if (
                follower is not None
                and blocks[follower].is_text
                and is_caption(blocks[follower].text)
                and blocks[follower].rect.y0 - block.rect.y1 < CAPTION_MAX_GAP
            ):
                caption = " ".join(blocks[follower].text.split())
                consumed.add(follower)
            builder.add_figure(block, caption)
            continue

        # Tiêu đề: của chính mục này, hoặc của mục kế tiếp (thì dừng lại).
        if is_heading(block):
            heading_id = heading_ids[_key(block.page_index, block.rect.y0)]
            if builder.has_content and should_end_section(section.section_id, heading_id):
                break
            builder.add_text(block, role="heading")
            continue

        # Khung mã có tiêu đề: cắt tiêu đề cùng các dòng mã bên dưới.
        if is_code_panel_title(block.text):
            members = _collect(blocks, index, is_heading, _accepts_panel_line)
            if members:
                builder.add_code([block, *(blocks[i] for i in members)])
                consumed.update(members)
            else:
                builder.add_text(block)
            continue

        # Các dòng mã liền nhau không có tiêu đề: gom thành một ảnh.
        if is_code_block(block):
            members = _collect(blocks, index, is_heading, _accepts_code_line)
            builder.add_code([block, *(blocks[i] for i in members)])
            consumed.update(members)
            continue

        # Khung ghi chú: cắt tiêu đề cùng phần thân thụt vào bên dưới.
        if is_callout_title(block.text):
            members = _collect(blocks, index, is_heading, _accepts_callout_body)
            builder.add_callout([block, *(blocks[i] for i in members)])
            consumed.update(members)
            continue

        builder.add_text(block)

    return SectionContent(
        title=section.title,
        range=section,
        blocks=tuple(builder.output),
        copy_text="\n\n".join(builder.copy_parts),
    )


def code_text(group: Sequence[PageBlock]) -> str:
    """Văn bản của một khung mã: bỏ số dòng ở lề, dựng lại thụt lề từ toạ độ.

    PDF không lưu khoảng trắng đầu dòng — mỗi dòng mã chỉ đơn giản được đặt lệch
    sang phải. Thụt lề được suy ra bằng cách chia độ lệch đó cho bề rộng một ô
    ký tự của kiểu chữ đơn cách.
    """
    rows = [row for block in group for row in block.rows]
    code_rows = [row for row in rows if row.mono and row.body]
    if not code_rows:
        return "\n".join(row.body or row.text for row in rows)

    measured = [row.advance for row in code_rows if row.advance > 0]
    if measured:
        cell = statistics.median(measured)
    else:  # không đo được từng ký tự: ước lượng từ bề rộng của các hàng đủ dài
        widths = [(row.x1 - row.body_x0) / len(row.body) for row in code_rows if len(row.body) >= MIN_WIDTH_SAMPLE]
        cell = min(widths, default=0.0)
    left = min(row.body_x0 for row in code_rows)

    lines: list[str] = []
    for row in rows:
        if row.mono:
            indent = round((row.body_x0 - left) / cell) if cell > 0 else 0
            lines.append(" " * max(indent, 0) + row.body)
        elif row.text.isdigit():
            lines.append("")  # dòng mã trống: chỉ còn lại số dòng ở lề
        else:
            lines.append(row.text)  # tiêu đề của khung mã
    return "\n".join(lines).strip("\n")


# --------------------------------------------------------------------------- #
# Gom nhóm khối
# --------------------------------------------------------------------------- #


def _collect(
    blocks: Sequence[PageBlock],
    start: int,
    is_heading: Callable[[PageBlock], bool],
    accept: _Accept,
) -> list[int]:
    """Chỉ số các khối văn bản liền sau ``start`` thuộc cùng một nhóm.

    Nhóm luôn dừng ở cuối trang, ở ảnh và ở tiêu đề mục.
    """
    members: list[int] = []
    bottom = blocks[start].rect.y1
    for index in range(start + 1, len(blocks)):
        block = blocks[index]
        if block.page_index != blocks[start].page_index or not block.is_text or is_heading(block):
            break
        if not accept(block, block.rect.y0 - bottom, bool(members)):
            break
        members.append(index)
        bottom = max(bottom, block.rect.y1)
    return members


def _accepts_code_line(block: PageBlock, gap: float, _has_members: bool) -> bool:
    """Dòng mã, hoặc dòng có đánh số nằm sát ngay bên dưới."""
    if is_code_block(block):
        return True
    return is_numbered_line(block.text) and gap < PANEL_CONTINUATION_GAP


def _accepts_panel_line(block: PageBlock, gap: float, has_members: bool) -> bool:
    """Như dòng mã, cộng thêm dòng nối tiếp sát lề trái sau dòng mã đầu tiên."""
    if is_code_block(block) or is_numbered_line(block.text):
        return True
    return (
        has_members
        and gap < PANEL_CONTINUATION_GAP
        and block.rect.x0 < PANEL_MAX_INDENT_X
        and not is_bullet(block.text)
    )


def _accepts_callout_body(block: PageBlock, gap: float, _has_members: bool) -> bool:
    if gap > CALLOUT_MAX_GAP or block.rect.x0 < CALLOUT_BODY_MIN_X:
        return False
    return not (is_code_panel_title(block.text) or is_caption(block.text))


def _next_on_page(blocks: Sequence[PageBlock], index: int) -> int | None:
    follower = index + 1
    if follower < len(blocks) and blocks[follower].page_index == blocks[index].page_index:
        return follower
    return None


def _key(page_index: int, y0: float) -> tuple[int, float]:
    return page_index, round(y0, 1)


# --------------------------------------------------------------------------- #
# Ghi kết quả
# --------------------------------------------------------------------------- #


class _SectionBuilder:
    """Tích luỹ các khối kết quả và cắt ảnh vào thư mục của truy vấn."""

    def __init__(self, doc: PdfDocument, image_dir: Path, zoom: float) -> None:
        self.output: list[ContentBlock] = []
        self.copy_parts: list[str] = []
        self._doc = doc
        self._dir = image_dir
        self._zoom = zoom
        self._image_count = 0
        #: Khung mã vừa ghi, để nối với phần tiếp theo ở đầu trang sau.
        self._open_code: list[PageBlock] | None = None

        image_dir.mkdir(parents=True, exist_ok=True)
        for stale in image_dir.glob("*.png"):
            with contextlib.suppress(OSError):  # tệp đang mở ở nơi khác: sẽ bị ghi đè khi cắt lại
                stale.unlink()

    @property
    def has_content(self) -> bool:
        return bool(self.output)

    def add_text(self, block: PageBlock, role: str = "") -> None:
        if not block.text:
            return
        if not role:
            is_strong = block.bold and len(block.text) <= STRONG_MAX_LENGTH and not is_bullet(block.text)
            role = "strong" if is_strong else "body"
        text = " ".join(block.text.split()) if role == "heading" else block.text
        self.output.append(TextBlock(text=text, page=block.page, role=role))
        self.copy_parts.append(text)
        self._open_code = None

    def add_figure(self, block: PageBlock, caption: str) -> None:
        self.output.append(self._crop(block.page_index, block.rect, "figure", caption=caption, alt_text=caption))
        if caption:
            self.copy_parts.append(caption)
        self._open_code = None

    def add_callout(self, group: Sequence[PageBlock]) -> None:
        text = "\n".join(block.text for block in group)
        self.output.append(self._crop_group(group, "callout", text))
        self.copy_parts.append(text)
        self._open_code = None

    def add_code(self, group: Sequence[PageBlock]) -> None:
        """Ghi một khung mã; nếu nó nối tiếp khung ở cuối trang trước thì gộp văn bản.

        Hai phần vẫn là hai ảnh (mỗi trang một ảnh), nhưng văn bản thay thế được
        dồn về ảnh sau cùng để thụt lề được tính trên toàn bộ đoạn mã.
        """
        previous = self._open_code
        continues = (
            previous is not None
            and previous[-1].page_index == group[0].page_index - 1
            and isinstance(self.output[-1], ImageBlock)
        )
        if continues:
            group_for_text = [*previous, *group]
            self.output[-1] = replace(self.output[-1], alt_text="")
            self.copy_parts.pop()
        else:
            group_for_text = list(group)

        text = code_text(group_for_text)
        self.output.append(self._crop_group(group, "code", text))
        self.copy_parts.append(text)
        self._open_code = group_for_text

    # ------------------------------------------------------------ cắt ảnh --

    def _crop_group(self, group: Sequence[PageBlock], role: str, alt_text: str) -> ImageBlock:
        """Cắt vùng bao quanh cả nhóm khối, nới ra trọn khung nền nếu có."""
        union = pymupdf.Rect(group[0].rect)
        for block in group[1:]:
            union |= block.rect
        page_index = group[0].page_index
        region = self._doc.expand_to_panel(page_index, union)
        return self._crop(page_index, region, role, alt_text=alt_text)

    def _crop(
        self,
        page_index: int,
        rect: pymupdf.Rect,
        role: str,
        *,
        caption: str = "",
        alt_text: str = "",
    ) -> ImageBlock:
        self._image_count += 1
        path = self._dir / f"{role}_{self._image_count:02d}_p{page_index + 1}.png"
        clip = self._doc.crop(page_index, rect, path, zoom=self._zoom)
        return ImageBlock(
            image_path=str(path),
            page=page_index + 1,
            caption=caption,
            role=role,
            width_pt=clip.width,
            alt_text=alt_text,
        )
