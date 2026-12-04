"""Thanh bên: nguồn tài liệu, dàn ý, lịch sử và các thiết lập.

Bố cục theo mô hình "Nguồn bên trái — nội dung ở giữa" của các ứng dụng sổ tay
tài liệu: mọi thứ dùng để *chọn cái sẽ đọc* nằm ở đây, vùng chính chỉ để đọc.
"""

from __future__ import annotations

import streamlit as st

from .. import __version__
from ..config import Settings
from ..models import DocumentOutline
from ..services import NotebookService, NotebookStorage, UploadError
from . import components
from .compat import stretch
from .data import load_outline
from .state import ACTIVE_SOURCE_KEY, DEBUG_TOGGLE_KEY, NOTEBOOK_NAME_KEY, NotebookState, Source

#: Dàn ý dài hơn ngần này mục thì đặt trong khung cuộn cao OUTLINE_HEIGHT px,
#: để các phần bên dưới (lịch sử, thiết lập) không bị đẩy ra khỏi màn hình.
OUTLINE_SCROLL_AFTER = 12
OUTLINE_HEIGHT = 420
#: Khoảng trắng rộng (em space) để thụt các mục con; dấu cách thường bị nút bấm cắt bỏ.
INDENT = "\u2003"


def render(
    state: NotebookState,
    service: NotebookService,
    storage: NotebookStorage,
    settings: Settings,
) -> None:
    with st.sidebar:
        components.render_html(
            f'<div class="nb-brand">{components.escape(settings.app_name)}</div>'
            f'<div class="nb-brand-version">Phiên bản {components.escape(__version__)}</div>'
        )
        st.text_input("Tên notebook", key=NOTEBOOK_NAME_KEY, max_chars=60)

        _sources_section(state, storage, settings)
        source = state.active_source
        if source is not None:
            outline, _error = load_outline(service, source.path)
            if outline is not None:
                _outline_section(state, outline)
        _history_section(state)
        _settings_section(state, storage)


# --------------------------------------------------------------------------- #
# Nguồn tài liệu
# --------------------------------------------------------------------------- #


def _sources_section(state: NotebookState, storage: NotebookStorage, settings: Settings) -> None:
    _title("Nguồn tài liệu")

    files = st.file_uploader(
        "Tải tệp PDF lên",
        type=["pdf"],
        accept_multiple_files=True,
        key=state.uploader_key,
        help=f"Tối đa {settings.max_upload_mb} MB mỗi tệp. Tệp chỉ được lưu tạm cho phiên làm việc này.",
    )
    if st.button("Thêm vào notebook", type="primary", disabled=not files, **stretch(st.button)):
        _add_uploads(state, storage, files)
        st.rerun()

    for flash in state.take_flashes():
        show = {"success": st.success, "error": st.error}.get(flash.level, st.info)
        show(components.plain_label(flash.text))

    sources = state.sources
    if not sources:
        _note("Chưa có tài liệu nào. Tải một tệp PDF lên để bắt đầu.")
        return

    paths = [source.path for source in sources]
    names = {source.path: source.name for source in sources}
    if st.session_state.get(ACTIVE_SOURCE_KEY) not in paths:
        st.session_state[ACTIVE_SOURCE_KEY] = paths[-1]
    st.radio(
        "Tài liệu đang đọc",
        options=paths,
        format_func=lambda path: components.plain_label(names.get(path, path)),
        key=ACTIVE_SOURCE_KEY,
    )


def _add_uploads(state: NotebookState, storage: NotebookStorage, files) -> None:
    added = 0
    for file in files or ():
        try:
            path = storage.save_upload(file.name, file.getvalue())
        except UploadError as error:
            state.flash("error", str(error))
        except OSError:
            state.flash("error", f"Không lưu được “{file.name}”. Hãy thử lại.")
        else:
            state.add_source(Source(name=file.name, path=str(path)))
            added += 1
    if added:
        state.flash("success", f"Đã thêm {added} tài liệu vào notebook.")
    state.reset_uploader()


# --------------------------------------------------------------------------- #
# Dàn ý
# --------------------------------------------------------------------------- #


def _outline_section(state: NotebookState, outline: DocumentOutline) -> None:
    _title("Dàn ý tài liệu")
    summary = [f"{outline.page_count} trang", f"{len(outline.headings)} mục"]
    if outline.figure_numbers:
        summary.append(f"{len(outline.figure_numbers)} hình")
    _note(" · ".join(summary))

    if not outline.headings:
        _note("Không nhận diện được tiêu đề đánh số nào (dạng “1. Tên mục” hoặc “III.2. Tên mục”).")
        return

    scrolls = len(outline.headings) > OUTLINE_SCROLL_AFTER
    with st.container(height=OUTLINE_HEIGHT, border=False) if scrolls else st.container():
        for index, heading in enumerate(outline.headings):
            st.button(
                INDENT * (min(heading.level, 3) - 1) + components.plain_label(heading.title),
                key=f"nb_outline_{index}",
                help=f"Trang {heading.page}",
                on_click=state.ask,
                args=(heading.title,),
                **stretch(st.button),
            )


# --------------------------------------------------------------------------- #
# Lịch sử
# --------------------------------------------------------------------------- #


def _history_section(state: NotebookState) -> None:
    history = state.history
    if not history:
        return
    _title("Đã xem gần đây")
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


def _settings_section(state: NotebookState, storage: NotebookStorage) -> None:
    _title("Thiết lập")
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

    st.warning("Xoá mọi tài liệu đã tải lên, ảnh đã cắt và lịch sử của phiên này?")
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


# --------------------------------------------------------------------------- #
# Tiện ích
# --------------------------------------------------------------------------- #


def _title(text: str) -> None:
    components.render_html(f'<div class="nb-side-title">{components.escape(text)}</div>')


def _note(text: str) -> None:
    components.render_html(f'<div class="nb-side-note">{components.escape(text)}</div>')
