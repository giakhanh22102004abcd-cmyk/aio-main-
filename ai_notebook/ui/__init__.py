"""Tầng giao diện (Streamlit).

Đây là tầng duy nhất nhập ``streamlit``. Nó chỉ nói chuyện với tầng ``services``
và các mô hình trong ``ai_notebook.models``::

    page ── sidebar ─┐
         └─ reader ──┴── components ── theme (+ styles.css)
                          state · data · compat
"""

from .page import run

__all__ = ["run"]
