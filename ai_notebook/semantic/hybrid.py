"""Trộn điểm chữ (BM25) với điểm nghĩa (vectơ) thành một bảng xếp hạng.

Hai cách sai ở những chỗ khác nhau. So theo chữ bỏ lỡ câu hỏi dùng từ khác tài
liệu ("cưới vợ" — "kết hôn"); so theo nghĩa lại dễ lẫn hai đoạn cùng chủ đề và
yếu với mã số, tên riêng. Trộn lại thì tốt hơn từng cách đứng riêng (bảng "Bỏ từng
phần" trong docs/BENCHMARK.md).

Hai loại điểm khác hẳn thang đo: cosine của E5 dồn trong khoảng 0,8–0,92, còn BM25
đi từ 0 tới vài chục. Mỗi loại được đưa về "hơn trung bình mấy độ lệch chuẩn" trên
chính tài liệu đó, rồi mới cộng theo trọng số.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from ..pdf.search import MAX_HITS, Findings, SearchIndex
from ..pdf.words import tokenize
from .encoder import Encoder
from .vectors import VectorIndex

#: Phần của điểm nghĩa trong điểm chung khi người dùng đặt câu hỏi. Chọn trên nửa chẵn của
#: XQuAD-vi; từ 0,5 tới 0,7 kết quả gần như nhau.
MEANING_WEIGHT = 0.6
#: …và khi họ gõ từ khoá: khi đó đúng chữ quan trọng hơn. Chọn trên 27 câu từ khoá của dự án.
KEYWORD_MEANING_WEIGHT = 0.4

#: Đoạn đứng đầu được coi là đủ gần câu hỏi khi
#: ``cosine + COVERAGE_BONUS · (phần câu hỏi được nhắc tới trong câu khớp nhất) ≥ SURE_SCORE``.
#: Đây là hồi quy logistic trên nửa chẵn của XQuAD-vi (tài liệu còn hoặc đã bỏ đoạn chứa
#: đáp án), viết gọn lại ở mức xác suất 0,2: giữ 96–97 % câu có đáp án, nhận ra 54–66 % câu
#: không có, tuỳ đoạn dài hay ngắn.
COVERAGE_BONUS = 0.15
SURE_SCORE = 0.895

#: Chỉ tô một câu khi nó hơn hẳn câu thứ hai trong cùng đoạn, tính bằng
#: ``cosine + SENTENCE_BONUS · (phần câu hỏi được nhắc tới)``. Tô nhầm câu bên cạnh thì tệ hơn
#: không tô: ở mức này, trên nửa chẵn của XQuAD-vi, 87 % câu được tô là câu chứa đáp án.
SENTENCE_BONUS = 0.1
SENTENCE_MARGIN = 0.04


def find(
    index: SearchIndex,
    vectors: VectorIndex,
    encoder: Encoder,
    query: str,
    *,
    keywords: bool = False,
    limit: int = MAX_HITS,
) -> Findings:
    """Các đoạn gần câu hỏi nhất, tính cả chữ lẫn nghĩa. ``keywords``: ``query`` là từ khoá, không phải câu hỏi."""
    corrected, terms = index.understand(query)
    if not terms or not len(index):
        return Findings(query=corrected)
    match = vectors.match(encoder.encode_query(corrected))
    weight = KEYWORD_MEANING_WEIGHT if keywords else MEANING_WEIGHT
    scores = blend(index.scores(terms), match.passages, weight)
    best = int(np.argmax(scores))
    sure = is_sure(float(match.passages[best]), index.closeness(terms, best))

    def best_sentence(position: int) -> str:
        rated = [
            (similarity + SENTENCE_BONUS * index.share_mentioned(terms, set(tokenize(text))), text)
            for text, similarity in vectors.sentences(position, match)
        ]
        return standout(rated)

    return Findings(
        hits=index.hits(scores, terms, limit=limit, best_sentence=best_sentence), sure=sure, query=corrected
    )


def standout(rated: Sequence[tuple[float, str]]) -> str:
    """Câu có điểm cao nhất, nếu nó hơn hẳn câu thứ hai; ngược lại là ""."""
    ranked = sorted(rated, key=lambda item: -item[0])
    if len(ranked) < 2 or ranked[0][0] - ranked[1][0] < SENTENCE_MARGIN:
        return ""
    return ranked[0][1]


def blend(lexical: Sequence[float], similarities: Sequence[float], weight: float = MEANING_WEIGHT) -> np.ndarray:
    """Điểm chung của từng đoạn; đoạn đứng đầu luôn dương."""
    mixed = weight * _standard(similarities) + (1 - weight) * _standard(lexical)
    # Tài liệu chỉ có một đoạn, hay mọi đoạn ngang nhau: không có gì để so, giữ tất cả.
    return mixed if mixed.max() > 0 else mixed + 1.0


def is_sure(similarity: float, coverage: float) -> bool:
    """Đoạn đứng đầu có đủ gần câu hỏi để coi là câu trả lời không."""
    return similarity + COVERAGE_BONUS * coverage >= SURE_SCORE


def _standard(values: Sequence[float]) -> np.ndarray:
    array = np.asarray(values, dtype=np.float64)
    spread = array.std()
    return (array - array.mean()) / spread if spread > 1e-9 else np.zeros_like(array)
