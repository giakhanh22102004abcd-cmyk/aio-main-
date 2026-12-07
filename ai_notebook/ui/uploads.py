"""Ô tải tệp PDF, dùng chung cho màn hình chào và thanh bên.

Tệp được thêm vào notebook ngay khi người dùng thả hoặc chọn xong — không cần
bấm thêm một nút xác nhận. Việc lưu chạy trong callback ``on_change`` của ô tải
tệp, tức là trước lượt vẽ kế tiếp, nên trang vẽ lại đã có tài liệu mới; ô tải
tệp được làm trống bằng cách đổi khoá (``NotebookState.reset_uploader``).

Ở mỗi lượt vẽ chỉ có **một** ô tải tệp: ở giữa trang khi notebook còn trống,
ở thanh bên khi đã có tài liệu.
"""

from __future__ import annotations

from collections.abc import Iterable

import streamlit as st

from ..services import NotebookStorage, UploadError
from .state import NotebookState, Source


def render_uploader(state: NotebookState, storage: NotebookStorage, *, label: str) -> None:
    st.file_uploader(
        label,
        type=["pdf"],
        accept_multiple_files=True,
        key=state.uploader_key,
        on_change=_on_upload,
        args=(state, storage),
    )


def _on_upload(state: NotebookState, storage: NotebookStorage) -> None:
    add_uploads(state, storage, st.session_state.get(state.uploader_key) or ())


def add_uploads(state: NotebookState, storage: NotebookStorage, files: Iterable) -> None:
    """Lưu các tệp vừa tải lên, thêm vào notebook và báo kết quả bằng thông báo một lần."""
    added = 0
    for file in files:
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
