"""Hiển thị câu trả lời.

Phần dựng HTML (các hàm ``*_html``) là hàm thuần — nhận dữ liệu, trả chuỗi — nên
kiểm thử được mà không cần chạy Streamlit. Mọi văn bản lấy từ PDF hay từ người
dùng đều đi qua ``html.escape`` trước khi đưa vào trang.

Lưu ý với ``st.markdown``: HTML phải nằm trên **một dòng**. Dòng trống hoặc dòng
thụt vào bốn dấu cách sẽ bị Markdown hiểu thành đoạn văn hay khối mã.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from ..config import Settings
from ..models import (
    Answer,
    AnswerKind,
    Figure,
    Heading,
    ImageBlock,
    SearchHit,
    SectionContent,
    TextBlock,
    TocEntry,
)
from .state import Exchange

_BULLET = re.compile(r"^(?:[•▪◦‣●]|[-*–](?=\s))\s*")
_PYTHON_HINT = re.compile(r"^\s*(?:def |class |import |from \w[\w.]* import |print\()", re.M)
#: Tiêu đề không kết thúc bằng dấu câu; một dòng in đậm kết thúc như vậy là nhãn hoặc câu nhấn mạnh.
_LABEL_ENDINGS = (":", ".", ";", ",")

#: Các dấu câu ASCII mà Markdown gán ý nghĩa; thoát bằng dấu gạch chéo ngược là hợp lệ với mọi dấu.
_MARKDOWN_PUNCTUATION = re.compile(r"([\\`*_{}\[\]<>()#+\-.!|~$:&])")

#: Biểu tượng nét mảnh, cùng một độ dày nét (vẽ trong khung 24 × 24, theo kiểu của bộ Lucide).
_ICON_PATHS = {
    "notebook": '<path d="M4 4.5A1.5 1.5 0 0 1 5.5 3H18a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H5.5A1.5 1.5 0 0 1 4 19.5z"/>'
    '<path d="M8 3v18"/><path d="M11.5 8H16"/><path d="M11.5 12H16"/>',
    "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>'
    '<path d="M9 13h6"/><path d="M9 17h4"/>',
    "list": '<path d="M9 6h11"/><path d="M9 12h11"/><path d="M9 18h11"/>'
    '<path d="M4.5 6h.01"/><path d="M4.5 12h.01"/><path d="M4.5 18h.01"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "meaning": '<path d="M9 18h6"/><path d="M10 21h4"/>'
    '<path d="M12 3a6 6 0 0 0-3.8 10.6c.6.6.8 1 .8 1.9h6c0-.9.2-1.3.8-1.9A6 6 0 0 0 12 3z"/>',
}


# --------------------------------------------------------------------------- #
# Dựng HTML (hàm thuần)
# --------------------------------------------------------------------------- #


def escape(text: str) -> str:
    """Thoát ký tự HTML; ``$`` cũng được thoát để Streamlit không hiểu thành công thức."""
    return html.escape(str(text), quote=True).replace("$", "&#36;")


def plain_label(text: str) -> str:
    """Nhãn hiện đúng nguyên văn trên nút, lựa chọn và thông báo của Streamlit.

    Streamlit đọc các nhãn đó như Markdown: "1. Khái niệm" thành một mục danh
    sách (mất số "1."), còn "bai_giang_v2.pdf" thành chữ nghiêng. Tên mục và tên
    tệp là dữ liệu, không phải Markdown, nên mọi dấu câu có nghĩa đều được thoát.
    """
    return _MARKDOWN_PUNCTUATION.sub(r"\\\1", str(text))


def note_html(text: str) -> str:
    return f'<div class="nb-note" role="status">{escape(text)}</div>'


def corrected_html(text: str) -> str:
    """Nói rõ ứng dụng đã hiểu câu gõ thành gì, để người dùng nhận ra nếu nó đoán sai."""
    return f'<p class="nb-corrected">Đã tìm: <strong>{escape(text)}</strong></p>'


def progress_html(share: float, label: str) -> str:
    """Thanh tiến độ mảnh kèm một dòng chữ; ``share`` từ 0 tới 1."""
    percent = round(100 * min(max(share, 0.0), 1.0))
    return (
        f'<div class="nb-progress" role="progressbar" aria-valuemin="0" aria-valuemax="100" '
        f'aria-valuenow="{percent}" aria-label="{escape(label)}">'
        f'<div class="nb-progress-bar" style="width:{percent}%"></div></div>'
        f'<div class="nb-side-note">{escape(label)}</div>'
    )


def meta_html(chip: str, details: Iterable[str]) -> str:
    """Dòng nguồn phía trên câu trả lời: nhãn loại nội dung + tên tệp, trang, số khối."""
    parts = "".join(f"<span>{escape(detail)}</span>" for detail in details if detail)
    return f'<div class="nb-meta"><span class="nb-chip">{escape(chip)}</span>{parts}</div>'


def prose_html(blocks: Sequence[TextBlock]) -> str:
    """Một chuỗi khối văn bản liền nhau → HTML.

    Các dòng gạch đầu dòng đứng cạnh nhau (kể cả ở hai khối khác nhau) được gom
    vào cùng một danh sách ``<ul>``.
    """
    parts: list[str] = []
    list_open = False

    def close_list() -> None:
        nonlocal list_open
        if list_open:
            parts.append("</ul>")
            list_open = False

    for block in blocks:
        if block.role == "heading":
            close_list()
            parts.append(f'<div class="nb-heading" role="heading" aria-level="2">{escape(block.text)}</div>')
            continue
        if block.role == "strong":
            close_list()
            if block.text.rstrip().endswith(_LABEL_ENDINGS):
                # "Ví dụ:", "Lưu ý: …." — dòng in đậm mở đầu cho phần sau nó, không phải tiêu đề.
                parts.append(f"<p><strong>{escape(block.text)}</strong></p>")
            else:
                parts.append(f'<div class="nb-subheading" role="heading" aria-level="3">{escape(block.text)}</div>')
            continue

        paragraph: list[str] = []
        in_item = False  # dòng liền trước, trong cùng khối, là một mục danh sách
        for line in block.text.split("\n"):
            bullet = _BULLET.match(line)
            if bullet:
                if paragraph:
                    parts.append(f"<p>{'<br>'.join(paragraph)}</p>")
                    paragraph = []
                if not list_open:
                    parts.append("<ul>")
                    list_open = True
                parts.append(f"<li>{escape(line[bullet.end() :])}</li>")
                in_item = True
            elif in_item:  # dòng nối tiếp của mục danh sách vừa mở
                parts[-1] = parts[-1][: -len("</li>")] + f"<br>{escape(line)}</li>"
            else:
                close_list()
                paragraph.append(escape(line))
        if paragraph:
            parts.append(f"<p>{'<br>'.join(paragraph)}</p>")

    close_list()
    return f'<div class="nb-prose">{"".join(parts)}</div>'


def icon_html(name: str) -> str:
    """Một biểu tượng SVG trang trí (ẩn với trình đọc màn hình)."""
    return (
        '<svg class="nb-icon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" '
        'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f"{_ICON_PATHS[name]}</svg>"
    )


def brand_html(name: str) -> str:
    return f'<div class="nb-brand"><span class="nb-brand-mark">{icon_html("notebook")}</span>{escape(name)}</div>'


def side_title_html(text: str, meta: str = "", icon: str = "") -> str:
    """Tiêu đề một nhóm ở thanh bên, kèm số đếm (nếu có) canh phải."""
    glyph = icon_html(icon) if icon else ""
    count = f'<span class="nb-side-count">{escape(meta)}</span>' if meta else ""
    return f'<div class="nb-side-title"><span class="nb-side-name">{glyph}{escape(text)}</span>{count}</div>'


def doc_header_html(name: str, details: Iterable[str]) -> str:
    """Tên tài liệu đang đọc (tiêu đề cấp 1) và một dòng tóm tắt: số trang, số mục, số hình."""
    summary = " · ".join(escape(detail) for detail in details if detail)
    meta = f'<div class="nb-doc-meta">{summary}</div>' if summary else ""
    return (
        '<div class="nb-doc-header">'
        f'<div class="nb-title" role="heading" aria-level="1">{escape(name)}</div>{meta}'
        "</div>"
    )


def outline_summary(page_count: int, headings: int, figures: int) -> list[str]:
    summary = [f"{page_count} trang", f"{headings} mục"]
    if figures:
        summary.append(f"{figures} hình")
    return summary


def section_label_html(text: str, *, tight: bool = False) -> str:
    """Nhãn của một nhóm trong vùng đọc; ``tight`` khi nó đứng ngay dưới một thẻ kết quả."""
    return f'<div class="nb-section-label{" nb-label-tight" if tight else ""}">{escape(text)}</div>'


def marker_html(name: str) -> str:
    """Phần tử rỗng, vô hình, đánh dấu khối Streamlit đứng ngay sau nó để CSS định kiểu khối đó."""
    return f'<span class="nb-marker nb-marker-{name}" aria-hidden="true"></span>'


def section_position(headings: Sequence[Heading], content: SectionContent) -> int | None:
    """Vị trí của mục đang xem trong dàn ý, hoặc ``None`` nếu không xác định được.

    Ưu tiên tiêu đề trùng cả tên lẫn trang bắt đầu (tài liệu có thể có hai mục cùng
    tên ở hai chương), sau đó mới đến tiêu đề chỉ trùng tên.
    """
    exact = [
        index
        for index, heading in enumerate(headings)
        if heading.title == content.title and heading.page_index == content.range.start_page
    ]
    if exact:
        return exact[0]
    return next((index for index, heading in enumerate(headings) if heading.title == content.title), None)


def tips_html(examples: Sequence[tuple[str, str]]) -> str:
    """Bảng "gõ gì → được gì" ngắn, để người dùng biết các cách hỏi mà không phải mở trợ giúp."""
    rows = "".join(
        f'<li><span class="nb-key">{escape(typed)}</span><span class="nb-key-result">{escape(result)}</span></li>'
        for typed, result in examples
    )
    return f'<ul class="nb-tips">{rows}</ul>'


def facts_html(rows: Sequence[tuple[str, str]]) -> str:
    """Danh sách "nhãn — nội dung" (bài toán, đầu vào, đầu ra…) trên màn hình chào."""
    items = "".join(f"<div><dt>{escape(term)}</dt><dd>{escape(text)}</dd></div>" for term, text in rows)
    return f'<dl class="nb-facts">{items}</dl>'


def citation_html(source_name: str, *, pages: str, section: str = "") -> str:
    """Dòng "Nguồn" cuối câu trả lời: đủ để mở lại đúng chỗ trong bản gốc, hoặc dán vào email."""
    parts = [f"“{source_name}”", pages] + ([f"mục “{section}”"] if section else [])
    return f'<p class="nb-cite"><span>Nguồn</span> {escape(", ".join(parts))}</p>'


def page_marker_html(page: int) -> str:
    return f'<div class="nb-page" role="separator">Trang {page}</div>'


def toc_html(entries: Sequence[TocEntry]) -> str:
    items = []
    for entry in entries:
        level = min(max(entry.level, 1), 3)
        page = f'<span class="nb-toc-page">trang {escape(entry.page)}</span>' if entry.page else ""
        items.append(f'<li class="nb-level-{level}"><span class="nb-toc-title">{escape(entry.title)}</span>{page}</li>')
    return f'<ol class="nb-toc">{"".join(items)}</ol>'


def highlight_html(text: str, spans: Sequence[tuple[int, int]], focus: tuple[int, int] | None = None) -> str:
    """``text`` đã thoát ký tự, với các khoảng ``spans`` bọc trong ``<mark>``.

    Hai từ khớp đứng liền nhau ("đệ quy") được tô chung một dải thay vì hai mảnh rời.
    ``focus`` là câu đáng đọc nhất của đoạn: cả câu được tô nhạt.
    """
    if focus is not None and 0 <= focus[0] < focus[1] <= len(text):
        start, end = focus
        before = highlight_html(text[:start], [span for span in spans if span[1] <= start])
        inside = highlight_html(text[start:end], [(a - start, b - start) for a, b in spans if a >= start and b <= end])
        after = highlight_html(text[end:], [(a - end, b - end) for a, b in spans if a >= end])
        return f'{before}<span class="nb-focus">{inside}</span>{after}'

    merged: list[list[int]] = []
    for start, end in sorted(spans):
        if not 0 <= start < end <= len(text):
            continue
        if merged and start >= merged[-1][1] and not text[merged[-1][1] : start].strip():
            merged[-1][1] = end
        elif not merged or start >= merged[-1][1]:
            merged.append([start, end])

    parts: list[str] = []
    cursor = 0
    for start, end in merged:
        parts.append(escape(text[cursor:start]))
        parts.append(f"<mark>{escape(text[start:end])}</mark>")
        cursor = end
    parts.append(escape(text[cursor:]))
    return "".join(parts)


def group_hits(hits: Sequence[SearchHit]) -> list[tuple[str, list[SearchHit]]]:
    """Gom kết quả theo mục; mục có kết quả điểm cao nhất đứng trước."""
    groups: dict[str, list[SearchHit]] = {}
    for hit in hits:
        groups.setdefault(hit.section, []).append(hit)
    return list(groups.items())


def hit_group_html(section: str, hits: Sequence[SearchHit]) -> str:
    """Thẻ kết quả của một mục: tên mục và các trích đoạn kèm số trang."""
    items = "".join(f"<li>{_hit_html(hit)}</li>" for hit in hits)
    return (
        '<div class="nb-hit">'
        f'<div class="nb-hit-section" role="heading" aria-level="2">{_section_name(section)}</div>'
        f'<ul class="nb-hit-list">{items}</ul>'
        "</div>"
    )


def best_hit_html(hit: SearchHit) -> str:
    """Đoạn khớp nhất với một câu hỏi: chữ lớn, để đọc được ngay mà không phải mở mục."""
    return (
        '<div class="nb-hit nb-hit-best">'
        f'<div class="nb-hit-section" role="heading" aria-level="2">{_section_name(hit.section)}</div>'
        f'<div class="nb-hit-text">{_hit_html(hit)}</div>'
        "</div>"
    )


def _hit_html(hit: SearchHit) -> str:
    """Số trang, tiêu đề phụ (nếu có) và trích đoạn đã tô những chỗ khớp."""
    where = f"Trang {hit.page}" + (f" · {escape(hit.label)}" if hit.label else "")
    return f'<span class="nb-hit-page">{where}</span>{highlight_html(hit.text, hit.spans, hit.focus)}'


def _section_name(section: str) -> str:
    return escape(section) if section else "Phần mở đầu tài liệu"


def visible_hits(hits: Sequence[SearchHit]) -> list[SearchHit]:
    """Bỏ dòng chỉ có tiêu đề phụ khi nội dung bên dưới nó cũng đang được hiện (kèm chính tiêu đề đó)."""
    shown = {(hit.section, hit.label) for hit in hits if hit.label}
    return [hit for hit in hits if (hit.section, hit.text) not in shown]


def page_span_label(first: int, last: int) -> str:
    return f"trang {first}" if first == last else f"trang {first}–{last}"


def section_details(content: SectionContent, source_name: str) -> list[str]:
    """Các ý của dòng nguồn: tệp, khoảng trang, số đoạn văn và hình (lời thường, không từ kỹ thuật)."""
    details = [source_name, page_span_label(*content.page_span)]
    texts, images = content.count("text"), content.count("image")
    if texts:
        details.append(f"{texts} đoạn văn")
    if images:
        details.append(f"{images} hình hoặc khung mã")
    return details


# --------------------------------------------------------------------------- #
# Vẽ bằng Streamlit
# --------------------------------------------------------------------------- #


def render_html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


@dataclass(frozen=True)
class Offer:
    """Một việc người dùng có thể làm để có kết quả tốt hơn, hiện thành nút dưới lời ghi chú."""

    label: str
    run: Callable[..., None]
    args: tuple = ()


def render_exchange(
    exchange: Exchange,
    settings: Settings,
    *,
    on_suggestion: Callable[[str], None],
    offer: Offer | None = None,
    show_debug: bool = False,
) -> None:
    """Vẽ câu trả lời hiện tại cùng dòng nguồn của nó."""
    answer, source_name = exchange.answer, exchange.source.name

    if answer.kind is AnswerKind.SECTION and answer.section is not None:
        render_html(meta_html("Mục", section_details(answer.section, source_name)))
        _render_section(answer.section, settings)
        pages = page_span_label(*answer.section.page_span)
        render_html(citation_html(source_name, pages=pages, section=answer.section.title))
    elif answer.kind is AnswerKind.FIGURE and answer.figure is not None:
        render_html(meta_html("Hình", [source_name, f"trang {answer.figure.page}"]))
        _render_figure(answer.figure, settings)
        render_html(citation_html(source_name, pages=f"trang {answer.figure.page}"))
    elif answer.kind in (AnswerKind.TOC, AnswerKind.OUTLINE):
        chip = "Mục lục" if answer.kind is AnswerKind.TOC else "Dàn ý tự động"
        render_html(meta_html(chip, [source_name, f"{len(answer.toc)} mục"]))
        if answer.message:
            render_html(note_html(answer.message))
        render_html(toc_html(answer.toc))
    elif answer.kind is AnswerKind.SEARCH:
        chip = "Tìm theo nghĩa" if answer.by_meaning else "Tìm theo chữ"
        hits = visible_hits(answer.hits)
        nearness = "khớp nhất" if answer.sure else "gần nhất"
        render_html(meta_html(chip, [source_name, f"{len(hits)} đoạn {nearness}"]))
        if answer.corrected:
            render_html(corrected_html(answer.corrected))
        if answer.message:
            render_html(note_html(answer.message))
        if offer is not None:
            st.button(offer.label, key="nb_offer", on_click=offer.run, args=offer.args)
        answered = answer.is_question and answer.sure
        _render_hits(hits, on_suggestion, best_first=answered)
        if answered:
            render_html(citation_html(source_name, pages=f"trang {hits[0].page}", section=hits[0].section))
    else:
        render_html(meta_html("Không tìm thấy", [source_name, f"Câu hỏi: “{answer.query}”"]))
        render_html(note_html(answer.message))
        _render_suggestions(answer, on_suggestion)

    if show_debug:
        with st.expander("Thông tin kỹ thuật"):
            st.json(answer.to_debug_dict(), expanded=False)


def _render_section(content: SectionContent, settings: Settings) -> None:
    pending: list[TextBlock] = []
    current_page = content.blocks[0].page if content.blocks else 0

    def flush() -> None:
        if pending:
            render_html(prose_html(pending))
            pending.clear()

    for block in content.blocks:
        if block.page != current_page:
            flush()
            current_page = block.page
            render_html(page_marker_html(current_page))
        if isinstance(block, TextBlock):
            pending.append(block)
        else:
            flush()
            _render_image(block, settings)
    flush()

    if settings.show_copy_text and content.copy_text:
        with st.expander("Văn bản trích xuất của cả mục"):
            st.code(content.copy_text, language=None)


def _render_image(block: ImageBlock, settings: Settings) -> None:
    if not _show_image(block.image_path, block.width_pt, settings):
        return
    if block.caption:
        render_html(f'<p class="nb-caption">{escape(block.caption)}</p>')

    # Văn bản thay thế cho ảnh (WCAG 1.1.1), đồng thời là cách sao chép mã.
    if block.role == "code" and block.alt_text:
        with st.expander("Sao chép mã (dạng văn bản)"):
            language = "python" if _PYTHON_HINT.search(block.alt_text) else None
            st.code(block.alt_text, language=language)
    elif block.role == "callout" and block.alt_text:
        with st.expander("Nội dung dạng văn bản"):
            st.text(block.alt_text)


def _render_figure(figure: Figure, settings: Settings) -> None:
    if _show_image(figure.image_path, figure.width_pt, settings) and figure.caption:
        render_html(f'<p class="nb-caption">{escape(figure.caption)}</p>')


def _show_image(image_path: str, width_pt: float, settings: Settings) -> bool:
    """Hiện ảnh đúng tỉ lệ với chữ xung quanh; báo nhẹ nhàng nếu tệp ảnh đã bị dọn."""
    if not Path(image_path).is_file():
        render_html(note_html("Ảnh của phần này không còn trên máy chủ. Hãy hỏi lại để tạo lại ảnh."))
        return False
    width = max(int(width_pt * settings.image_display_scale), 1) if width_pt > 0 else None
    st.image(image_path, width=width)
    return True


def _render_hits(hits: Sequence[SearchHit], on_open: Callable[[str], None], *, best_first: bool) -> None:
    """Mỗi mục có kết quả là một thẻ, kèm nút mở cả mục để đọc trong ngữ cảnh.

    ``best_first``: đoạn khớp nhất đứng riêng ở trên cùng, các đoạn còn lại xếp bên dưới.
    """
    drawn = 0
    if best_first:
        best, *hits = hits
        render_html(best_hit_html(best))
        _open_section_button(best.section, drawn, on_open)
        drawn = 1
        if hits:
            render_html(section_label_html("Các đoạn liên quan khác", tight=True))
    for index, (section, group) in enumerate(group_hits(hits), start=drawn):
        render_html(hit_group_html(section, group))
        _open_section_button(section, index, on_open)


def _open_section_button(section: str, index: int, on_open: Callable[[str], None]) -> None:
    if section:
        st.button(plain_label(f"Đọc mục {section}"), key=f"nb_hit_{index}", on_click=on_open, args=(section,))


def _render_suggestions(answer: Answer, on_suggestion: Callable[[str], None]) -> None:
    if not answer.suggestions:
        return
    render_html(section_label_html("Có thể bạn muốn xem"))
    render_chips(answer.suggestions, on_suggestion, key_prefix="nb_alt")


def render_chips(
    labels: Sequence[str],
    on_click: Callable[[str], None],
    *,
    key_prefix: str,
) -> None:
    """Các nút gợi ý dạng thẻ; mỗi nút gọi ``on_click(nhãn)``.

    Tất cả nằm trong một hàng ``st.columns``. CSS (sau phần tử đánh dấu ``chips``)
    cho mỗi cột co theo nút của nó và cho hàng xuống dòng khi hết chỗ, nên chính
    trình duyệt — chứ không phải một ước lượng theo số ký tự — quyết định bao nhiêu
    thẻ vừa một dòng, ở mọi bề ngang màn hình và mọi phông chữ.
    """
    if not labels:
        return
    render_html(marker_html("chips"))
    for index, (slot, label) in enumerate(zip(st.columns(len(labels), gap="small"), labels, strict=True)):
        slot.button(plain_label(label), key=f"{key_prefix}_{index}", on_click=on_click, args=(label,))
