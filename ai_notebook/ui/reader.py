"""Vùng đọc: ô tìm, gợi ý và câu trả lời.

Câu trả lời mới luôn thay câu trả lời cũ và bắt đầu từ đầu trang — một mục có
thể dài vài trang, và người đọc cần thấy phần mở đầu của nó trước. (Kiểu hội
thoại cuộn dần xuống dưới sẽ đưa người đọc tới *cuối* mục.) Các câu hỏi trước
đó vẫn mở lại được từ "Đã xem gần đây" ở thanh bên.
"""

from __future__ import annotations

import streamlit as st

from ..config import Settings
from ..models import DocumentOutline
from ..services import NotebookService, NotebookStorage
from . import components
from .data import load_outline
from .state import QUERY_INPUT_KEY, Exchange, NotebookState, Source

SUBMIT_LABEL = "Tìm"

STEPS = (
    ("Tải tài liệu lên", "Chọn một hoặc nhiều tệp PDF ở thanh bên rồi nhấn “Thêm vào notebook”."),
    ("Hỏi theo tên mục hoặc từ khoá", "Gõ “4. Giả mã”, “Mục lục”, “Hình 2” — hoặc vài từ khoá để tìm theo nội dung."),
    ("Đọc đúng như bản gốc", "Văn bản, hình và khung mã hiện theo đúng thứ tự trong PDF, kèm số trang."),
)


def render(
    state: NotebookState,
    service: NotebookService,
    storage: NotebookStorage,
    settings: Settings,
) -> None:
    source = state.active_source
    if source is None:
        _empty_state(state, settings)
        return

    _header(state, source)
    outline, error = load_outline(service, source.path)
    if outline is None:
        components.render_html(components.note_html(error))
        return
    if not outline.has_text_layer:
        components.render_html(
            components.note_html(
                "Tài liệu này chỉ gồm ảnh quét nên chưa tìm theo mục được. "
                "Hãy chạy nhận dạng chữ (OCR) cho tệp rồi tải lại."
            )
        )
        return

    query = _query_form(state)
    if query is not None:
        with st.spinner("Đang đọc tài liệu…"):
            answer = service.answer(source.path, query, storage.render_dir(source.path, query))
        storage.touch()
        state.record(Exchange(query=answer.query or query, answer=answer, source=source), settings.max_history)

    current = state.current
    if current is None or current.source.path != source.path:
        _suggestions(state, outline, settings)
        return
    components.render_exchange(
        current,
        settings,
        on_suggestion=state.ask,
        show_debug=state.show_debug,
    )


# --------------------------------------------------------------------------- #
# Các phần của trang
# --------------------------------------------------------------------------- #


def _header(state: NotebookState, source: Source) -> None:
    escape = components.escape
    components.render_html(
        '<div class="nb-header">'
        f'<div class="nb-eyebrow">{escape(state.notebook_name)}</div>'
        f'<div class="nb-title" role="heading" aria-level="1">{escape(source.name)}</div>'
        "</div>"
    )


def _query_form(state: NotebookState) -> str | None:
    """Ô hỏi. Trả về câu hỏi cần trả lời ở lượt vẽ này, hoặc ``None``.

    Câu hỏi đến từ hai đường: người dùng gõ rồi gửi, hoặc bấm một nút gợi ý /
    dàn ý / lịch sử (khi đó ``state.ask`` đã ghi sẵn câu hỏi chờ xử lý).
    """
    with st.form("nb_query_form", border=False):
        st.text_input(
            "Bạn muốn xem gì trong tài liệu?",
            key=QUERY_INPUT_KEY,
            placeholder="Tên mục (4. Giả mã) hoặc từ khoá (đệ quy)",
            help=(
                "Gõ mã mục và tên mục như trong tài liệu, “Mục lục” hoặc “Hình 2”. "
                "Không nhớ tên mục? Gõ vài từ khoá để tìm theo nội dung; "
                "thêm “tìm:” ở đầu nếu muốn luôn tìm theo nội dung."
            ),
        )
        submitted = st.form_submit_button(SUBMIT_LABEL, type="primary")

    pending = state.take_pending()
    if pending:
        return pending
    if submitted:
        return str(st.session_state.get(QUERY_INPUT_KEY) or "")
    return None


def _suggestions(state: NotebookState, outline: DocumentOutline, settings: Settings) -> None:
    """Gợi ý rút ra từ chính tài liệu — người dùng chọn thay vì phải nhớ tên mục."""
    suggestions = outline.suggested_queries(settings.max_suggestions)
    if not suggestions:
        components.render_html(
            components.note_html(
                "Không nhận diện được tiêu đề đánh số nào trong tài liệu này, nên chưa "
                "xem được theo mục. Hãy gõ vài từ khoá để tìm theo nội dung, hoặc thử “Hình 1”."
            )
        )
        return
    components.render_html('<div class="nb-label">Gợi ý từ tài liệu này</div>')
    components.render_buttons(suggestions, state.ask, key_prefix="nb_suggest")


def _empty_state(state: NotebookState, settings: Settings) -> None:
    """Màn hình đầu tiên: nói rõ ứng dụng làm gì và bước kế tiếp là gì."""
    escape = components.escape
    steps = "".join(
        '<li class="nb-step">'
        f'<div class="nb-step-number" aria-hidden="true">{number}</div>'
        f'<div class="nb-step-title">{escape(title)}</div>'
        f'<div class="nb-step-text">{escape(text)}</div>'
        "</li>"
        for number, (title, text) in enumerate(STEPS, start=1)
    )
    components.render_html(
        '<div class="nb-header">'
        f'<div class="nb-title" role="heading" aria-level="1">{escape(settings.app_name)}</div>'
        f'<p class="nb-lead">{escape(settings.tagline)}</p>'
        "</div>"
        f'<ol class="nb-steps">{steps}</ol>'
    )

    if settings.sample_pdf.is_file():
        st.button(
            "Dùng thử với tài liệu mẫu",
            key="nb_use_sample",
            type="primary",
            on_click=state.add_source,
            args=(Source(name=settings.sample_pdf.name, path=str(settings.sample_pdf)),),
        )
        components.render_html(
            '<p class="nb-caption" style="margin-top:0.5rem">'
            "Tài liệu mẫu: bài đọc 2 trang về thuật toán tìm kiếm nhị phân, do dự án tự soạn."
            "</p>"
        )
