"""Nạp dữ liệu cho giao diện, có bộ nhớ đệm.

Dàn ý của một tài liệu chỉ phụ thuộc vào nội dung tệp, nên được giữ lại giữa các
lượt vẽ. Khoá đệm gồm đường dẫn, thời điểm sửa và kích thước: tải lại một tệp
cùng tên nhưng khác nội dung sẽ tự động tính lại.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import streamlit as st

from ..config import get_settings
from ..models import DocumentOutline
from ..services import NotebookService, PdfError

FILE_GONE = "Tệp không còn trên máy chủ. Hãy tải tài liệu lên lại."


# Lưu ý: st.cache_data bỏ qua các tham số có tên bắt đầu bằng dấu gạch dưới khi
# tính khoá đệm — vì vậy các tham số chỉ dùng làm khoá vẫn phải đặt tên thường.
@st.cache_data(show_spinner=False, max_entries=64)
def _cached_outline(
    path: str,
    modified_ns: int,
    size: int,
    reflow: bool,
) -> tuple[DocumentOutline | None, str]:
    del modified_ns, size  # chỉ để phân biệt các phiên bản của cùng một tệp
    service = NotebookService(replace(get_settings(), reflow_paragraphs=reflow))
    try:
        return service.outline(path), ""
    except PdfError as error:
        return None, str(error)


def load_outline(service: NotebookService, path: str) -> tuple[DocumentOutline | None, str]:
    """Dàn ý của tài liệu, hoặc ``(None, thông báo lỗi)`` nếu không đọc được tệp."""
    try:
        stat = Path(path).stat()
    except OSError:
        return None, FILE_GONE
    return _cached_outline(path, stat.st_mtime_ns, stat.st_size, service.settings.reflow_paragraphs)
