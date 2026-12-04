"""Khác biệt giữa các phiên bản Streamlit, gom về một chỗ.

Ứng dụng chạy được từ Streamlit 1.35 đến bản mới nhất. API duy nhất đã đổi theo
cách không tương thích ngược là tham số giãn bề ngang của nút:
``use_container_width=True`` (cũ) được thay bằng ``width="stretch"`` (mới).
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from functools import cache
from typing import Any


@cache
def _accepts_width(widget: Callable[..., Any]) -> bool:
    return "width" in inspect.signature(widget).parameters


def stretch(widget: Callable[..., Any]) -> dict[str, Any]:
    """Tham số để ``widget`` giãn hết bề ngang của khối chứa nó.

    >>> st.button("Thêm", **stretch(st.button))  # doctest: +SKIP
    """
    return {"width": "stretch"} if _accepts_width(widget) else {"use_container_width": True}
