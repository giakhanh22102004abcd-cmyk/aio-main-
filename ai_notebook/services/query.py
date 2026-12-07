"""Trả lời câu hỏi của người dùng trên một tài liệu PDF.

Đây là điểm vào duy nhất mà giao diện cần gọi. Mỗi câu hỏi thuộc một trong bốn
loại — mục lục, hình, một mục theo tiêu đề, hoặc tìm theo nội dung — và luôn cho
ra một ``Answer``, kể cả khi không tìm thấy hay tệp bị lỗi (khi đó ``Answer``
mang thông báo).

Tìm theo nội dung chạy trong hai trường hợp: người dùng yêu cầu rõ ("tìm: đệ
quy"), hoặc câu hỏi không khớp với tên mục nào — khi đó thay vì chỉ báo "không
tìm thấy", ứng dụng đưa ra những đoạn văn có nội dung khớp nhất.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..config import Settings, get_settings
from ..models import Answer, AnswerKind, DocumentOutline, TocEntry
from ..pdf import (
    PdfDocument,
    PdfError,
    asks_question,
    build_section_content,
    detect_headings,
    extract_toc,
    find_figure,
    find_section,
    list_figure_numbers,
    primary_headings,
    search_document,
    suggest_headings,
    titles_containing,
)
from ..pdf.text import normalize

MAX_SUGGESTIONS = 3

_FIGURE_QUERY = re.compile(r"\b(?:hinh|figure|fig)\s*(\d+)\b")
_TOC_QUERIES = {"toc", "dan y", "outline", "table of contents"}
#: Tiền tố yêu cầu tìm theo nội dung, viết trước dấu hai chấm: "tìm: đệ quy".
_SEARCH_PREFIXES = {"tim", "tim kiem", "search", "find"}

#: Lời nhắn cho người dùng, không dùng từ kỹ thuật ("lớp văn bản", "OCR").
NO_TEXT_LAYER = (
    "Tài liệu này là ảnh chụp hoặc bản scan, ứng dụng chưa đọc được chữ trong đó. "
    "Hãy dùng bản PDF xuất thẳng từ Word hay phần mềm soạn thảo."
)


def search_terms(query: str) -> str | None:
    """Phần đứng sau tiền tố "tìm:" / "search:", hoặc ``None`` nếu câu hỏi không có tiền tố đó."""
    prefix, colon, rest = query.partition(":")
    if colon and normalize(prefix) in _SEARCH_PREFIXES:
        return rest.strip()
    return None


def parse_intent(query: str) -> tuple[AnswerKind, int | None]:
    """Phân loại câu hỏi: ``(SEARCH, None)``, ``(TOC, None)``, ``(FIGURE, số hình)`` hoặc ``(SECTION, None)``."""
    if search_terms(query) is not None:
        return AnswerKind.SEARCH, None
    text = normalize(query)
    if text in _TOC_QUERIES or "muc luc" in text:
        return AnswerKind.TOC, None
    figure = _FIGURE_QUERY.search(text)
    if figure:
        return AnswerKind.FIGURE, int(figure.group(1))
    return AnswerKind.SECTION, None


class NotebookService:
    """Các thao tác đọc trên một tài liệu. Không giữ trạng thái giữa các lần gọi."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def outline(self, pdf_path: str | Path) -> DocumentOutline:
        """Cấu trúc của tài liệu: số trang, các tiêu đề, các hình. Ném ``PdfError`` nếu tệp hỏng."""
        with self._open(pdf_path) as doc:
            return DocumentOutline(
                page_count=doc.page_count,
                headings=tuple(primary_headings(detect_headings(doc))),
                figure_numbers=tuple(list_figure_numbers(doc)),
                has_toc_page=any(doc.is_toc_page(index) for index in range(doc.page_count)),
                has_text_layer=doc.has_text_layer,
            )

    def answer(
        self,
        pdf_path: str | Path,
        query: str,
        image_dir: str | Path,
    ) -> Answer:
        """Trả lời một câu hỏi; ảnh cắt từ PDF được ghi vào ``image_dir``."""
        query = " ".join(str(query or "").split())
        if not query:
            return _message(query, "Hãy nhập tên mục cần xem, ví dụ: “4. Giả mã”.")

        try:
            with self._open(pdf_path) as doc:
                if not doc.has_text_layer:
                    return _message(query, NO_TEXT_LAYER)
                kind, figure_number = parse_intent(query)
                if kind is AnswerKind.SEARCH:
                    return self._answer_search(doc, query, search_terms(query) or "")
                if kind is AnswerKind.TOC:
                    return self._answer_toc(doc, query)
                if kind is AnswerKind.FIGURE:
                    return self._answer_figure(doc, query, figure_number, Path(image_dir))
                return self._answer_section(doc, query, Path(image_dir))
        except PdfError as error:
            return _message(query, str(error))

    # ------------------------------------------------------------ nội bộ --

    def _open(self, pdf_path: str | Path) -> PdfDocument:
        return PdfDocument(pdf_path, reflow=self.settings.reflow_paragraphs)

    def _answer_toc(self, doc: PdfDocument, query: str) -> Answer:
        entries = extract_toc(doc)
        if entries:
            return Answer(kind=AnswerKind.TOC, query=query, toc=tuple(entries))

        headings = primary_headings(detect_headings(doc))
        if headings:
            return Answer(
                kind=AnswerKind.OUTLINE,
                query=query,
                message="Tài liệu không có trang mục lục. Dàn ý dưới đây được dựng tự động từ các tiêu đề.",
                toc=tuple(
                    TocEntry(title=heading.title, page=str(heading.page), level=heading.level) for heading in headings
                ),
            )
        return _message(query, "Không tìm thấy trang mục lục hay tiêu đề đánh số nào trong tài liệu.")

    def _answer_figure(self, doc: PdfDocument, query: str, number: int, image_dir: Path) -> Answer:
        figure = find_figure(doc, number, image_dir, zoom=self.settings.pdf_zoom)
        if figure is not None:
            return Answer(kind=AnswerKind.FIGURE, query=query, figure=figure)

        available = list_figure_numbers(doc)
        if not available:
            return _message(query, f"Không tìm thấy hình {number}: tài liệu không có hình nào được đánh số.")
        nearest = sorted(available, key=lambda other: abs(other - number))[:MAX_SUGGESTIONS]
        return _message(
            query,
            f"Không tìm thấy hình {number} trong tài liệu.",
            suggestions=tuple(f"Hình {other}" for other in sorted(nearest)),
        )

    def _answer_section(self, doc: PdfDocument, query: str, image_dir: Path) -> Answer:
        headings = detect_headings(doc)
        section = find_section(doc, query, headings)
        if section is None:
            hits = search_document(doc, query, headings)
            if hits:  # không có mục tên như vậy, nhưng nội dung thì có
                if asks_question(query):
                    # Ứng dụng chỉ so theo chữ: nói rõ để người dùng tự kiểm lại câu trả lời.
                    message = (
                        f"Các đoạn khớp nhất với câu hỏi “{query}”. Ứng dụng so theo chữ, chưa hiểu nghĩa "
                        "câu hỏi: hãy đọc kỹ trước khi dùng."
                    )
                else:
                    message = f"Không có mục nào tên “{query}”. Dưới đây là các đoạn có nội dung khớp nhất."
                return Answer(kind=AnswerKind.SEARCH, query=query, message=message, hits=tuple(hits))
            closest = suggest_headings(headings, query, limit=MAX_SUGGESTIONS)
            if not closest:  # không có gì gần giống: gợi ý các mục đầu tiên
                closest = primary_headings(headings)[:MAX_SUGGESTIONS]
            return _message(
                query,
                # Câu hỏi dài như khi nói chuyện thường rơi vào đây: chỉ cách hỏi lại.
                f"Không tìm thấy “{query}” trong tài liệu. Hãy gõ ngắn hơn: tên mục hoặc 2–3 từ khoá "
                "có trong tài liệu, hoặc bấm một mục dưới đây.",
                suggestions=tuple(heading.title for heading in closest),
            )

        content = build_section_content(
            doc,
            section,
            image_dir,
            headings=headings,
            zoom=self.settings.pdf_zoom,
        )
        if not content.blocks:
            return _message(query, f"Mục “{section.title}” không có nội dung đọc được.")
        return Answer(kind=AnswerKind.SECTION, query=query, section=content)

    def _answer_search(self, doc: PdfDocument, query: str, wanted: str) -> Answer:
        if not wanted:
            return _message(query, "Hãy gõ vài từ khoá sau “tìm:”, ví dụ: “tìm: độ phức tạp”.")
        headings = detect_headings(doc)
        hits = search_document(doc, wanted, headings)
        if hits:
            return Answer(kind=AnswerKind.SEARCH, query=query, hits=tuple(hits))

        # Tiêu đề không nằm trong chỉ mục tìm kiếm, nên một từ chỉ xuất hiện ở tên mục
        # ("giả mã") sẽ không có đoạn nào khớp. Khi đó chỉ đường tới chính mục ấy.
        titled = titles_containing(headings, wanted, limit=MAX_SUGGESTIONS)
        if titled:
            return _message(
                query,
                f"Không có đoạn văn nào chứa “{wanted}”, nhưng có mục mang tên này.",
                suggestions=tuple(heading.title for heading in titled),
            )
        return _message(
            query,
            f"Không có đoạn nào khớp với “{wanted}”. Hãy thử ít từ hơn hoặc một từ khoá khác.",
        )


def _message(query: str, text: str, suggestions: tuple[str, ...] = ()) -> Answer:
    return Answer(kind=AnswerKind.MESSAGE, query=query, message=text, suggestions=suggestions)
