"""Bảng màu và CSS của giao diện.

``PALETTE`` là nguồn duy nhất cho màu sắc: CSS nhận chúng qua biến ``--nb-*``,
còn ``.streamlit/config.toml`` lặp lại bốn màu nền tảng cho các thành phần gốc
của Streamlit (kiểm thử bảo đảm hai nơi luôn khớp nhau).

Ý tưởng của bảng màu là trang vở khi học: nền giấy trắng (ảnh cắt từ PDF cũng
nền trắng nên hoà vào trang thay vì nổi thành từng ô), chữ màu mực xanh đen, một
màu nhấn xanh mực bút bi cho thao tác chính và vùng đang chọn, và màu vàng bút
dạ quang chỉ dùng để tô từ khớp khi tìm kiếm.

Mọi cặp màu chữ/nền đều đạt tỉ lệ tương phản tối thiểu 4,5:1 của WCAG 2.2
(tiêu chí 1.4.3); viền của ô nhập đạt 3:1 (tiêu chí 1.4.11) — xem
``tests/test_ui_units.py`` và ``docs/DESIGN_REFERENCES.md``.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import streamlit as st

from ..config import Settings

PALETTE = {
    "background": "#FFFFFF",  # nền vùng đọc: giấy trắng, cùng nền với ảnh cắt từ PDF
    "surface": "#F4F6F9",  # nền thanh bên, thẻ kết quả, ghi chú
    "surface_strong": "#E8ECF2",  # nền khi rê chuột lên một dòng của danh sách
    "border": "#DDE2EA",  # đường kẻ trang trí, viền thẻ
    "control": "#7D879A",  # viền ô nhập và vùng thả tệp (thành phần cần nhận ra được)
    "text": "#18202E",  # chữ chính: mực xanh đen
    "muted": "#566173",  # chữ phụ: chú thích, số trang
    "accent": "#2549B8",  # màu nhấn: nút chính, liên kết, mục đang đọc
    "accent_soft": "#E9EEFB",  # nền nhạt của nhãn và dòng đang chọn
    "on_accent": "#FFFFFF",  # chữ trên nền màu nhấn
    "mark": "#FFE27A",  # bút dạ quang: từ khớp trong kết quả tìm kiếm, vùng bôi đen
    "danger": "#B42318",  # nút xác nhận thao tác không hoàn tác được ("Xoá hết")
}

_STYLESHEET = Path(__file__).with_name("styles.css")


def relative_luminance(hex_color: str) -> float:
    """Độ sáng tương đối theo định nghĩa của WCAG (0 = đen, 1 = trắng)."""
    value = hex_color.lstrip("#")
    channels = [int(value[index : index + 2], 16) / 255 for index in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    red, green, blue = linear
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(foreground: str, background: str) -> float:
    """Tỉ lệ tương phản WCAG giữa hai màu, từ 1 (giống hệt) đến 21 (đen trên trắng)."""
    lighter, darker = sorted(
        (relative_luminance(foreground), relative_luminance(background)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)


def _css_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


@lru_cache(maxsize=1)
def stylesheet() -> str:
    """CSS hoàn chỉnh: khai báo biến màu và nhãn tiếng Việt, theo sau là nội dung ``styles.css``.

    Ô tải tệp của Streamlit chỉ có chữ tiếng Anh; ``styles.css`` thay chúng bằng
    các nhãn dưới đây (qua ``content: var(...)``), để cả ứng dụng nói một thứ tiếng.
    """
    variables = "".join(f"--nb-{name.replace('_', '-')}:{value};" for name, value in PALETTE.items())
    labels = {
        "upload-title": "Kéo thả tệp PDF vào đây",
        "upload-limit": f"Tối đa {Settings().max_upload_mb} MB mỗi tệp",
        "upload-button": "Chọn tệp",
    }
    variables += "".join(f"--nb-{name}:{_css_string(text)};" for name, text in labels.items())
    return f":root{{{variables}}}\n" + _STYLESHEET.read_text(encoding="utf-8")


def inject_css() -> None:
    st.markdown(f"<style>{stylesheet()}</style>", unsafe_allow_html=True)
