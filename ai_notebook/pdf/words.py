"""Tách từ và tách câu — dùng chung cho tìm theo chữ, tìm theo nghĩa và sửa chữ gõ sai.

Tiếng Việt viết rời từng âm tiết, nên "từ" ở đây là một cụm chữ và số liền nhau.
Mỗi từ có hai dạng: dạng gõ (chữ thường, giữ dấu) và **khoá so khớp** đã bỏ dấu,
để "gia ma" vẫn gặp được "giả mã".
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass

from .text import normalize

_WORD = re.compile(r"[^\W_]+")
_WHITESPACE = re.compile(r"\s+")
#: Ranh giới câu: dấu kết câu hoặc chấm phẩy, rồi khoảng trắng.
_SENTENCE_END = re.compile(r"(?<=[.!?…;])[\"”’)\]]*\s+")
#: Dấu chấm của chữ viết tắt không kết thúc câu: "TP. Hồ Chí Minh", "ThS. An".
_ABBREVIATION = re.compile(r"(?:^|\s)[A-ZĐ][A-Za-zĐđ]{0,2}\.$")
#: Mẩu ngắn hơn ngần này từ ("v.v.") thì nối vào câu bên cạnh thay vì đứng riêng.
MIN_SENTENCE_WORDS = 4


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
    return [word.key for word in words(nfc(text))]


def nfc(text: str) -> str:
    """Đưa chữ có dấu về dạng dựng sẵn để "ã" gõ kiểu nào cũng là một ký tự."""
    return unicodedata.normalize("NFC", str(text or ""))


def split_sentences(text: str) -> list[str]:
    """Các câu của một đoạn. Khung mã (nhiều dòng) được giữ nguyên một khối."""
    if "\n" in text:
        return [text]
    flat = _WHITESPACE.sub(" ", nfc(text)).strip()
    sentences: list[str] = []
    for piece in _SENTENCE_END.split(flat):
        if sentences and (_is_scrap(piece) or _is_scrap(sentences[-1]) or _ABBREVIATION.search(sentences[-1])):
            sentences[-1] = f"{sentences[-1]} {piece}"
        elif piece:
            sentences.append(piece)
    return sentences


def _is_scrap(text: str) -> bool:
    return len(list(words(text))) < MIN_SENTENCE_WORDS
