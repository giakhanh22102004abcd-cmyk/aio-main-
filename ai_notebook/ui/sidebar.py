"""Thanh bên: tài liệu trong notebook, dàn ý, lịch sử và thiết lập.

Bố cục theo mô hình "Nguồn bên trái — nội dung ở giữa" của các ứng dụng sổ tay
tài liệu: mọi thứ dùng để *chọn cái sẽ đọc* nằm ở đây, vùng chính chỉ để đọc.
Những thứ ít dùng (đổi tên notebook, thông tin kỹ thuật, xoá dữ liệu) được gom
vào khung "Thiết lập" đóng sẵn ở cuối, để phần trên chỉ còn danh sách.
"""

from __future__ import annotations

import streamlit as st

from .. import __version__
from ..config import Settings
from ..models import DocumentOutline
from ..services import Meaning, NotebookService, NotebookStorage
from . import components, uploads
from .compat import fragment, stretch
from .data import load_outline
from .state import ACTIVE_SOURCE_KEY, DEBUG_TOGGLE_KEY, NOTEBOOK_NAME_KEY, NotebookState

#: Dàn ý dài hơn ngần này mục thì đặt trong khung cuộn cao OUTLINE_HEIGHT px,
#: để các phần bên dưới (lịch sử, thiết lập) không bị đẩy ra khỏi màn hình.
OUTLINE_SCROLL_AFTER = 12
OUTLINE_HEIGHT = 420
#: Đang tải mô hình hay đang đọc tài liệu thì phần "Tìm theo nghĩa" tự vẽ lại sau mỗi ngần này giây.
REFRESH_SECONDS = 1.0
#: Khoảng trắng rộng (em space) để thụt các mục con; dấu cách thường bị nút bấm cắt bỏ.
INDENT = " "


def render(
    state: NotebookState,
    service: NotebookService,
    storage: NotebookStorage,
    settings: Settings,
) -> None:
    with st.sidebar:
        components.render_html(components.brand_html(settings.app_name))

        _sources_section(state, storage)
        source = state.active_source
        outline_readable = False
        if source is not None:
            outline, _error = load_outline(service, source.path)
            outline_readable = outline is not None and outline.has_text_layer
            if outline is not None:
                _outline_section(state, outline)
        _meaning_section(service, source.path if source is not None and outline_readable else None)
        _history_section(state)
        _settings_section(state, storage, settings)
        _footer(settings)


# --------------------------------------------------------------------------- #
# Tài liệu
# --------------------------------------------------------------------------- #


def _sources_section(state: NotebookState, storage: NotebookStorage) -> None:
    sources = state.sources
    if not sources:
        # Ô tải tệp đang nằm giữa trang (màn hình chào), không lặp lại ở đây.
        _title("Tài liệu", icon="file")
        _note("Tài liệu bạn tải lên sẽ hiện ở đây. Mỗi notebook chứa được nhiều tệp PDF.")
        return

    _title(state.notebook_name, f"{len(sources)} tài liệu", icon="file")
    paths = [source.path for source in sources]
    names = {source.path: source.name for source in sources}
    if st.session_state.get(ACTIVE_SOURCE_KEY) not in paths:
        st.session_state[ACTIVE_SOURCE_KEY] = paths[-1]
    st.radio(
        "Tài liệu đang đọc",
        options=paths,
        format_func=lambda path: components.plain_label(names.get(path, path)),
        key=ACTIVE_SOURCE_KEY,
        label_visibility="collapsed",
    )
    uploads.render_uploader(state, storage, label="Thêm tài liệu PDF")


# --------------------------------------------------------------------------- #
# Dàn ý
# --------------------------------------------------------------------------- #


def _outline_section(state: NotebookState, outline: DocumentOutline) -> None:
    if not outline.headings:
        _title("Dàn ý", icon="list")
        _note("Không nhận diện được tiêu đề đánh số nào (dạng “1. Tên mục” hoặc “III.2. Tên mục”).")
        return

    _title("Dàn ý", f"{len(outline.headings)} mục", icon="list")
    active = _active_heading(state, outline)
    scrolls = len(outline.headings) > OUTLINE_SCROLL_AFTER
    with st.container(height=OUTLINE_HEIGHT, border=False) if scrolls else st.container():
        for index, heading in enumerate(outline.headings):
            # Mục đang đọc là nút "primary": CSS vẽ nó như dòng đang chọn của danh sách.
            st.button(
                INDENT * (min(heading.level, 3) - 1) + components.plain_label(heading.title),
                key=f"nb_outline_{index}",
                help=f"Trang {heading.page}",
                type="primary" if index == active else "secondary",
                on_click=state.ask,
                args=(heading.title,),
                **stretch(st.button),
            )


def _active_heading(state: NotebookState, outline: DocumentOutline) -> int | None:
    current, source = state.current, state.active_source
    if current is None or source is None or current.source.path != source.path or current.answer.section is None:
        return None
    return components.section_position(outline.headings, current.answer.section)


# --------------------------------------------------------------------------- #
# Tìm theo nghĩa
# --------------------------------------------------------------------------- #


