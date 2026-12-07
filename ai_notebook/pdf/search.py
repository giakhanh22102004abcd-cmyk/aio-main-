"""Tìm kiếm theo nội dung bằng BM25 — dùng khi người dùng không nhớ tên mục.

Tài liệu được chia thành các **đoạn** (mỗi ``PageBlock`` văn bản là một đoạn, đã
gắn tên mục chứa nó). Câu hỏi và các đoạn được tách thành từ rồi chấm điểm bằng
Okapi BM25::

    điểm(q, d) = Σ  idf(t) · tf · (k1 + 1) / (tf + k1 · (1 − b + b · |d| / độ_dài_TB))
                t∈q

    idf(t) = ln(1 + (N − n_t + 0,5) / (n_t + 0,5))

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

Mô-đun không dùng thư viện ngoài và không biết gì về giao diện: kết quả là các
``SearchHit`` gồm trích đoạn và vị trí những từ cần tô sáng.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace

from ..models import Heading, SearchHit
from .document import PageBlock, PdfDocument
from .sections import detect_headings, primary_headings
from .text import clean_display_text, normalize

#: Mức bão hoà của tần suất từ: tf càng lớn, mỗi lần lặp thêm càng ít giá trị.
K1 = 1.5
#: Mức chuẩn hoá theo độ dài đoạn (0 = bỏ qua độ dài, 1 = chuẩn hoá hoàn toàn).
B = 0.75
#: Số kết quả tối đa trả về.
MAX_HITS = 5
#: Bỏ các kết quả có điểm thấp hơn 35 % điểm của kết quả đứng đầu.
RELATIVE_SCORE_FLOOR = 0.35
#: Hệ số điểm khi người dùng gõ có dấu nhưng đoạn văn chỉ khớp dạng không dấu.
ACCENT_MISMATCH_WEIGHT = 0.5
#: Độ dài tối đa của trích đoạn hiển thị (ký tự).
EXCERPT_CHARS = 260
#: Phần ngữ cảnh giữ lại phía trước từ khớp đầu tiên của trích đoạn (ký tự).
EXCERPT_LEAD = 60

#: Từ đơn dựng câu hỏi (từ để hỏi, tiểu từ cuối câu), viết đúng dạng có dấu.
QUESTION_WORDS = frozenset(
    {"gì", "nào", "đâu", "mấy", "ai", "sao", "thì", "là", "có", "không", "được", "chưa"}
    | {"nhỉ", "nhé", "ạ", "à", "ư", "hả", "vậy", "chứ"}
)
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

_WORD = re.compile(r"[^\W_]+")
_WHITESPACE = re.compile(r"\s+")
_LEADING_BULLET = re.compile(r"^(?:[•▪◦‣●○■□]|[-*–](?=\s))\s*")
ELLIPSIS = "…"


# --------------------------------------------------------------------------- #
# Tách từ
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Word:
    """Một từ trong văn bản: khoá so khớp (không dấu), dạng gốc và vị trí."""

    key: str
    surface: str
    start: int
    end: int


def words(text: str) -> Iterator[Word]:
    """Các từ của ``text`` theo thứ tự. Chữ và số là từ; dấu câu và ``_`` là ranh giới.

    ``text`` phải ở dạng dựng sẵn (NFC): ở dạng tách rời, dấu thanh là ký tự riêng
    và sẽ cắt đôi từ. Vị trí trả về tính trên chính chuỗi được đưa vào.
    """
    for match in _WORD.finditer(text):
        surface = match.group().lower()
        key = surface if surface.isascii() else normalize(surface)
        if key and " " not in key:  # bỏ qua từ viết bằng hệ chữ không chuyển được về a–z
            yield Word(key=key, surface=surface, start=match.start(), end=match.end())


def tokenize(text: str) -> list[str]:
    """Khoá so khớp của từng từ: ``"Độ phức tạp O(log n)"`` → ``["do", "phuc", "tap", "o", "log", "n"]``."""
    return [word.key for word in words(_nfc(text))]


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


@dataclass(frozen=True)
class QueryTerm:
    key: str
    #: Dạng có dấu mà người dùng gõ; ``None`` nếu họ gõ không dấu.
    accented: str | None = None


def parse_query(query: str) -> list[QueryTerm]:
    """Các từ khác nhau của câu hỏi, giữ thứ tự xuất hiện, đã bỏ từ để hỏi."""
    terms: dict[str, QueryTerm] = {}
    for word in content_words(list(words(_nfc(query)))):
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
    """Câu hỏi có từ để hỏi bên cạnh các từ nội dung ("được nghỉ phép bao nhiêu ngày")."""
    found = list(words(_nfc(query)))
    return len(content_words(found)) < len(found)


def _typed_as(word: Word, form: Word) -> bool:
    """``word`` là ``form`` gõ có dấu đúng như vậy, hoặc gõ không dấu."""
    return word.surface == form.surface or word.surface == form.key


_PHRASES = tuple(tuple(words(phrase)) for phrase in QUESTION_PHRASES)


class SearchIndex:
    """Chỉ mục BM25 trên một tập đoạn văn. Dựng một lần, tìm nhiều lần."""

    def __init__(self, passages: Sequence[Passage]) -> None:
        self.passages = tuple(passages)
        self._frequencies: list[Counter[str]] = []
        self._surfaces: list[frozenset[str]] = []
        for passage in self.passages:
            found = list(words(_nfc(passage.text)))
            self._frequencies.append(Counter(word.key for word in found))
            self._surfaces.append(frozenset(word.surface for word in found))
        self._lengths = [sum(frequency.values()) for frequency in self._frequencies]
        self._average_length = (sum(self._lengths) / len(self._lengths)) if self._lengths else 0.0
        #: Chỉ mục đảo: từ → các đoạn có chứa nó. Truy vấn chỉ chấm điểm những đoạn này.
        self._postings: dict[str, list[int]] = {}
        for position, frequency in enumerate(self._frequencies):
            for key in frequency:
                self._postings.setdefault(key, []).append(position)

    def __len__(self) -> int:
        return len(self.passages)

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
            count = frequency.get(term.key, 0)
            if not count:
                continue
            weight = 1.0
            if term.accented is not None and term.accented not in self._surfaces[index]:
                weight = ACCENT_MISMATCH_WEIGHT
            total += weight * self.idf(term.key) * count * (K1 + 1) / (count + norm)
        return total

    def search(self, query: str, limit: int = MAX_HITS) -> list[SearchHit]:
        """Các đoạn phù hợp nhất, điểm cao đứng trước; hoà điểm thì theo thứ tự trong tài liệu."""
        terms = parse_query(query)
        if not terms or not self.passages:
            return []

        # Đa số từ của câu hỏi phải có mặt: 1/1, 2/2, 2/3, 3/4… Tiếng Việt phần lớn là
        # từ hai âm tiết, nên khớp một âm tiết lẻ ("đặt" trong "cài đặt") thường là nhiễu.
        needed = len(terms) // 2 + 1
        present: Counter[int] = Counter()  # đoạn → số từ của câu hỏi có mặt trong đoạn
        for term in terms:
            present.update(self._postings.get(term.key, ()))
        ranked = [(self.score(terms, index), index) for index, count in present.items() if count >= needed]
        if not ranked:
            return []

        ranked.sort(key=lambda item: (-item[0], item[1]))
        floor = ranked[0][0] * RELATIVE_SCORE_FLOOR
        hits = []
        for score, index in ranked[:limit]:
            if score < floor:
                break
            passage = self.passages[index]
            matched = tuple(term.key for term in terms if term.key in self._frequencies[index])
            excerpt, spans = make_excerpt(passage.text, matched)
            hits.append(
                SearchHit(
                    text=excerpt,
                    page=passage.page,
                    section=passage.section,
                    score=round(score, 4),
                    spans=spans,
                    terms=matched,
                )
            )
        return hits


# --------------------------------------------------------------------------- #
# Trích đoạn
# --------------------------------------------------------------------------- #


def make_excerpt(
    text: str,
    keys: Sequence[str],
    max_chars: int = EXCERPT_CHARS,
) -> tuple[str, tuple[tuple[int, int], ...]]:
    """Trích đoạn dài tối đa ``max_chars`` và vị trí ``(đầu, cuối)`` của các từ khớp trong đó.

    Đoạn dài hơn giới hạn thì lấy cửa sổ chứa **nhiều từ khác nhau của câu hỏi
    nhất** (hoà thì lấy cửa sổ đứng trước), cắt tại ranh giới từ và đánh dấu
    phần bị lược bằng dấu "…". Dấu đầu dòng của mục danh sách được bỏ đi.
    """
    wanted = set(keys)
    flat = _LEADING_BULLET.sub("", _WHITESPACE.sub(" ", _nfc(text)).strip())
    if len(flat) > max_chars:
        flat = _best_window(flat, wanted, max_chars)
    spans = tuple((word.start, word.end) for word in words(flat) if word.key in wanted)
    return flat, spans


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
    end = min(start + max_chars, len(flat))

    # Lùi/tiến tới ranh giới từ để không cắt đôi một từ.
    if start > 0:
        space = flat.find(" ", start)
        start = space + 1 if 0 <= space < end else start
    if end < len(flat):
        space = flat.rfind(" ", start, end)
        end = space if space > start else end

    excerpt = flat[start:end].strip()
    prefix = ELLIPSIS + " " if start > 0 else ""
    suffix = " " + ELLIPSIS if end < len(flat) else ""
    return f"{prefix}{excerpt}{suffix}"


# --------------------------------------------------------------------------- #
# Từ tài liệu tới kết quả
# --------------------------------------------------------------------------- #


def collect_passages(doc: PdfDocument, headings: Sequence[Heading] | None = None) -> list[Passage]:
    """Mọi đoạn thân bài của tài liệu, mỗi đoạn gắn với mục chứa nó.

    Trang mục lục bị bỏ qua (ở đó chỉ có tên mục), và bản thân các dòng tiêu đề
    cũng không được lập chỉ mục: tìm theo tên mục đã có ``find_section`` lo.
    Các dòng liền nhau của một khung mã được gộp thành một đoạn, bỏ số dòng ở lề.
    """
    candidates = list(headings) if headings is not None else detect_headings(doc)
    heading_at = {(h.page_index, round(h.y0, 1)): h for h in primary_headings(candidates)}

    passages: list[Passage] = []
    section = ""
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
                section, in_code = heading.title, False
                continue
            if not _is_code(block):
                passages.append(Passage(text=block.text, page=block.page, section=section))
                in_code = False
                continue
            code = clean_display_text("\n".join(row.body for row in block.rows))
            if in_code:
                passages[-1] = replace(passages[-1], text=f"{passages[-1].text}\n{code}")
            else:
                passages.append(Passage(text=code, page=block.page, section=section))
            in_code = True
    return passages


def _is_code(block: PageBlock) -> bool:
    """Khối thuộc một khung mã: chữ đơn cách, hoặc có số dòng in ở lề."""
    return block.mono or any(row.line_number for row in block.rows)


def search_document(
    doc: PdfDocument,
    query: str,
    headings: Sequence[Heading] | None = None,
    limit: int = MAX_HITS,
) -> list[SearchHit]:
    """Tìm ``query`` trong nội dung của ``doc``.

    Chỉ mục được dựng ở lần tìm đầu tiên rồi nhớ cùng tài liệu; các lần sau chỉ
    còn chi phí của bản thân truy vấn.
    """
    index = doc.memo("search_index", lambda: SearchIndex(collect_passages(doc, headings)))
    return index.search(query, limit)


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


def _nfc(text: str) -> str:
    """Đưa chữ có dấu về dạng dựng sẵn để "ã" gõ kiểu nào cũng là một ký tự."""
    return unicodedata.normalize("NFC", str(text or ""))
