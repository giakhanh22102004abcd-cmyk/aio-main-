"""Trả lời câu hỏi của người dùng trên một tài liệu PDF.

Đây là điểm vào duy nhất mà giao diện cần gọi. Mỗi câu hỏi thuộc một trong bốn
loại — mục lục, hình, một mục theo tiêu đề, hoặc tìm theo nội dung — và luôn cho
ra một ``Answer``, kể cả khi không tìm thấy hay tệp bị lỗi (khi đó ``Answer``
mang thông báo).

Tìm theo nội dung chạy trong hai trường hợp: người dùng yêu cầu rõ ("tìm: đệ
quy"), hoặc câu hỏi không khớp với tên mục nào — khi đó thay vì chỉ báo "không
tìm thấy", ứng dụng đưa ra những đoạn văn có nội dung khớp nhất.

Có mô hình tìm theo nghĩa (tầng ``semantic``) thì hai loại điểm chữ và nghĩa được
trộn lại; chưa có, hoặc tài liệu còn đang được đọc ở luồng nền, thì chỉ so theo chữ.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from ..config import Settings, get_settings
from ..models import Answer, AnswerKind, DocumentOutline, Heading, SectionRange, TocEntry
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
    search_index,
    suggest_headings,
    titles_containing,
)
from ..pdf.headings import split_query
from ..pdf.search import Findings, parse_query
from ..pdf.text import normalize
from ..pdf.words import nfc, tokenize
from ..semantic import EngineState, SemanticEngine, hybrid, shared_engine

MAX_SUGGESTIONS = 3

_FIGURE_QUERY = re.compile(r"\b(?:hinh|figure|fig)\s*(\d+)\b")
_TOC_QUERIES = {"toc", "dan y", "outline", "table of contents"}
#: Tiền tố yêu cầu tìm theo nội dung, viết trước dấu hai chấm: "tìm: đệ quy".
_SEARCH_PREFIXES = {"tim", "tim kiem", "search", "find"}

#: Đoạn gần nhất vẫn quá xa câu hỏi: nói thẳng thay vì để người dùng tin nhầm.
UNSURE = "Có thể tài liệu này không nói về “{query}”. Dưới đây là những đoạn gần nhất, hãy đọc kỹ trước khi dùng."
#: Chưa có mô hình tìm theo nghĩa: nói rõ để người dùng tự kiểm lại câu trả lời.
WORDS_ONLY = "Ứng dụng đang so theo chữ, chưa hiểu nghĩa câu hỏi: hãy đọc kỹ các đoạn dưới đây trước khi dùng."
STILL_READING = (
    "Ứng dụng còn đang đọc tài liệu để hiểu nghĩa, nên lần này mới so theo chữ. "
    "Hỏi lại sau ít giây để có kết quả tốt hơn."
)
NO_SUCH_WORDS = "Không có đoạn nào nói rõ về “{query}”. Dưới đây là những đoạn gần nghĩa nhất."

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


class Meaning(str, Enum):
    """Tình trạng của tìm theo nghĩa, để giao diện biết nên hiện gì."""

    UNAVAILABLE = "unavailable"  # bị tắt, hoặc chưa cài thư viện
    OFF = "off"  # dùng được, nhưng chưa tải mô hình
    DOWNLOADING = "downloading"
    READING = "reading"  # đang đọc tài liệu này
    ON = "on"
    BROKEN = "broken"  # có mô hình nhưng máy này không chạy được


@dataclass(frozen=True)
class MeaningStatus:
    state: Meaning
    #: Phần đã xong (0–1) khi đang tải mô hình hoặc đang đọc tài liệu.
    share: float = 0.0
    #: Dung lượng phải tải, tính bằng MB.
    megabytes: int = 0
    #: Lỗi của lần tải gần nhất, viết cho người dùng đọc.
    error: str = ""


class NotebookService:
    """Các thao tác đọc trên một tài liệu. Không giữ trạng thái giữa các lần gọi.

    ``engine`` là mô hình tìm theo nghĩa dùng chung của tiến trình; ``None`` nếu tính
    năng bị tắt trong cấu hình.
    """

    def __init__(self, settings: Settings | None = None, engine: SemanticEngine | None = None) -> None:
        self.settings = settings or get_settings()
        self.engine = engine or shared_engine(self.settings)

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

    def prepare(self, pdf_path: str | Path) -> float | None:
        """Bắt đầu đọc tài liệu theo nghĩa ở luồng nền, để câu hỏi đầu tiên không phải chờ.

        Trả về phần đã đọc xong (0–1), hoặc ``None`` nếu không tìm theo nghĩa được:
        chưa có mô hình, tệp không đọc được hay tài liệu không có chữ. Gọi lại nhiều
        lần không tốn gì.
        """
        if self.engine is None or not self.engine.ready:
            return None
        try:
            with self._open(pdf_path) as doc:
                passages = search_index(doc, detect_headings(doc)).passages
        except PdfError:
            return None
        self.engine.prepare(passages)
        return self.engine.share_done(passages)

    def meaning_status(self, pdf_path: str | Path | None = None) -> MeaningStatus:
        """Tìm theo nghĩa đang ở bước nào; có ``pdf_path`` thì bắt đầu đọc tài liệu đó luôn."""
        if self.engine is None:
            return MeaningStatus(Meaning.UNAVAILABLE)
        done, total = self.engine.download_progress
        megabytes = round(total / 1e6)
        states = {
            EngineState.NO_PACKAGES: Meaning.UNAVAILABLE,
            EngineState.NO_MODEL: Meaning.OFF,
            EngineState.DOWNLOADING: Meaning.DOWNLOADING,
            EngineState.BROKEN: Meaning.BROKEN,
        }
        state = states.get(self.engine.state)
        if state is not None:
            share = done / total if state is Meaning.DOWNLOADING and total else 0.0
            return MeaningStatus(state, share, megabytes, self.engine.download_error)
        share = self.prepare(pdf_path) if pdf_path is not None else None
        if share is not None and share < 1:
            return MeaningStatus(Meaning.READING, share, megabytes)
        return MeaningStatus(Meaning.ON, 1.0, megabytes)

    def turn_on_meaning(self) -> None:
        """Tải mô hình ở luồng nền; xong thì tìm theo nghĩa tự bật."""
        if self.engine is not None:
            self.engine.start_download()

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
        question = asks_question(search_index(doc, headings).correct(query))
        section = find_section(doc, query, headings)
        if section is not None and question and not _names_section(query, section):
            section = None  # "nghỉ phép năm được bao nhiêu ngày": cần câu trả lời, không phải cả mục
        if section is None:
            findings, by_meaning = self._find(doc, query, headings, strict=not question)
            if findings.hits:  # không có mục tên như vậy, nhưng nội dung thì có
                if not findings.sure:
                    message = UNSURE.format(query=query)
                elif not question:
                    message = f"Không có mục nào tên “{query}”. Dưới đây là các đoạn có nội dung khớp nhất."
                elif by_meaning:
                    message = ""
                else:
                    message = STILL_READING if self.engine is not None and self.engine.ready else WORDS_ONLY
                return _found(query, query, findings, by_meaning, message, is_question=question)
            closest = suggest_headings(headings, query, limit=MAX_SUGGESTIONS)
            if not closest:  # không có gì gần giống: gợi ý các mục đầu tiên
                closest = primary_headings(headings)[:MAX_SUGGESTIONS]
            return _message(
                query,
                f"Không tìm thấy “{query}” trong tài liệu. Hãy hỏi bằng từ khác: tên mục hoặc 2–3 từ khoá "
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
        findings, by_meaning = self._find(doc, wanted, headings, strict=True)
        if findings.hits:
            message = "" if findings.sure else NO_SUCH_WORDS.format(query=wanted)
            return _found(query, wanted, findings, by_meaning, message)

        # Mục chỉ có hình hay bảng thì không có đoạn văn nào để tìm thấy, dù tên mục đúng
        # là thứ đang cần. Khi đó chỉ đường tới chính mục ấy.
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

    def _find(
        self,
        doc: PdfDocument,
        wanted: str,
        headings: Sequence[Heading],
        *,
        strict: bool,
    ) -> tuple[Findings, bool]:
        """Kết quả tìm, và có tính theo nghĩa không (mô hình đã sẵn sàng, tài liệu đã đọc xong)."""
        index = search_index(doc, headings)
        if self.engine is not None:
            vectors = self.engine.vectors(index.passages, self.settings.semantic_wait_seconds)
            if vectors is not None:
                return hybrid.find(index, vectors, self.engine.encoder(), wanted, keywords=strict), True
        return index.find(wanted, strict=strict), False


def _names_section(query: str, section: SectionRange) -> bool:
    """Câu hỏi chỉ nhắc tới tên (hoặc mã) của mục: "điều kiện áp dụng là gì", "mục 4 nói gì"."""
    if split_query(query)[0]:
        return True
    title = set(tokenize(section.title))
    return all(term.key in title for term in parse_query(query))


def _found(
    query: str,
    wanted: str,
    findings: Findings,
    by_meaning: bool,
    message: str,
    *,
    is_question: bool = False,
) -> Answer:
    return Answer(
        kind=AnswerKind.SEARCH,
        query=query,
        message=message,
        hits=findings.hits,
        is_question=is_question,
        sure=findings.sure,
        by_meaning=by_meaning,
        corrected=findings.query if findings.query != nfc(wanted) else "",
    )


def _message(query: str, text: str, suggestions: tuple[str, ...] = ()) -> Answer:
    return Answer(kind=AnswerKind.MESSAGE, query=query, message=text, suggestions=suggestions)
