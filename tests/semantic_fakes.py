"""Mô hình giả cho kiểm thử: không tải gì, không cần onnxruntime.

``ConceptEncoder`` coi mỗi "khái niệm" là một chiều của vectơ, và biết vài cặp từ
đồng nghĩa. Nhờ đó "laptop" gần "máy tính xách tay" đúng như mô hình thật, nhưng kết
quả tính được bằng tay.
"""

from __future__ import annotations

import numpy as np

from ai_notebook.pdf.words import nfc

#: Khái niệm → các cách nói. Mỗi khái niệm là một chiều của vectơ.
CONCEPTS = (
    ("laptop", "máy tính xách tay", "thiết bị"),
    ("mất", "thất lạc"),
    ("cưới", "kết hôn"),
    ("nghỉ",),
    ("phép",),
    ("mật khẩu",),
    ("nhà", "từ xa"),
    ("tiền", "đồng", "lương"),
)


class ConceptEncoder:
    """Vectơ đếm khái niệm, cộng một chiều nền để câu nào cũng có độ dài khác 0."""

    def __init__(self) -> None:
        self.encoded: list[str] = []

    def encode_query(self, text: str) -> np.ndarray:
        return self._vector(text)

    def encode_passages(self, texts, report=None) -> np.ndarray:
        self.encoded += texts
        if report:
            report(len(texts), len(texts))
        return np.array([self._vector(text) for text in texts], dtype=np.float32).reshape(len(texts), len(CONCEPTS) + 1)

    @staticmethod
    def _vector(text: str) -> np.ndarray:
        lowered = nfc(text).lower()
        counts = [float(any(name in lowered for name in names)) for names in CONCEPTS]
        vector = np.array([0.5, *counts], dtype=np.float32)
        return vector / np.linalg.norm(vector)
