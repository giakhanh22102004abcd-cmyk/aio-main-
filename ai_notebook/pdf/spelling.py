"""Đoán lại chữ người dùng định gõ, dựa vào chính chữ có trong tài liệu.

Ba lỗi hay gặp khi gõ câu hỏi, cùng một cách xử lý:

* gõ không dấu — "dien thoai khong vao duoc" → "điện thoại không vào được";
* sai dấu — "đê quỳ" → "đệ quy";
* sai một chữ cái — "căn bậc hia" → "căn bậc hai".

Đây là mô hình "kênh nhiễu" quen thuộc trong sửa lỗi chính tả: chọn dãy từ làm
lớn nhất tích của hai xác suất ::

    P(chữ đã gõ | từ đúng)  ·  P(từ đúng | từ đứng trước)
    └ kênh gõ: các hằng số ┘    └ đếm trong tài liệu + common_words.txt ┘

Từ vựng là của tài liệu đang mở, cộng vài trăm từ tiếng Việt thường gặp
(``common_words.txt``) cho những chữ tài liệu không có: "thì", "gì", "bác sĩ".

Sửa nhầm một câu gõ đúng thì tệ hơn là bỏ qua một lỗi, nên có ba chốt chặn:

* câu có gõ dấu thì từ có trong từ vựng không bao giờ bị thay;
* từ lạ trong câu đó chỉ được thay bằng từ **đi liền với từ bên cạnh** như trong tài
  liệu, không phải chỉ vì từ đó hay gặp;
* câu tiếng Anh ("how can I run it") thì không thêm dấu.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from functools import lru_cache
from pathlib import Path
from string import ascii_lowercase

from .words import Word, nfc, words

#: Xác suất gõ ra chữ đang thấy, theo loại sai lệch so với từ đúng.
TYPED_AS_IS = 1.0
#: Câu không dấu: từ thường gặp mà tài liệu không có. "may" có thể là "mấy", cũng có thể là "máy".
#: Nhóm "rất hay gặp" thì không bị trừ.
ONLY_COMMON = 0.1
#: Câu không dấu: giữ nguyên một chữ không có trong từ vựng nào. Gần như chắc là từ bị thiếu dấu.
UNKNOWN_WORD = 0.02
#: Câu có dấu nhưng riêng từ này thiếu dấu ("kết thuc").
MISSING_ACCENT = 0.05
#: Gõ có dấu nhưng là dấu khác ("đê quỳ").
WRONG_ACCENT = 0.01
#: Thừa, thiếu, lẫn hoặc đảo một chữ cái ("hia"). Chỉ xét khi tài liệu không có từ đã gõ.
WRONG_LETTER = 0.001
#: …với từ dài hơn mọi âm tiết tiếng Việt ("embeding"): gần như chắc chắn là gõ sai.
WRONG_LETTER_LONG = 0.3
LONG_WORD = 8
#: Từ ngắn hơn ngần này chữ cái thì không đoán chữ sai: quá nhiều từ khác chỉ cách một chữ.
SHORTEST_WORD = 3

#: Trọng số của cặp từ liền nhau so với tần suất của từng từ.
PAIR_WEIGHT = 0.75
#: Số lần xuất hiện giả định của một từ không có trong từ vựng.
UNSEEN_COUNT = 0.5
#: Mỗi cụm trong ``common_words.txt`` được tính như xuất hiện ngần này lần trong tài liệu…
COMMON_COUNT = 1
#: …và nhóm "rất hay gặp" thì nhiều hơn.
FREQUENT_COUNT = 6

#: Dấu hiệu của câu tiếng Anh. Không kể những từ trùng với tiếng Việt bỏ dấu: "the" (thế),
#: "can" (cần), "it" (ít), "that" (thật), "do", "in", "to".
ENGLISH_WORDS = frozenset(
    {"how", "what", "which", "who", "whose", "when", "where", "why", "is", "are", "was", "were", "does", "did"}
    | {"of", "and", "or", "for", "with", "without", "from", "by", "this", "these", "those", "its", "you", "your"}
    | {"we", "they", "should", "would", "must", "been", "has", "have", "had", "if", "between", "about", "into"}
)

COMMON_WORDS_FILE = Path(__file__).with_name("common_words.txt")


@lru_cache(maxsize=1)
def common_phrases() -> tuple[tuple[str, int], ...]:
    """Các từ và cụm từ thường gặp, kèm số lần xuất hiện giả định của mỗi cụm."""
    phrases, times = [], COMMON_COUNT
    for line in COMMON_WORDS_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("["):
            times = FREQUENT_COUNT if line == "[rất hay gặp]" else COMMON_COUNT
        elif not line.startswith("#"):
            phrases += [(phrase.strip(), times) for phrase in line.split(",") if phrase.strip()]
    return tuple(phrases)


class Speller:
    """Từ vựng của một tài liệu: đếm từ và cặp từ liền nhau, rồi dùng để đoán lại câu hỏi."""

    def __init__(self, texts: Iterable[str]) -> None:
        self._counts: Counter[str] = Counter()
        self._pairs: Counter[tuple[str, str]] = Counter()
        for text in texts:
            self._learn(text, 1)
        #: Các dạng có thật trong tài liệu, và khoá không dấu của chúng.
        self._own = frozenset(self._counts)
        self._known = {word.key for surface in self._own for word in words(surface)}
        for phrase, times in common_phrases():
            self._learn(phrase, times)
        self._frequent = frozenset(phrase for phrase, times in common_phrases() if times == FREQUENT_COUNT)
        self._total = sum(self._counts.values())
        #: Khoá không dấu → các dạng có dấu đã gặp.
        self._forms: defaultdict[str, list[str]] = defaultdict(list)
        for surface in self._counts:
            for word in words(surface):
                self._forms[word.key].append(surface)

    def _learn(self, text: str, times: int) -> None:
        previous = None
        for word in words(nfc(text)):
            self._counts[word.surface] += times
            if previous is not None:
                self._pairs[previous, word.surface] += times
            previous = word.surface

    def correct(self, query: str) -> str:
        """``query`` với các từ được trả dấu và sửa chữ; dấu câu và khoảng trắng giữ nguyên."""
        query = nfc(query)
        found = list(words(query))
        if not found:
            return query
        plain = all(word.surface.isascii() for word in found)
        if plain and len(found) == 1 and len(self._own.intersection(self._forms.get(found[0].key, ()))) > 1:
            return query  # một chữ "ma" đứng riêng: "mã" hay "má" đều được, để tìm cả hai
        if not plain:
            candidates = self._if_accented
        elif self._looks_english(found):
            candidates = self._if_english
        else:
            candidates = self._if_unaccented

        # Viterbi: với mỗi cách viết của từ hiện tại, giữ dãy tốt nhất kết thúc bằng nó.
        best: dict[str, tuple[float, tuple[str, ...]]] = {"": (0.0, ())}
        for word in found:
            step: dict[str, tuple[float, tuple[str, ...]]] = {}
            for form, typed in (candidates(word) or self._slips(word) or {word.surface: TYPED_AS_IS}).items():
                guessed = not plain and form != word.surface
                step[form] = max(
                    (score + math.log(typed * self._likelihood(form, previous, guessed)), (*path, form))
                    for previous, (score, path) in best.items()
                )
            best = step
        _score, chosen = max(best.values())

        parts, cursor = [], 0
        for word, form in zip(found, chosen, strict=True):
            typed_text = query[word.start : word.end]
            parts += [query[cursor : word.start], typed_text if form == word.surface else _like(typed_text, form)]
            cursor = word.end
        return "".join(parts) + query[cursor:]

    # ---- Các cách viết có thể của một từ → xác suất gõ ra chữ đang thấy ----
    # Trả về rỗng khi không có dạng nào để chọn ngoài chính chữ đã gõ.

    def _if_unaccented(self, word: Word) -> dict[str, float]:
        """Câu tiếng Việt gõ không dấu: "thi" gần như chắc là "thì"."""
        likely = self._own | self._frequent
        forms = {form: TYPED_AS_IS if form in likely else ONLY_COMMON for form in self._forms.get(word.key, ())}
        if forms:
            forms.setdefault(word.surface, UNKNOWN_WORD)
        return forms

    def _if_english(self, word: Word) -> dict[str, float]:
        """Câu tiếng Anh: không thêm dấu, chỉ sửa chữ sai theo những từ không dấu của tài liệu."""
        forms = {form: typed for form, typed in self._slips(word).items() if form.isascii()}
        return forms or {word.surface: TYPED_AS_IS}

    def _if_accented(self, word: Word) -> dict[str, float]:
        """Câu có gõ dấu: chỉ nghi ngờ những từ không có trong từ vựng."""
        if word.surface in self._counts:
            return {word.surface: TYPED_AS_IS}
        wrong = MISSING_ACCENT if word.surface.isascii() else WRONG_ACCENT
        forms = dict.fromkeys(self._forms.get(word.key, ()), wrong)
        if forms:
            forms[word.surface] = TYPED_AS_IS
        return forms

    def _slips(self, word: Word) -> dict[str, float]:
        """Các từ của tài liệu chỉ cách chữ đã gõ một chữ cái."""
        if word.surface in self._counts or not word.key.isalpha() or len(word.key) < SHORTEST_WORD:
            return {}
        slip = WRONG_LETTER_LONG if len(word.key) >= LONG_WORD else WRONG_LETTER
        near = (form for key in _one_letter_off(word.key) & self._known for form in self._forms[key])
        return dict.fromkeys(near, slip) | {word.surface: TYPED_AS_IS}

    def _looks_english(self, found: Sequence[Word]) -> bool:
        """Có từ tiếng Anh, và không quá nửa số chữ có thể là tiếng Việt bỏ dấu.

        Chỉ dựa vào từ tiếng Anh thì chưa đủ: "tru so cua Bank of America o dau".
        """
        english = any(word.surface in ENGLISH_WORDS for word in found)
        accentable = sum(any(form != word.key for form in self._forms.get(word.key, ())) for word in found)
        return english and 2 * accentable <= len(found)

    def _likelihood(self, form: str, previous: str, guessed: bool) -> float:
        """Xác suất ``form`` đứng sau ``previous``: cặp từ liền nhau pha với tần suất của riêng từ.

        Từ do ứng dụng đoán (``guessed``) không được hưởng tần suất của nó: chỉ có
        cặp từ liền nhau mới đủ lý do để thay chữ người dùng đã gõ.
        """
        single = (UNSEEN_COUNT if guessed else self._counts.get(form, UNSEEN_COUNT)) / self._total
        before = self._counts.get(previous, 0)
        pair = self._pairs.get((previous, form), 0) / before if before else 0.0
        return PAIR_WEIGHT * pair + (1 - PAIR_WEIGHT) * single


def _one_letter_off(key: str) -> set[str]:
    """Mọi chuỗi cách ``key`` đúng một lần thêm, bớt, thay hoặc đảo hai chữ cái liền nhau."""
    splits = [(key[:i], key[i:]) for i in range(len(key) + 1)]
    return (
        {left + right[1:] for left, right in splits if right}
        | {left + right[1] + right[0] + right[2:] for left, right in splits if len(right) > 1}
        | {left + letter + right[1:] for left, right in splits if right for letter in ascii_lowercase}
        | {left + letter + right for left, right in splits for letter in ascii_lowercase}
    )


def _like(typed: str, form: str) -> str:
    """``form`` viết hoa theo cách người dùng đã gõ: "Dien" → "Điện", "PDF" → "PDF"."""
    if len(typed) > 1 and typed.isupper():
        return form.upper()
    return form.capitalize() if typed[:1].isupper() else form
