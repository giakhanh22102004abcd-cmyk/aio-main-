"""Tìm tiêu đề trong tài liệu và xác định vùng của mục người dùng hỏi.

Tiêu đề được dò **một lần** cho cả tài liệu (``detect_headings``); mọi việc còn
lại — tìm mục, tìm điểm kết thúc, dựng mục lục tự động — đều dựa trên cùng danh
sách đó nên luôn nhất quán với nhau.
"""

from __future__ import annotations

from collections.abc import Sequence

from ..models import Heading, SectionRange
from .document import PdfDocument
from .headings import (
    TITLE_MATCH_THRESHOLD,
    looks_like_heading,
    parse_section_id,
    same_section_id,
    section_id_to_numbers,
    should_end_section,
    split_query,
    strip_section_id,
    title_similarity,
)

#: Tiêu đề lớn hơn chữ thân bài từ 15 % trở lên được coi là "có kiểu".
HEADING_SIZE_RATIO = 1.15
#: Bỏ qua các khối nằm ngay tại vị trí tiêu đề khi tìm điểm kết thúc.
SAME_LINE_TOLERANCE = 3.0
#: Độ giống tối thiểu để một tiêu đề được đưa vào danh sách gợi ý.
SUGGESTION_THRESHOLD = 0.3


def detect_headings(doc: PdfDocument) -> list[Heading]:
    """Mọi khối có hình thức tiêu đề đánh số, theo thứ tự xuất hiện.

    Trang mục lục được bỏ qua: ở đó tên mục chỉ là liên kết, không phải nội dung.
    Kết quả được nhớ cùng tài liệu, nên câu hỏi kế tiếp không phải dò lại.
    """
    return list(doc.memo("headings", lambda: tuple(_scan_headings(doc))))


def _scan_headings(doc: PdfDocument) -> list[Heading]:
    body_size = doc.body_font_size
    headings: list[Heading] = []
    for page_index in range(doc.page_count):
        if doc.is_toc_page(page_index):
            continue
        for block in doc.blocks(page_index):
            if not block.is_text or block.mono:
                continue
            styled = block.bold or (body_size > 0 and block.size >= body_size * HEADING_SIZE_RATIO)
            if not looks_like_heading(block.text, strict=not styled):
                continue
            title = " ".join(block.text.split())
            headings.append(
                Heading(
                    section_id=parse_section_id(title),
                    title=title,
                    page_index=page_index,
                    y0=block.rect.y0,
                    styled=styled,
                )
            )
    return headings


def primary_headings(headings: Sequence[Heading]) -> list[Heading]:
    """Các tiêu đề đáng tin nhất.

    Nếu tài liệu có tiêu đề in đậm/cỡ lớn, chỉ chúng mới chia ranh giới mục;
    các dòng "1. …", "2. …" cùng kiểu chữ với thân bài là danh sách đánh số.
    Tài liệu không dùng kiểu chữ cho tiêu đề thì mọi ứng viên đều được giữ.
    """
    styled = [heading for heading in headings if heading.styled]
    return styled or list(headings)


def find_section(
    doc: PdfDocument,
    query: str,
    headings: Sequence[Heading] | None = None,
) -> SectionRange | None:
    """Vùng của mục khớp với câu hỏi, hoặc ``None`` nếu không tìm thấy.

    Mã mục được ưu tiên hơn tên mục: "4. Giá mã" (gõ lệch tên) vẫn tìm ra
    "4. Giả mã" vì số 4 khớp. Không có mã thì so khớp gần đúng theo tên.
    """
    candidates = list(headings) if headings is not None else detect_headings(doc)
    primary = primary_headings(candidates)
    section_id, title = split_query(query)

    target: Heading | None = None
    if section_id:
        target = (
            _first_with_id(primary, section_id)
            or _first_with_number(primary, section_id)
            or _first_with_id(candidates, section_id)
        )
    if target is None and (title or not section_id):
        wanted = title or query
        target = _best_title_match(primary, wanted) or _best_title_match(candidates, wanted)
    if target is None:
        return None

    end_page, end_y = doc.page_count - 1, None
    for heading in primary:
        if _comes_after(heading, target) and should_end_section(target.section_id, heading.section_id):
            end_page, end_y = heading.page_index, heading.y0
            break

    return SectionRange(
        title=target.title,
        section_id=target.section_id,
        start_page=target.page_index,
        start_y=target.y0,
        end_page=end_page,
        end_y=end_y,
    )


def suggest_headings(headings: Sequence[Heading], query: str, limit: int = 3) -> list[Heading]:
    """Các tiêu đề gần giống câu hỏi nhất — dùng khi không tìm thấy đúng mục."""
    _section_id, title = split_query(query)
    wanted = title or query
    scored = [
        (title_similarity(wanted, strip_section_id(heading.title)), index, heading)
        for index, heading in enumerate(primary_headings(headings))
    ]
    ranked = sorted((item for item in scored if item[0] >= SUGGESTION_THRESHOLD), key=lambda item: (-item[0], item[1]))
    return [heading for _score, _index, heading in ranked[:limit]]


# --------------------------------------------------------------------------- #
# Nội bộ
# --------------------------------------------------------------------------- #


def _first_with_id(headings: Sequence[Heading], section_id: str) -> Heading | None:
    return next((h for h in headings if same_section_id(h.section_id, section_id)), None)


def _first_with_number(headings: Sequence[Heading], section_id: str) -> Heading | None:
    """Cùng số nhưng viết kiểu khác: gõ "mục 4" khi tài liệu đánh số "IV"."""
    wanted = section_id_to_numbers(section_id)
    return next((h for h in headings if wanted and section_id_to_numbers(h.section_id) == wanted), None)


def _best_title_match(headings: Sequence[Heading], title: str) -> Heading | None:
    """Tiêu đề giống nhất và vượt ngưỡng; hoà điểm thì lấy tiêu đề xuất hiện trước."""
    best: Heading | None = None
    best_score = TITLE_MATCH_THRESHOLD
    for heading in headings:
        score = title_similarity(title, strip_section_id(heading.title))
        if score > best_score or (best is None and score >= TITLE_MATCH_THRESHOLD):
            best, best_score = heading, score
    return best


def _comes_after(heading: Heading, target: Heading) -> bool:
    if heading.page_index != target.page_index:
        return heading.page_index > target.page_index
    return heading.y0 > target.y0 + SAME_LINE_TOLERANCE
