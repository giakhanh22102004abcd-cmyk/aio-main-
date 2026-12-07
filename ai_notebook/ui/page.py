"""Lắp ráp trang: cấu hình, trạng thái, thanh bên và vùng đọc.

Notebook được giữ qua lần tải lại trang (F5): mã phiên nằm trên đường dẫn
(``?phien=...``) và danh sách tài liệu, tên notebook, lịch sử được ghi vào
``notebook.json`` của phiên sau mỗi lượt vẽ. Mở lại đường dẫn đó (trong 24 giờ
dữ liệu còn được giữ) là thấy lại notebook. Hệ quả: ai có đường dẫn này cũng mở
được notebook, như một đường dẫn chia sẻ.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from ..config import Settings, get_settings
from ..services import NotebookService, NotebookStorage
from . import i18n, reader, sidebar, theme
from .state import SESSION_PARAM, NotebookState


def run() -> None:
    """Vẽ toàn bộ ứng dụng. Streamlit gọi lại hàm này sau mỗi thao tác của người dùng."""
    settings = get_settings()
    st.set_page_config(
        page_title=settings.app_name,
        page_icon="📓",
        layout="centered",
        initial_sidebar_state="auto",  # mở sẵn trên máy tính, gập lại trên điện thoại
    )
    theme.inject_css()
    i18n.inject(settings)

    state = NotebookState(st.session_state)
    if state.is_new:  # phiên mới: dọn dữ liệu đã hết hạn, rồi mở lại notebook trên đường dẫn (nếu có)
        NotebookStorage.purge_stale(settings)
        _resume(state, settings)
    storage = NotebookStorage(settings, state.session_id)
    service = NotebookService(settings)

    # Vùng đọc chạy trước thanh bên: câu hỏi được trả lời ở đó, nên "Đã xem gần
    # đây" trong thanh bên có ngay câu vừa hỏi. Thứ tự gọi không đổi vị trí trên trang.
    reader.render(state, service, storage, settings)
    sidebar.render(state, service, storage, settings)
    _remember(state, storage)


def _resume(state: NotebookState, settings: Settings) -> None:
    """Mở lại notebook của mã phiên trên đường dẫn, nếu phiên đó còn được lưu.

    Chỉ nhận mã phiên do chính máy chủ tạo ra (thư mục phiên có ``notebook.json``),
    nên một đường dẫn tự bịa mã phiên không tạo được notebook mới.
    """
    session_id = str(st.query_params.get(SESSION_PARAM) or "")
    if not NotebookStorage.has_notebook(settings, session_id):
        return
    state.adopt_session(session_id)
    storage = NotebookStorage(settings, session_id)
    samples = {path.resolve() for path in settings.sample_pdfs}
    state.restore(
        storage.load_manifest(),
        allowed=lambda path: storage.owns(path) or Path(path).resolve() in samples,
    )
    state.mark_saved(state.snapshot())
    storage.touch()  # đã quay lại: tính lại hạn giữ dữ liệu từ bây giờ


def _remember(state: NotebookState, storage: NotebookStorage) -> None:
    """Ghi notebook xuống đĩa và giữ mã phiên trên đường dẫn — chỉ khi notebook có tài liệu."""
    snapshot = state.snapshot()
    if not snapshot["sources"]:
        if not state.is_saved(None):
            storage.drop_manifest()
            state.mark_saved(None)
        if SESSION_PARAM in st.query_params:
            del st.query_params[SESSION_PARAM]
        return
    if not state.is_saved(snapshot):
        try:
            storage.save_manifest(snapshot)
        except OSError:  # không ghi được thì chỉ mất khả năng mở lại sau F5, ứng dụng vẫn chạy
            return
        state.mark_saved(snapshot)
    if st.query_params.get(SESSION_PARAM) != state.session_id:
        st.query_params[SESSION_PARAM] = state.session_id
