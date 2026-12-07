"""Lắp ráp trang: cấu hình, trạng thái, thanh bên và vùng đọc."""

from __future__ import annotations

import streamlit as st

from ..config import get_settings
from ..services import NotebookService, NotebookStorage
from . import reader, sidebar, theme
from .state import NotebookState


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

    state = NotebookState(st.session_state)
    if state.is_new:  # phiên mới: nhân tiện dọn dữ liệu của các phiên đã hết hạn
        NotebookStorage.purge_stale(settings)
    storage = NotebookStorage(settings, state.session_id)
    service = NotebookService(settings)

    # Vùng đọc chạy trước thanh bên: câu hỏi được trả lời ở đó, nên "Đã xem gần
    # đây" trong thanh bên có ngay câu vừa hỏi. Thứ tự gọi không đổi vị trí trên trang.
    reader.render(state, service, storage, settings)
    sidebar.render(state, service, storage, settings)
