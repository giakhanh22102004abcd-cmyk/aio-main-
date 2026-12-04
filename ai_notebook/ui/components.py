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
from pathlib import Path

import streamlit as st

from ..config import Settings
from ..models import (
    Answer,
    AnswerKind,
    Figure,
    ImageBlock,
    SearchHit,
    SectionContent,
    TextBlock,
    TocEntry,
)
from .compat import stretch
from .state import Exchange

_BULLET = re.compile(r"^(?:[•▪◦‣●]|[-*–](?=\s))\s*")
_PYTHON_HINT = re.compile(r"^\s*(?:def |class |import |from \w[\w.]* import |print\()", re.M)
#: Tiêu đề không kết thúc bằng dấu câu; một dòng in đậm kết thúc như vậy là nhãn hoặc câu nhấn mạnh.
_LABEL_ENDINGS = (":", ".", ";", ",")

#: Các dấu câu ASCII mà Markdown gán ý nghĩa; thoát bằng dấu gạch chéo ngược là hợp lệ với mọi dấu.
_MARKDOWN_PUNCTUATION = re.compile(r"([\\`*_{}\[\]<>()#+\-.!|~$:&])")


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


def page_marker_html(page: int) -> str:
    return f'<div class="nb-page" role="separator">Trang {page}</div>'


def toc_html(entries: Sequence[TocEntry]) -> str:
    items = []
    for entry in entries:
        level = min(max(entry.level, 1), 3)
        page = f'<span class="nb-toc-page">trang {escape(entry.page)}</span>' if entry.page else ""
        items.append(f'<li class="nb-level-{level}"><span class="nb-toc-title">{escape(entry.title)}</span>{page}</li>')
    return f'<ol class="nb-toc">{"".join(items)}</ol>'


def highlight_html(text: str, spans: Sequence[tuple[int, int]]) -> str:
    """``text`` đã thoát ký tự, với các khoảng ``spans`` bọc trong ``<mark>``.

    Hai từ khớp đứng liền nhau ("đệ quy") được tô chung một dải thay vì hai mảnh rời.
    """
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
    items = "".join(
        f'<li><span class="nb-hit-page">Trang {hit.page}</span>{highlight_html(hit.text, hit.spans)}</li>'
        for hit in hits
    )
    title = escape(section) if section else "Phần mở đầu tài liệu"
    return (
        '<div class="nb-hit">'
        f'<div class="nb-hit-section" role="heading" aria-level="2">{title}</div>'
        f'<ul class="nb-hit-list">{items}</ul>'
        "</div>"
    )


def page_span_label(first: int, last: int) -> str:
    return f"trang {first}" if first == last else f"trang {first}–{last}"


def section_details(content: SectionContent, source_name: str) -> list[str]:
    """Các ý của dòng nguồn: tệp, khoảng trang, số khối văn bản và ảnh."""
    details = [source_name, page_span_label(*content.page_span)]
    texts, images = content.count("text"), content.count("image")
    if texts:
        details.append(f"{texts} khối văn bản")
    if images:
        details.append(f"{images} ảnh cắt từ PDF")
    return details


# --------------------------------------------------------------------------- #
# Vẽ bằng Streamlit
# --------------------------------------------------------------------------- #


def render_html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def render_exchange(
    exchange: Exchange,
    settings: Settings,
    *,
    on_suggestion: Callable[[str], None],
    show_debug: bool = False,
) -> None:
    """Vẽ câu trả lời hiện tại cùng dòng nguồn của nó."""
    answer, source_name = exchange.answer, exchange.source.name

    if answer.kind is AnswerKind.SECTION and answer.section is not None:
        render_html(meta_html("Mục", section_details(answer.section, source_name)))
        _render_section(answer.section, settings)
    elif answer.kind is AnswerKind.FIGURE and answer.figure is not None:
        render_html(meta_html("Hình", [source_name, f"trang {answer.figure.page}"]))
        _render_figure(answer.figure, settings)
    elif answer.kind in (AnswerKind.TOC, AnswerKind.OUTLINE):
        chip = "Mục lục" if answer.kind is AnswerKind.TOC else "Dàn ý tự động"
        render_html(meta_html(chip, [source_name, f"{len(answer.toc)} mục"]))
        if answer.message:
            render_html(note_html(answer.message))
        render_html(toc_html(answer.toc))
    elif answer.kind is AnswerKind.SEARCH:
        render_html(meta_html("Tìm theo nội dung", [source_name, f"{len(answer.hits)} đoạn khớp nhất"]))
        if answer.message:
            render_html(note_html(answer.message))
        _render_hits(answer.hits, on_suggestion)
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


def _render_hits(hits: Sequence[SearchHit], on_open: Callable[[str], None]) -> None:
    """Mỗi mục có kết quả là một thẻ, kèm nút mở cả mục để đọc trong ngữ cảnh."""
    for index, (section, group) in enumerate(group_hits(hits)):
        render_html(hit_group_html(section, group))
        if section:
            st.button(
                plain_label(f"Đọc mục {section}"),
                key=f"nb_hit_{index}",
                on_click=on_open,
                args=(section,),
            )


def _render_suggestions(answer: Answer, on_suggestion: Callable[[str], None]) -> None:
    if not answer.suggestions:
        return
    render_html('<div class="nb-label">Có thể bạn muốn xem</div>')
    render_buttons(answer.suggestions, on_suggestion, key_prefix="nb_alt")


def render_buttons(
    labels: Sequence[str],
    on_click: Callable[[str], None],
    *,
    key_prefix: str,
    columns: int = 2,
) -> None:
    """Lưới nút bấm; mỗi nút gọi ``on_click(nhãn)``."""
    slots = st.columns(columns)
    for index, label in enumerate(labels):
        slots[index % columns].button(
            plain_label(label),
            key=f"{key_prefix}_{index}",
            on_click=on_click,
            args=(label,),
            **stretch(st.button),
        )
