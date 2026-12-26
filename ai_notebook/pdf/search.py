"""Tìm kiếm theo nội dung bằng BM25 — dùng khi người dùng không nhớ tên mục.

Tài liệu được chia thành các **đoạn** (mỗi ``PageBlock`` văn bản là một đoạn, đã
gắn tên mục và tiêu đề phụ đứng trên nó). Câu hỏi và các đoạn được tách thành từ
rồi chấm điểm bằng Okapi BM25::

    điểm(q, d) = Σ  idf(t) · tf · (k1 + 1) / (tf + k1 · (1 − b + b · |d| / độ_dài_TB))
                t∈q

    idf(t) = ln(1 + (N − n_t + 0,5) / (n_t + 0,5))

Một đoạn thường không nhắc lại điều tên mục đã nói: dưới "Phím tắt" chỉ ghi
"Ctrl + K tìm kiếm". Vì vậy từ chỉ có trong tên mục hoặc tiêu đề phụ cũng được
tính, như thể xuất hiện ``CONTEXT_WEIGHT`` lần trong một đoạn dài trung bình.

Hai quyết định riêng cho tiếng Việt:

* **So khớp không dấu, ưu tiên đúng dấu.** Khoá so khớp là từ đã bỏ dấu, nên gõ
  "gia ma" vẫn tìm ra "giả mã". Nhưng nếu người dùng *có* gõ dấu ("mã") mà đoạn
  văn chỉ chứa một từ khác dấu ("mà"), điểm của từ đó bị giảm một nửa.
* **Không dùng danh sách từ dừng, chỉ bỏ từ để hỏi.** Sau khi bỏ dấu, từ dừng và
  từ khoá trùng nhau ("là"/"lá", "mà"/"mã"); idf của BM25 đã tự hạ điểm những từ
  xuất hiện ở khắp nơi. Riêng từ để hỏi ("bao nhiêu", "thế nào", "gì", "không"…)
  thì phải bỏ: chúng hiếm khi có trong văn bản nên làm câu hỏi kiểu nói chuyện
  ("được nghỉ phép bao nhiêu ngày") không qua được ngưỡng "đa số từ phải có mặt".
  Từ đơn chỉ bị bỏ khi người dùng gõ đúng dạng có dấu ("là", không phải "lá");
  câu gõ không dấu chỉ bỏ các cụm như "bao nhieu". Nếu cả câu chỉ có từ để hỏi
  thì giữ nguyên.

Câu hỏi được ``spelling.Speller`` trả dấu và sửa chữ gõ sai trước khi chấm.

Mô-đun không dùng thư viện ngoài và không biết gì về giao diện: kết quả là các
``SearchHit`` gồm trích đoạn và vị trí những từ cần tô sáng.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Container, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise

from ..models import Heading, SearchHit
from .classify import is_bullet
from .document import PageBlock, PdfDocument
from .sections import detect_headings, primary_headings
from .spelling import Speller
from .text import clean_display_text
from .words import Word, nfc, split_sentences, tokenize, words

#: Mức bão hoà của tần suất từ: tf càng lớn, mỗi lần lặp thêm càng ít giá trị.
K1 = 1.5
#: Mức chuẩn hoá theo độ dài đoạn (0 = bỏ qua độ dài, 1 = chuẩn hoá hoàn toàn). Thấp hơn
#: mức 0,75 quen dùng: ở đây phần lớn đoạn chỉ là một câu hay một gạch đầu dòng, đoạn
#: dài hơn là vì nói đủ ý hơn chứ không phải vì lan man.
B = 0.4
#: Một từ của câu hỏi có trong tên mục hay tiêu đề phụ đáng giá bằng nửa lần xuất hiện trong đoạn.
CONTEXT_WEIGHT = 0.5
#: Số kết quả tối đa trả về.
MAX_HITS = 5
#: Phải nhắc tới từ 40 % câu hỏi trở lên (từ hiếm nặng hơn) mới coi là khớp. Chọn trên nửa
#: chẵn của XQuAD-vi: giữ 92–95 % câu có đáp án, nhận ra 54–67 % câu không có, tuỳ đoạn dài
#: hay ngắn (đo trên nửa còn lại: docs/BENCHMARK.md).
ENOUGH_COVERAGE = 0.4
#: Khi tính mức nhắc tới, từ có ở khắp tài liệu vẫn nặng ít nhất ngần này: tài liệu chỉ vài
#: đoạn thì từ nào cũng "quen thuộc", mà đoạn nhắc tới nó vẫn là khớp.
MIN_COVERAGE_IDF = 0.5
#: Bỏ các kết quả có điểm thấp hơn 35 % điểm của kết quả đứng đầu.
RELATIVE_SCORE_FLOOR = 0.35
#: Hệ số điểm khi người dùng gõ có dấu nhưng đoạn văn chỉ khớp dạng không dấu.
ACCENT_MISMATCH_WEIGHT = 0.5
#: Độ dài tối đa của trích đoạn hiển thị (ký tự); đoạn đứng đầu được hiện dài hơn.
EXCERPT_CHARS = 260
TOP_EXCERPT_CHARS = 480
#: Phần ngữ cảnh giữ lại phía trước từ khớp đầu tiên của trích đoạn (ký tự).
EXCERPT_LEAD = 60

#: Từ đơn dựng câu hỏi (từ để hỏi, tiểu từ cuối câu), viết đúng dạng có dấu.
QUESTION_WORDS = frozenset(
    {"gì", "nào", "đâu", "mấy", "ai", "sao", "thì", "là", "có", "không", "được", "chưa"}
    | {"nhỉ", "nhé", "ạ", "à", "ư", "hả", "vậy", "chứ"}
)
#: Từ nối các từ khác với nhau, nên không làm thành từ ghép: "mảng đã sắp xếp".
LINKING_WORDS = frozenset(
    {"đã", "đang", "sẽ", "phải", "cần", "cũng", "còn", "rồi", "các", "những", "mỗi", "một", "của", "và", "với", "cho"}
    | {"trong", "ngoài", "trên", "dưới", "trước", "sau", "khi", "để", "về", "theo", "từ", "đến", "tại", "vào", "ra"}
    | {"lên", "xuống", "qua", "bằng", "do", "vì", "nên", "hay", "hoặc", "nếu", "mà"}
)
#: Từ ngần này từ trở lên thì là một câu nói, không phải vài từ khoá.
SENTENCE_WORDS = 6
#: Cụm từ để hỏi; bỏ cả cụm, kể cả khi gõ không dấu ("bao nhieu").
QUESTION_PHRASES = (
    "bao nhiêu",
    "bao lâu",
    "bao giờ",
    "như thế nào",
    "thế nào",
    "ra sao",
    "làm sao",
    "tại sao",
    "vì sao",
    "ở đâu",
    "khi nào",
    "lúc nào",
    "là gì",
    "làm gì",
    "cái gì",
)

#: Dòng dẫn như "Ví dụ:", "Lưu ý:" — không nói gì khi đứng một mình, nên không bao giờ là kết quả.
LEAD_IN_WORDS = 3
#: Tiêu đề phụ dài nhất (ký tự): dòng in đậm dài hơn là câu nhấn mạnh trong thân bài.
MAX_LABEL_CHARS = 90

_WHITESPACE = re.compile(r"\s+")
#: Số thứ tự đầu tên mục: "4. ", "III.2 ", "2) ". Số La Mã đứng một mình phải có dấu
#: chấm theo sau, để "DIY…" hay "MC …" không bị coi là số.
_LEADING_NUMBER = re.compile(r"^\s*(?:(?:\d+|[IVXLCDM]+)(?:\.(?:\d+|[IVXLCDM]+))+[.):]?|[IVXLCDM]+[.):]|\d+[.):]?)\s+")
_LEADING_BULLET = re.compile(r"^(?:[•▪◦‣●○■□]|[-*–](?=\s))\s*")
ELLIPSIS = "…"


# --------------------------------------------------------------------------- #
# Chỉ mục
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Passage:
    """Một đoạn văn bản có thể tìm thấy, kèm nơi nó xuất hiện."""

    text: str
    page: int
    #: Tên mục chứa đoạn này ("" nếu đoạn đứng trước tiêu đề đầu tiên).
    section: str = ""
    #: Tiêu đề phụ (dòng in đậm không đánh số) đứng trên đoạn này: "Bài 3: Căn bậc hai…".
    label: str = ""
    #: Chính đoạn này là một tiêu đề phụ.
    is_label: bool = False

    @property
    def context(self) -> str:
        """Tên mục (bỏ số thứ tự) và tiêu đề phụ: "Chạy trên Windows. Phím tắt"."""
        return ". ".join(part for part in (_LEADING_NUMBER.sub("", self.section).strip(), self.label.strip()) if part)


@dataclass(frozen=True)
class Findings:
    """Kết quả của một lượt tìm."""

    hits: tuple[SearchHit, ...] = ()
    #: Đoạn đứng đầu đủ gần câu hỏi; ``False`` thì có thể tài liệu không nói về điều đó.
    sure: bool = True
    #: Câu đã dùng để tìm, sau khi trả dấu và sửa chữ.
    query: str = ""


@dataclass(frozen=True)
class QueryTerm:
    key: str
    #: Dạng có dấu mà người dùng gõ; ``None`` nếu họ gõ không dấu.
    accented: str | None = None


def parse_query(query: str) -> list[QueryTerm]:
    """Các từ khác nhau của câu hỏi, giữ thứ tự xuất hiện, đã bỏ từ để hỏi."""
    terms: dict[str, QueryTerm] = {}
    for word in content_words(list(words(nfc(query)))):
        if word.key not in terms:
            terms[word.key] = QueryTerm(word.key, word.surface if word.surface != word.key else None)
    return list(terms.values())


def content_words(found: Sequence[Word]) -> list[Word]:
    """``found`` bỏ đi các từ để hỏi; nếu không còn từ nào thì giữ nguyên.

    "được nghỉ phép bao nhiêu ngày" → "nghỉ phép ngày". Từ đơn chỉ bị bỏ khi câu
    có gõ dấu và từ được gõ đúng dạng trong ``QUESTION_WORDS``; cụm từ thì gõ
    không dấu cũng nhận ra.
    """
    typed_accents = any(not word.surface.isascii() for word in found)
    dropped = [typed_accents and word.surface in QUESTION_WORDS for word in found]
    for phrase in _PHRASES:
        for start in range(len(found) - len(phrase) + 1):
            if all(_typed_as(found[start + offset], form) for offset, form in enumerate(phrase)):
                dropped[start : start + len(phrase)] = [True] * len(phrase)
    kept = [word for word, drop in zip(found, dropped, strict=True) if not drop]
    return kept or list(found)


def asks_question(query: str) -> bool:
    """Câu để hỏi chứ không phải vài từ khoá.

    Có từ để hỏi bên cạnh các từ nội dung ("được nghỉ phép bao nhiêu ngày"), hoặc dài
    như một câu nói ("tắt cửa sổ rồi mà phần mềm cũ vẫn còn chạy").
    """
    found = list(words(nfc(query)))
    return len(content_words(found)) < len(found) or len(found) >= SENTENCE_WORDS


def _typed_as(word: Word, form: Word) -> bool:
    """``word`` là ``form`` gõ có dấu đúng như vậy, hoặc gõ không dấu."""
    return word.surface == form.surface or word.surface == form.key


_PHRASES = tuple(tuple(words(phrase)) for phrase in QUESTION_PHRASES)


class SearchIndex:
    """Chỉ mục BM25 trên một tập đoạn văn. Dựng một lần, tìm nhiều lần."""

    def __init__(self, passages: Sequence[Passage]) -> None:
        self.passages = tuple(passages)
        #: Số lần mỗi từ xuất hiện trong đoạn; 0 nếu từ chỉ có ở tên mục hoặc tiêu đề phụ.
        self._frequencies: list[dict[str, int]] = []
        self._surfaces: list[frozenset[str]] = []
        self._lengths: list[int] = []
        self._lead_ins = tuple(_is_lead_in(passage.text) for passage in self.passages)
        #: Các cặp từ đứng liền nhau đâu đó trong tài liệu.
        self._neighbours: set[tuple[str, str]] = set()
        for passage in self.passages:
            found = list(words(nfc(passage.text)))
            around = list(words(nfc(passage.context)))
            self._lengths.append(len(found))
            self._frequencies.append(dict.fromkeys((word.key for word in around), 0) | Counter(w.key for w in found))
            self._surfaces.append(frozenset(word.surface for word in (*found, *around)))
            self._neighbours.update(pairwise(word.key for word in found))
        self._average_length = (sum(self._lengths) / len(self._lengths)) if self._lengths else 0.0
        #: Chỉ mục đảo: từ → các đoạn có chứa nó. Truy vấn chỉ chấm điểm những đoạn này.
        self._postings: dict[str, list[int]] = {}
        for position, frequency in enumerate(self._frequencies):
            for key in frequency:
                self._postings.setdefault(key, []).append(position)

        self._speller: Speller | None = None

    def __len__(self) -> int:
        return len(self.passages)

    def correct(self, query: str) -> str:
        """``query`` đã trả dấu và sửa chữ gõ sai theo từ vựng của tài liệu (xem ``spelling``)."""
        if self._speller is None:
            self._speller = Speller(f"{passage.context}. {passage.text}" for passage in self.passages)
        return self._speller.correct(query)

    def understand(self, query: str) -> tuple[str, list[QueryTerm]]:
        """Câu sau khi trả dấu, sửa chữ, và các từ dùng để so với tài liệu."""
        corrected = self.correct(query)
        return corrected, parse_query(corrected)

    def idf(self, key: str) -> float:
        """Độ hiếm của một từ; luôn dương, kể cả khi từ có mặt ở mọi đoạn."""
        containing = len(self._postings.get(key, ()))
        return math.log(1 + (len(self.passages) - containing + 0.5) / (containing + 0.5))

    def score(self, terms: Sequence[QueryTerm], index: int) -> float:
        """Điểm BM25 của đoạn thứ ``index`` với các từ của câu hỏi."""
        frequency, length = self._frequencies[index], self._lengths[index]
        norm = K1 * (1 - B + B * length / self._average_length) if self._average_length else K1
        total = 0.0
        for term in terms:
            count = frequency.get(term.key)
            if count is None:
                continue
            weight = 1.0
            if term.accented is not None and term.accented not in self._surfaces[index]:
                weight = ACCENT_MISMATCH_WEIGHT
            # Từ mượn của tên mục thì đoạn ngắn hay dài cũng như nhau.
            count, norm_here = (count, norm) if count else (CONTEXT_WEIGHT, K1)
            total += weight * self.idf(term.key) * count * (K1 + 1) / (count + norm_here)
        return total

    def scores(self, terms: Sequence[QueryTerm]) -> list[float]:
        """Điểm BM25 của mọi đoạn, theo thứ tự trong tài liệu (0 nếu đoạn không có từ nào)."""
        totals = [0.0] * len(self.passages)
        for index in {index for term in terms for index in self._postings.get(term.key, ())}:
            totals[index] = self.score(terms, index)
        return totals

    def coverage(self, terms: Sequence[QueryTerm], index: int) -> float:
        """Đoạn thứ ``index`` nhắc tới bao nhiêu phần câu hỏi (0–1), từ hiếm nặng hơn từ thường."""
        return self.share_mentioned(terms, self._frequencies[index])

    def share_mentioned(self, terms: Sequence[QueryTerm], keys: Container[str]) -> float:
        """Như ``coverage``, cho một tập từ bất kỳ (chẳng hạn các từ của một câu trong đoạn)."""
        weights = [(max(self.idf(term.key), MIN_COVERAGE_IDF), term.key in keys) for term in terms]
        total = sum(weight for weight, _present in weights)
        return sum(weight for weight, present in weights if present) / total if total else 0.0

    def closeness(self, terms: Sequence[QueryTerm], index: int) -> float:
        """Như ``coverage``, nhưng tính trên câu khớp nhất của đoạn.

        Đoạn càng dài càng dễ nhắc tới đủ các từ ở những chỗ không liên quan tới nhau;
        câu trả lời thật thì các từ thường nằm chung một câu.
        """
        sentences = split_sentences(self.passages[index].text)
        if len(sentences) < 2:
            return self.coverage(terms, index)
        around = set(tokenize(self.passages[index].context))
        return max(self.share_mentioned(terms, around.union(tokenize(text))) for text in sentences)

    def search(self, query: str, limit: int = MAX_HITS) -> list[SearchHit]:
        """Các đoạn khớp với từ khoá, điểm cao đứng trước; hoà điểm thì theo thứ tự trong tài liệu."""
        return list(self.find(query, strict=True, limit=limit).hits)

    def find(self, query: str, *, strict: bool, limit: int = MAX_HITS) -> Findings:
        """Xếp hạng các đoạn theo chữ.

        ``strict`` dành cho từ khoá: đoạn không nhắc đủ câu hỏi (``ENOUGH_COVERAGE``)
        bị loại, không còn đoạn nào thì trả về rỗng. Tiếng Việt phần lớn là từ hai âm
        tiết, nên khớp một âm tiết lẻ ("đặt" trong "cài đặt") thường là nhiễu.

        Câu hỏi như khi nói chuyện hay dùng chữ khác tài liệu, lọc như vậy sẽ mất cả
        đoạn đúng. Khi đó (``strict=False``) mọi đoạn đều được xét, và ``sure`` cho
        biết đoạn đứng đầu có đủ gần câu hỏi không.
        """
        corrected, terms = self.understand(query)
        if not terms or not self.passages:
            return Findings(query=corrected)
        scores = self.scores(terms)
        if strict:
            scores = [
                score if score and self.coverage(terms, index) >= ENOUGH_COVERAGE else 0.0
                for index, score in enumerate(scores)
            ]
        best = max(range(len(scores)), key=scores.__getitem__)
        if not scores[best]:
            return Findings(sure=False, query=corrected)
        sure = strict or self.closeness(terms, best) >= ENOUGH_COVERAGE
        return Findings(hits=self.hits(scores, terms, limit=limit), sure=sure, query=corrected)

    def hits(
        self,
        scores: Sequence[float],
        terms: Sequence[QueryTerm],
        *,
        limit: int = MAX_HITS,
        best_sentence: Callable[[int], str] | None = None,
    ) -> tuple[SearchHit, ...]:
        """Kết quả để hiển thị từ điểm của từng đoạn; bỏ các đoạn kém xa đoạn đứng đầu.

        ``best_sentence(i)``, nếu có, cho biết câu đáng đọc nhất của đoạn thứ ``i``
        ("" nếu không câu nào trội hẳn).
        """
        scores = self._ranking(scores)
        ranked = sorted(range(len(scores)), key=lambda index: (-scores[index], index))
        floor = scores[ranked[0]] * RELATIVE_SCORE_FLOOR if ranked else 0.0
        marker = Marker(self._forms_to_mark(terms), self._compounds(terms))
        found = []
        for index in ranked[:limit]:
            if scores[index] < floor or scores[index] <= 0:
                break
            passage = self.passages[index]
            matched = tuple(term.key for term in terms if term.key in self._frequencies[index])
            sentence = best_sentence(index) if best_sentence else ""
            excerpt, spans, focus = excerpt_around(
                passage.text,
                matched,
                sentence,
                max_chars=EXCERPT_CHARS if found else TOP_EXCERPT_CHARS,
                marker=marker,
            )
            found.append(
                SearchHit(
                    text=excerpt,
                    page=passage.page,
                    section=passage.section,
                    label=passage.label,
                    score=round(float(scores[index]), 4),
                    spans=spans,
                    focus=focus,
                    terms=matched,
                )
            )
        return tuple(found)

    def _forms_to_mark(self, terms: Sequence[QueryTerm]) -> dict[str, str]:
        """Từ nào chỉ được tô khi đúng cả dấu.

        Tài liệu có "dùng" thì người gõ "dùng" không cần thấy "dụng" trong "ứng dụng"
        sáng lên. Còn khi tài liệu không có dạng đã gõ (gõ sai dấu, PDF mất dấu) thì
        dạng nào cũng tô.
        """
        return {
            term.key: term.accented
            for term in terms
            if term.accented is not None
            and any(term.accented in self._surfaces[index] for index in self._postings.get(term.key, ()))
        }

    def _compounds(self, terms: Sequence[QueryTerm]) -> frozenset[tuple[str, str]]:
        """Từ ghép: hai từ liền nhau của câu hỏi mà tài liệu cũng viết liền, như ("cong", "tac")."""
        return frozenset(
            (first.key, second.key)
            for first, second in pairwise(terms)
            if (first.key, second.key) in self._neighbours
            and not LINKING_WORDS.intersection((first.accented or first.key, second.accented or second.key))
        )

    def _ranking(self, scores: Sequence[float]) -> list[float]:
        """Điểm để xếp hạng: tiêu đề phụ nhường chỗ cho nội dung của nó, dòng dẫn thì bỏ.

        Hỏi "xin nghỉ phép như thế nào" thì dòng "Cách xin nghỉ phép" khớp nhất, nhưng
        thứ cần đọc là đoạn ngay bên dưới. Đoạn đó nhận điểm của tiêu đề phụ (nếu điểm
        của nó thấp hơn), còn tiêu đề phụ đứng ngay sau.
        """
        ranking = [0.0 if lead_in else float(score) for lead_in, score in zip(self._lead_ins, scores, strict=True)]
        for index, passage in enumerate(self.passages):
            if not passage.is_label:
                continue
            below = next((at for at in range(index + 1, len(ranking)) if not self._lead_ins[at]), None)
            if below is None or self.passages[below].label != passage.text:
                continue
            ranking[below] = max(ranking[below], ranking[index])
            if ranking[index] == ranking[below]:
                ranking[index] = math.nextafter(ranking[index], -math.inf)
        return ranking


# --------------------------------------------------------------------------- #
# Trích đoạn
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Marker:
    """Chọn những từ khớp đáng tô sáng trong trích đoạn."""

    #: Từ (không dấu) → dạng có dấu duy nhất được tô; từ không có ở đây thì dạng nào cũng tô.
    forms: Mapping[str, str] = field(default_factory=dict)
    #: Từ ghép của câu hỏi. Hỏi "công tác" thì chữ "công" lẻ trong "công cộng" không nói lên gì.
    compounds: frozenset[tuple[str, str]] = frozenset()

    def spans(self, flat: str, wanted: set[str]) -> tuple[tuple[int, int], ...]:
        """Vị trí ``(đầu, cuối)`` của các từ được tô trong ``flat``."""
        found = list(words(flat))
        keys = ["", *(word.key for word in found), ""]
        parts = {key for pair in self.compounds for key in pair}
        marked, whole = [], []
        for index, word in enumerate(found):
            if word.key not in wanted or self.forms.get(word.key, word.surface) != word.surface:
                continue
            marked.append((word.start, word.end))
            before, after = (keys[index], word.key), (word.key, keys[index + 2])
            if word.key not in parts or before in self.compounds or after in self.compounds:
                whole.append((word.start, word.end))
        return tuple(whole or marked)  # chỉ có nửa từ ghép thì vẫn tô, để thấy vì sao đoạn này khớp


def make_excerpt(
    text: str,
    keys: Sequence[str],
    max_chars: int = EXCERPT_CHARS,
    marker: Marker | None = None,
) -> tuple[str, tuple[tuple[int, int], ...]]:
    """Trích đoạn dài tối đa ``max_chars`` và vị trí ``(đầu, cuối)`` của các từ khớp trong đó.

    Đoạn dài hơn giới hạn thì lấy cửa sổ chứa **nhiều từ khác nhau của câu hỏi
    nhất** (hoà thì lấy cửa sổ đứng trước), cắt tại ranh giới từ và đánh dấu
    phần bị lược bằng dấu "…". Dấu đầu dòng của mục danh sách được bỏ đi.
    """
    wanted = set(keys)
    flat = _flatten(text)
    if len(flat) > max_chars:
        flat = _best_window(flat, wanted, max_chars)
    return flat, (marker or Marker()).spans(flat, wanted)


def excerpt_around(
    text: str,
    keys: Sequence[str],
    sentence: str = "",
    max_chars: int = EXCERPT_CHARS,
    marker: Marker | None = None,
) -> tuple[str, tuple[tuple[int, int], ...], tuple[int, int] | None]:
    """Như ``make_excerpt``, nhưng ưu tiên giữ trọn ``sentence`` và cho biết nó nằm ở đâu.

    ``sentence`` là một câu nguyên văn của đoạn, đã gộp khoảng trắng. Không có câu nào
    (hoặc không thấy nó trong đoạn) thì vị trí trả về là ``None``.
    """
    flat = _flatten(text)
    start = flat.find(_flatten(sentence)) if sentence else -1
    if start < 0:
        excerpt, spans = make_excerpt(text, keys, max_chars, marker)
        return excerpt, spans, None
    end = start + len(_flatten(sentence))
    if len(flat) > max_chars:
        # Giữ phần đứng trước câu nếu còn chỗ: bắt đầu từ đầu đoạn thì dễ đọc hơn.
        first = 0 if end <= max_chars else start
        flat, offset = _cut(flat, first, max_chars)
        start, end = start + offset, min(end + offset, len(flat))
    return flat, (marker or Marker()).spans(flat, set(keys)), (start, end)


def _flatten(text: str) -> str:
    """Một dòng, không dấu đầu dòng của mục danh sách."""
    return _LEADING_BULLET.sub("", _WHITESPACE.sub(" ", nfc(text)).strip())


def _best_window(flat: str, wanted: set[str], max_chars: int) -> str:
    matches = [word for word in words(flat) if word.key in wanted]
    start = 0
    if matches:
        best = 0
        for anchor in matches:
            window_start = max(anchor.start - EXCERPT_LEAD, 0)
            covered = {m.key for m in matches if window_start <= m.start and m.end <= window_start + max_chars}
            if len(covered) > best:
                best, start = len(covered), window_start
    return _cut(flat, start, max_chars)[0]


def _cut(flat: str, start: int, max_chars: int) -> tuple[str, int]:
    """Cửa sổ ``max_chars`` ký tự từ ``start``, cắt ở ranh giới từ, và độ lệch vị trí sau khi cắt."""
    end = min(start + max_chars, len(flat))
    if start > 0 and flat[start - 1] != " ":  # tiến tới đầu một từ để không cắt đôi nó
        space = flat.find(" ", start)
        start = space + 1 if 0 <= space < end else start
    if end < len(flat):
        space = flat.rfind(" ", start, end)
        end = space if space > start else end

    excerpt = flat[start:end].strip()
    prefix = ELLIPSIS + " " if start > 0 else ""
    suffix = " " + ELLIPSIS if end < len(flat) else ""
    return f"{prefix}{excerpt}{suffix}", len(prefix) - start


# --------------------------------------------------------------------------- #
# Từ tài liệu tới kết quả
# --------------------------------------------------------------------------- #


def collect_passages(doc: PdfDocument, headings: Sequence[Heading] | None = None) -> list[Passage]:
    """Mọi đoạn thân bài của tài liệu, mỗi đoạn gắn với mục và tiêu đề phụ đứng trên nó.

    Trang mục lục bị bỏ qua (ở đó chỉ có tên mục), và bản thân các dòng tiêu đề
    cũng không được lập chỉ mục: tìm theo tên mục đã có ``find_section`` lo.
    Các dòng liền nhau của một khung mã được gộp thành một đoạn, bỏ số dòng ở lề.
    """
    candidates = list(headings) if headings is not None else detect_headings(doc)
    heading_at = {(h.page_index, round(h.y0, 1)): h for h in primary_headings(candidates)}

    passages: list[Passage] = []
    section = label = ""
    for page_index in range(doc.page_count):
        if doc.is_toc_page(page_index):
            continue
        in_code = False  # khối liền trước (cùng trang, cùng mục) là mã
        for block in doc.blocks(page_index):
            if not block.is_text or not block.text.strip():
                in_code = False
                continue
            heading = heading_at.get((page_index, round(block.rect.y0, 1)))
            if heading is not None and not block.mono:
                section, label, in_code = heading.title, "", False
                continue
            if _is_label(block):
                # Bản thân tiêu đề phụ cũng là một đoạn: "Bài 2: Lần xuất hiện cuối cùng".
                passages.append(Passage(text=block.text, page=block.page, section=section, is_label=True))
                label, in_code = block.text, False
                continue
            if not _is_code(block):
                passages.append(Passage(text=block.text, page=block.page, section=section, label=label))
                in_code = False
                continue
            code = clean_display_text("\n".join(row.body for row in block.rows))
            if in_code:
                passages[-1] = replace(passages[-1], text=f"{passages[-1].text}\n{code}")
            else:
                passages.append(Passage(text=code, page=block.page, section=section, label=label))
            in_code = True
    return passages


def _is_lead_in(text: str) -> bool:
    return text.rstrip().endswith(":") and len(tokenize(text)) <= LEAD_IN_WORDS


def _is_code(block: PageBlock) -> bool:
    """Khối thuộc một khung mã: chữ đơn cách, hoặc có số dòng in ở lề."""
    return block.mono or any(row.line_number for row in block.rows)


def _is_label(block: PageBlock) -> bool:
    """Tiêu đề phụ: cả dòng in đậm, ngắn, không phải mục danh sách hay nhãn dẫn vào ("Ví dụ:")."""
    text = block.text.strip()
    return (
        block.bold
        and not _is_code(block)
        and len(text) <= MAX_LABEL_CHARS
        and "\n" not in text
        and not is_bullet(text)
        and not text.endswith((":", ".", ";", ","))
    )


def search_index(doc: PdfDocument, headings: Sequence[Heading] | None = None) -> SearchIndex:
    """Chỉ mục của ``doc``, dựng ở lần tìm đầu tiên rồi nhớ cùng tài liệu.

    Các lần sau chỉ còn chi phí của bản thân truy vấn.
    """
    return doc.memo("search_index", lambda: SearchIndex(collect_passages(doc, headings)))


def search_document(
    doc: PdfDocument,
    query: str,
    headings: Sequence[Heading] | None = None,
    limit: int = MAX_HITS,
) -> list[SearchHit]:
    """Tìm từ khoá ``query`` trong nội dung của ``doc``."""
    return search_index(doc, headings).search(query, limit)


def titles_containing(headings: Sequence[Heading], query: str, limit: int = 3) -> list[Heading]:
    """Các tiêu đề chính chứa **mọi** từ của câu hỏi (so khớp không dấu), theo thứ tự xuất hiện.

    Tiêu đề không nằm trong chỉ mục tìm kiếm. Hàm này lo trường hợp từ cần tìm chỉ
    xuất hiện ở tên mục: "giả mã" → ``4. Giả mã``.
    """
    wanted = {term.key for term in parse_query(query)}
    if not wanted:
        return []
    matching = [heading for heading in primary_headings(headings) if wanted <= set(tokenize(heading.title))]
    return matching[:limit]
