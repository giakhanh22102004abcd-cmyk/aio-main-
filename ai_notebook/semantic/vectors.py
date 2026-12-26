"""Vectơ của mọi đoạn trong một tài liệu, và phép so chúng với câu hỏi.

Mỗi đoạn được mã hoá kèm tên mục và tiêu đề phụ của nó: đứng một mình, "tối đa
900.000 đồng/đêm" không nói đó là tiền gì. Đoạn có nhiều câu còn được mã hoá thêm
từng câu. Nhờ vậy câu trả lời nằm lọt trong một đoạn dài không bị các câu xung
quanh làm loãng, và giao diện chỉ được đúng câu đáng đọc.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ..pdf.search import Passage
from ..pdf.words import split_sentences
from .encoder import Encoder, Report


@dataclass(frozen=True)
class Match:
    """Độ gần nghĩa (cosine) của câu hỏi với một tài liệu."""

    #: Với từng đoạn, theo thứ tự trong tài liệu.
    passages: np.ndarray
    #: Với từng câu của các đoạn có nhiều câu (xem ``VectorIndex.sentences``).
    sentences: np.ndarray


class VectorIndex:
    """Vectơ của các đoạn và các câu. Dựng một lần cho mỗi tài liệu."""

    def __init__(self, passages: Sequence[Passage], encoder: Encoder, report: Report | None = None) -> None:
        self.size = len(passages)
        self._sentences: list[str] = []
        #: Đoạn → vị trí các câu của nó trong ``_sentences``; đoạn chỉ có một câu thì không có mặt.
        self._where: dict[int, range] = {}
        for index, passage in enumerate(passages):
            sentences = split_sentences(passage.text)
            if len(sentences) > 1:
                start = len(self._sentences)
                self._sentences += sentences
                self._where[index] = range(start, len(self._sentences))
        texts = [_described(passage, passage.text) for passage in passages]
        texts += [
            _described(passages[index], self._sentences[position])
            for index, positions in self._where.items()
            for position in positions
        ]
        vectors = encoder.encode_passages(texts, report)
        self._passages, self._parts = vectors[: self.size], vectors[self.size :]

    def match(self, query: np.ndarray) -> Match:
        """So vectơ câu hỏi với mọi đoạn: trung bình của cả đoạn và câu gần nhất trong đoạn."""
        passages = self._passages @ query
        if not self._where:
            return Match(passages, np.zeros(0, dtype=np.float32))
        sentences = self._parts @ query
        for index, positions in self._where.items():
            nearest = sentences[positions.start : positions.stop].max()
            passages[index] = (passages[index] + nearest) / 2
        return Match(passages, sentences)

    def sentences(self, index: int, match: Match) -> list[tuple[str, float]]:
        """Các câu của đoạn thứ ``index`` kèm độ gần nghĩa; rỗng nếu đoạn chỉ có một câu."""
        return [(self._sentences[at], float(match.sentences[at])) for at in self._where.get(index, ())]


def _described(passage: Passage, text: str) -> str:
    context = passage.context
    return f"{context}. {text}" if context else text
