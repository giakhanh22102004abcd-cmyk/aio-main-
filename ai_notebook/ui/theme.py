"""Bảng màu và CSS của giao diện.

``PALETTE`` là nguồn duy nhất cho màu sắc: CSS nhận chúng qua biến ``--nb-*``,
còn ``.streamlit/config.toml`` lặp lại bốn màu nền tảng cho các thành phần gốc
của Streamlit (kiểm thử bảo đảm hai nơi luôn khớp nhau).

Mọi cặp màu chữ/nền đều đạt tỉ lệ tương phản tối thiểu 4,5:1 của WCAG 2.2
(tiêu chí 1.4.3) — xem ``tests/test_ui_units.py`` và ``docs/DESIGN_REFERENCES.md``.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import streamlit as st

PALETTE = {
    "background": "#FAF8F3",  # nền trang: trắng ngà, dịu mắt khi đọc lâu
    "surface": "#F0EDE4",  # nền thanh bên, thẻ, ghi chú
    "border": "#D9D4C7",  # đường kẻ trang trí
    "text": "#1F2A24",  # chữ chính
    "muted": "#55615A",  # chữ phụ: chú thích, số trang
    "accent": "#1E6B3A",  # màu nhấn: nút chính, liên kết, điểm đánh dấu
    "accent_soft": "#E3EFE6",  # nền nhạt của nhãn mang màu nhấn
    "on_accent": "#FFFFFF",  # chữ trên nền màu nhấn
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


@lru_cache(maxsize=1)
def stylesheet() -> str:
    """CSS hoàn chỉnh: khai báo biến màu, theo sau là nội dung ``styles.css``."""
    variables = "".join(f"--nb-{name.replace('_', '-')}:{value};" for name, value in PALETTE.items())
    return f":root{{{variables}}}\n" + _STYLESHEET.read_text(encoding="utf-8")


def inject_css() -> None:
    st.markdown(f"<style>{stylesheet()}</style>", unsafe_allow_html=True)
