"""Khác biệt giữa các phiên bản Streamlit, gom về một chỗ.

Ứng dụng chạy được từ Streamlit 1.35 đến bản mới nhất. Hai API đã đổi theo cách
không tương thích ngược: tham số giãn bề ngang của nút (``use_container_width=True``
thành ``width="stretch"``) và tên của mảnh trang tự vẽ lại (``st.experimental_fragment``
thành ``st.fragment``).
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from functools import cache
from typing import Any

import streamlit as st


@cache
def _accepts_width(widget: Callable[..., Any]) -> bool:
    return "width" in inspect.signature(widget).parameters


def stretch(widget: Callable[..., Any]) -> dict[str, Any]:
    """Tham số để ``widget`` giãn hết bề ngang của khối chứa nó.

    >>> st.button("Thêm", **stretch(st.button))  # doctest: +SKIP
    """
    return {"width": "stretch"} if _accepts_width(widget) else {"use_container_width": True}


def fragment(function: Callable[..., None], *, every: float | None) -> Callable[..., None]:
    """``function`` thành một mảnh trang vẽ lại riêng, tự chạy lại sau mỗi ``every`` giây (nếu có)."""
    decorate = getattr(st, "fragment", None) or st.experimental_fragment
    return decorate(function, run_every=every)
