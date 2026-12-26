"""Mô hình dữ liệu dùng chung giữa các tầng.

Tầng ``pdf`` tạo ra các đối tượng này, tầng ``services`` gói chúng thành
``Answer``, tầng ``ui`` chỉ việc hiển thị. Tất cả đều bất biến và không phụ
thuộc PyMuPDF hay Streamlit, nên kiểm thử và lưu vào session đều an toàn.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path
from typing import Any

# --------------------------------------------------------------------------- #
# Cấu trúc tài liệu
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Heading:
    """Một tiêu đề có đánh số trong tài liệu, ví dụ ``III.2. Chunking``."""

    section_id: str
    title: str
    page_index: int
    y0: float
    #: Tiêu đề được in đậm hoặc cỡ chữ lớn hơn thân bài.
    styled: bool = False

    @property
    def page(self) -> int:
        return self.page_index + 1

    @property
    def level(self) -> int:
        """Cấp của mục: ``III`` → 1, ``III.2`` → 2."""
        return self.section_id.count(".") + 1 if self.section_id else 1


@dataclass(frozen=True)
class SectionRange:
    """Vùng của một mục: từ tiêu đề của nó đến ngay trước tiêu đề kế tiếp."""

    title: str
    section_id: str
    start_page: int
    start_y: float
    end_page: int
    #: ``None`` nghĩa là mục kéo dài đến hết trang cuối.
    end_y: float | None = None


@dataclass(frozen=True)
class TocEntry:
    """Một dòng của mục lục: tên mục, nhãn trang (nếu có) và cấp của mục."""

    title: str
    page: str = ""
    level: int = 1


@dataclass(frozen=True)
class DocumentOutline:
    """Tóm tắt cấu trúc của một tài liệu, dùng cho thanh bên và gợi ý câu hỏi."""

    page_count: int
    headings: tuple[Heading, ...] = ()
    figure_numbers: tuple[int, ...] = ()
    has_toc_page: bool = False
    has_text_layer: bool = True

    def suggested_queries(self, limit: int = 4) -> list[str]:
        """Gợi ý câu hỏi rút ra từ chính tài liệu (không cố định theo một tệp nào)."""
        suggestions = [heading.title for heading in self.headings[: max(limit - 2, 1)]]
        if self.has_toc_page or self.headings:
            suggestions.append("Mục lục")
        if self.figure_numbers:
            suggestions.append(f"Hình {self.figure_numbers[0]}")
        return suggestions[:limit]


# --------------------------------------------------------------------------- #
# Nội dung trích xuất
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class TextBlock:
    """Một đoạn văn bản. ``role``: ``heading`` | ``strong`` | ``body``."""

    text: str
    page: int
    role: str = "body"
    type: str = "text"


@dataclass(frozen=True)
class ImageBlock:
    """Một vùng của trang được cắt thành ảnh. ``role``: ``figure`` | ``code`` | ``callout``."""

    image_path: str
    page: int
    caption: str = ""
    role: str = "figure"
    #: Bề rộng vùng cắt tính theo point PDF, dùng để hiển thị đúng tỉ lệ.
    width_pt: float = 0.0
    #: Văn bản nằm trong ảnh (mã nguồn giữ nguyên thụt lề) — để sao chép và
    #: làm nội dung thay thế cho người không xem được ảnh.
    alt_text: str = ""
    type: str = "image"


ContentBlock = TextBlock | ImageBlock


@dataclass(frozen=True)
class SectionContent:
    """Nội dung một mục, các khối xếp đúng thứ tự xuất hiện trong PDF."""

    title: str
    range: SectionRange
    blocks: tuple[ContentBlock, ...] = ()
    copy_text: str = ""

    @property
    def page_span(self) -> tuple[int, int]:
        """Trang đầu và trang cuối (đánh số từ 1) thực sự có nội dung."""
        pages = [block.page for block in self.blocks]
        if not pages:
            return self.range.start_page + 1, self.range.start_page + 1
        return min(pages), max(pages)

    def count(self, block_type: str) -> int:
        return sum(1 for block in self.blocks if block.type == block_type)


@dataclass(frozen=True)
class Figure:
    """Một hình minh hoạ tìm theo số thứ tự (``Hình 2``)."""

    number: int
    page: int
    caption: str
    image_path: str
    width_pt: float = 0.0


@dataclass(frozen=True)
class SearchHit:
    """Một đoạn văn khớp với câu hỏi khi tìm theo nội dung."""

    #: Trích đoạn để hiển thị (đã rút gọn quanh các từ khớp).
    text: str
    page: int
    #: Tên mục chứa đoạn này; rỗng nếu đoạn đứng trước tiêu đề đầu tiên.
    section: str = ""
    #: Tiêu đề phụ đứng trên đoạn này trong mục ("Phím tắt"), nếu có.
    label: str = ""
    #: Điểm xếp hạng — chỉ có ý nghĩa khi so các kết quả của cùng một câu hỏi.
    score: float = 0.0
    #: Vị trí ``(đầu, cuối)`` trong ``text`` của những từ cần tô sáng.
    spans: tuple[tuple[int, int], ...] = ()
    #: Vị trí ``(đầu, cuối)`` của câu gần nghĩa câu hỏi nhất, khi đoạn có nhiều câu.
    focus: tuple[int, int] | None = None
    #: Các từ của câu hỏi (dạng không dấu) có mặt trong đoạn.
    terms: tuple[str, ...] = ()


# --------------------------------------------------------------------------- #
# Câu trả lời
# --------------------------------------------------------------------------- #


class AnswerKind(str, Enum):
    MESSAGE = "message"
    SECTION = "section"
    FIGURE = "figure"
    TOC = "toc"
    OUTLINE = "outline"
    SEARCH = "search"


@dataclass(frozen=True)
class Answer:
    """Kết quả của một câu hỏi — đủ thông tin để giao diện hiển thị."""

    kind: AnswerKind
    query: str = ""
    message: str = ""
    section: SectionContent | None = None
    figure: Figure | None = None
    #: Các dòng mục lục (``TOC``: chép từ trang mục lục; ``OUTLINE``: dựng từ tiêu đề).
    toc: tuple[TocEntry, ...] = ()
    #: Các đoạn khớp khi tìm theo nội dung (``SEARCH``), điểm cao đứng trước.
    hits: tuple[SearchHit, ...] = ()
    #: Câu hỏi như khi nói chuyện, không phải vài từ khoá.
    is_question: bool = False
    #: ``False``: đoạn đứng đầu quá xa câu hỏi, có thể tài liệu không nói về điều đó.
    sure: bool = True
    #: ``True``: kết quả tìm theo cả nghĩa; ``False``: chỉ so theo chữ.
    by_meaning: bool = False
    #: Câu đã dùng để tìm, nếu ứng dụng phải trả dấu hay sửa chữ gõ sai.
    corrected: str = ""
    #: Câu hỏi thay thế, dùng khi không tìm thấy đúng mục.
    suggestions: tuple[str, ...] = ()

    @property
    def found(self) -> bool:
        return self.kind is not AnswerKind.MESSAGE

    def to_debug_dict(self) -> dict[str, Any]:
        """Dạng JSON gọn để hiện trong khung thông tin kỹ thuật.

        Ảnh chỉ được ghi bằng tên tệp: đường dẫn tuyệt đối trên máy chủ không giúp
        gì cho việc tìm lỗi mà lại để lộ cấu trúc thư mục của máy chủ.
        """
        data = asdict(self)
        data["kind"] = self.kind.value
        section = data.get("section")
        if section:
            section.pop("copy_text", None)
            for block in section["blocks"]:
                for key in ("text", "alt_text"):
                    if len(block.get(key, "")) > 160:
                        block[key] = block[key][:160] + "…"
                if "image_path" in block:
                    block["image_path"] = Path(block["image_path"]).name
        figure = data.get("figure")
        if figure:
            figure["image_path"] = Path(figure["image_path"]).name
        for hit in data.get("hits", ()):
            hit.pop("spans", None)
        if self.kind is not AnswerKind.SEARCH:  # các cờ này chỉ nói về kết quả tìm theo nội dung
            for key in ("is_question", "sure", "by_meaning"):
                data.pop(key)
        return {key: value for key, value in data.items() if value not in (None, "", (), [])}
