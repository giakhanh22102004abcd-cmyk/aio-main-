"""Nơi duy nhất nạp PyMuPDF.

PyMuPDF đổi tên mô-đun từ ``fitz`` sang ``pymupdf`` (từ bản 1.24.3) và các bản
mới cảnh báo khi còn dùng tên cũ. Nạp qua đây để phần còn lại của dự án chạy
được trên cả hai, không phụ thuộc vào tên nào đang có trong môi trường.
"""

from __future__ import annotations

try:
    import pymupdf
except ImportError:  # PyMuPDF < 1.24.3
    import fitz as pymupdf

__all__ = ["pymupdf"]