def _meaning_section(service: NotebookService, pdf_path: str | None) -> None:
    """Bật tìm theo nghĩa và theo dõi việc chạy nền của nó.

    Không hiện gì khi máy chủ chưa cài thư viện: người dùng không làm gì được với
    thông tin đó (cách cài nằm trong README).
    """
    status = service.meaning_status(pdf_path)
    if status.state is Meaning.UNAVAILABLE:
        return
    working = status.state in (Meaning.DOWNLOADING, Meaning.READING)
    fragment(_meaning_panel, every=REFRESH_SECONDS if working else None)(service, pdf_path, status.state)


def _meaning_panel(service: NotebookService, pdf_path: str | None, drawn: Meaning) -> None:
    status = service.meaning_status(pdf_path)
    if status.state is not drawn:  # xong việc, hoặc sang bước khác: vẽ lại cả trang
        st.rerun()
    _title("Tìm theo nghĩa", {Meaning.ON: "Đang bật"}.get(status.state, ""), icon="meaning")
    if status.state is Meaning.DOWNLOADING:
        got = round(status.share * status.megabytes)
        _progress(status.share, f"Đang tải mô hình: {got}/{status.megabytes} MB. Bạn vẫn hỏi được trong lúc chờ.")
    elif status.state is Meaning.READING:
        _progress(status.share, "Đang đọc tài liệu để hiểu nghĩa…")
    elif status.state is Meaning.BROKEN:
        _note("Máy này không chạy được mô hình, nên ứng dụng chỉ so theo chữ.")
    elif status.state is Meaning.OFF:
        if status.error:
            _note(status.error)
        _note(
            "Hỏi bằng lời của bạn, không cần đúng chữ trong tài liệu. Cần tải mô hình "
            f"{status.megabytes} MB một lần; sau đó mọi thứ chạy ngay trên máy này."
        )
        st.button(
            "Tải tiếp" if status.error else "Tải và bật",
            key="nb_meaning_on",
            on_click=service.turn_on_meaning,
            **stretch(st.button),
        )
    else:
        _note("Hỏi bằng lời của bạn, không cần đúng chữ trong tài liệu.")


def _progress(share: float, label: str) -> None:
    components.render_html(components.progress_html(share, label))


# --------------------------------------------------------------------------- #
# Lịch sử
# --------------------------------------------------------------------------- #


def _history_section(state: NotebookState) -> None:
    history = state.history
    if not history:
        return
    _title("Đã xem gần đây", icon="clock")
    for index, query in enumerate(history):
        st.button(
            components.plain_label(query),
            key=f"nb_history_{index}",
            on_click=state.ask,
            args=(query,),
            **stretch(st.button),
        )


# --------------------------------------------------------------------------- #
# Thiết lập và xoá dữ liệu
# --------------------------------------------------------------------------- #


def _settings_section(state: NotebookState, storage: NotebookStorage, settings: Settings) -> None:
    # Khung tự mở khi đang chờ xác nhận xoá, để nút "Xoá hết"/"Giữ lại" không bị giấu.
    with st.expander("Thiết lập", expanded=state.confirming_reset):
        st.text_input("Tên notebook", key=NOTEBOOK_NAME_KEY, max_chars=60)
        # Dữ liệu thô chỉ có ích cho người phát triển: người dùng không thấy nút này
        # trừ khi máy chủ bật AI_NOTEBOOK_DEV.
        if settings.developer_mode:
            st.toggle(
                "Hiện thông tin kỹ thuật",
                key=DEBUG_TOGGLE_KEY,
                help="Hiện dữ liệu thô của câu trả lời: vùng mục tìm được, các khối và tên tệp ảnh.",
            )

        if not state.sources:
            return

        # Xoá là thao tác không hoàn tác được nên cần một bước xác nhận.
        if not state.confirming_reset:
            st.button("Xoá notebook…", key="nb_reset", on_click=state.request_reset, **stretch(st.button))
            return

        st.warning("Xoá mọi tài liệu đã tải lên và lịch sử xem của notebook này?")
        confirm, cancel = st.columns(2)
        confirm.button(
            "Xoá hết",
            key="nb_reset_confirm",
            type="primary",
            on_click=_reset,
            args=(state, storage),
            **stretch(st.button),
        )
        cancel.button("Giữ lại", key="nb_reset_cancel", on_click=state.cancel_reset, **stretch(st.button))


def _reset(state: NotebookState, storage: NotebookStorage) -> None:
    storage.clear()
    state.reset()
    state.flash("info", "Đã xoá notebook.")


def _footer(settings: Settings) -> None:
    hours = f"{settings.session_ttl_hours:g}"
    components.render_html(
        '<div class="nb-side-footer">'
        f"Tài liệu chỉ được lưu tạm và tự xoá sau {components.escape(hours)} giờ không dùng."
        f"<br>Phiên bản {components.escape(__version__)}"
        "</div>"
    )


# --------------------------------------------------------------------------- #
# Tiện ích
# --------------------------------------------------------------------------- #


def _title(text: str, meta: str = "", *, icon: str = "") -> None:
    components.render_html(components.side_title_html(text, meta, icon))


def _note(text: str) -> None:
    components.render_html(f'<div class="nb-side-note">{components.escape(text)}</div>')
