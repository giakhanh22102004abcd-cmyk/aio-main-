"""Quy tắc về tiêu đề và mã mục — thuần xử lý chuỗi, không đọc PDF.

Định dạng tiêu đề được hỗ trợ: mã mục + dấu chấm + tên mục, ví dụ
``III.2. Chunking`` hoặc ``4. Giả mã``. Mã mục gồm số La Mã hoặc số thường ở
cấp một, theo sau là các cấp con bằng số (``IV.2.1``).
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from .text import normalize

ROMAN = r"(?=[MDCLXVI])M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})"
SECTION_ID = rf"(?:{ROMAN}(?:\.\d+)*|\d+(?:\.\d+)*)"

# Trong tài liệu: số La Mã phải viết hoa, để "c. Nếu arr[mid] < x" không bị
# hiểu thành mục C (= 100). Dấu chấm sau mã mục không được nối liền một chữ số,
# để "1.5 lần" không bị hiểu thành mục 1.
_HEADING_ID = re.compile(rf"^\s*({SECTION_ID})\.(?!\d)\s*")

# Trong câu hỏi: người dùng gõ thế nào cũng nhận ("iii.2. chunking", "mục 4").
_QUERY_PREFIX = r"(?:(?:mục|muc|phần|phan|chương|chuong|section|chapter)\s+)"
_QUERY_ID_TITLE = re.compile(rf"^\s*{_QUERY_PREFIX}?({SECTION_ID})\.\s+(.+?)\s*$", re.I)
_QUERY_ID_BARE_TITLE = re.compile(rf"^\s*{_QUERY_PREFIX}?({SECTION_ID})\s+(.+?)\s*$", re.I)
_QUERY_ID_ONLY = re.compile(rf"^\s*({_QUERY_PREFIX}?)({SECTION_ID})\.?\s*$", re.I)
# "mục 4 nói gì", "chương III có những gì": hỏi về cả mục, không phải tên mục.
_QUERY_ID_ASKED = re.compile(
    rf"^\s*{_QUERY_PREFIX}({SECTION_ID})\s+(?:nói|noi|viết|viet|có|co|gồm|gom|là|la|trình bày|trinh bay)\b.*$", re.I
)

_ROMAN_FULL = re.compile(ROMAN, re.I)
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}

# Dòng mã có đánh số ("1 def …") trông giống tiêu đề "1. …"; các từ khoá này
# giúp loại chúng khi không có thông tin kiểu chữ.
_CODE_KEYWORDS = re.compile(r"\b(def|return|for|if|else|print|import|client|collection)\b")

MAX_HEADING_LENGTH = 180
TITLE_MATCH_THRESHOLD = 0.72


# --------------------------------------------------------------------------- #
# Đọc tiêu đề trong tài liệu
# --------------------------------------------------------------------------- #


def parse_section_id(text: str) -> str:
    """Lấy mã mục ở đầu dòng: ``"III.2. Chunking"`` → ``"III.2"``; không có → ``""``."""
    match = _HEADING_ID.match(_one_line(text))
    return match.group(1) if match else ""


def strip_section_id(text: str) -> str:
    """Tên mục đã chuẩn hoá, không kèm mã: ``"4. Giả mã"`` → ``"gia ma"``."""
    return normalize(_HEADING_ID.sub("", _one_line(text), count=1))


def looks_like_heading(text: str, *, strict: bool = True) -> bool:
    """Một khối văn bản có hình thức của tiêu đề đánh số hay không.

    ``strict`` bật thêm bộ lọc từ khoá lập trình; dùng khi khối không có dấu
    hiệu kiểu chữ (đậm, cỡ lớn) để phân biệt tiêu đề với dòng mã được đánh số.
    """
    line = _one_line(text)
    if not line or len(line) > MAX_HEADING_LENGTH:
        return False

    match = _HEADING_ID.match(line)
    if not match:
        return False

    rest = line[match.end() :].strip()
    if not rest:
        return False
    return not (strict and match.group(1).isdigit() and _CODE_KEYWORDS.search(rest))


# --------------------------------------------------------------------------- #
# Đọc câu hỏi của người dùng
# --------------------------------------------------------------------------- #


def split_query(query: str) -> tuple[str, str]:
    """Tách câu hỏi thành ``(mã mục, tên mục)``; phần nào không có thì là ``""``.

    >>> split_query("III.2. Chunking")
    ('III.2', 'Chunking')
    >>> split_query("mục 4")
    ('4', '')
    >>> split_query("mục 4 nói gì")
    ('4', '')
    >>> split_query("Giả mã")
    ('', 'Giả mã')
    """
    text = str(query or "").strip()

    match = _QUERY_ID_TITLE.match(text)
    if match:
        return _canonical_id(match.group(1)), match.group(2).strip()

    # "III.2 Chunking" (thiếu dấu chấm cuối): chỉ nhận mã nhiều cấp. Mã một cấp
    # quá dễ nhầm với tên mục ("Vi du…" ≠ mục VI, "2 con trỏ" ≠ mục 2).
    match = _QUERY_ID_BARE_TITLE.match(text)
    if match and "." in match.group(1):
        return _canonical_id(match.group(1)), match.group(2).strip()

    match = _QUERY_ID_ASKED.match(text)
    if match:
        return _canonical_id(match.group(1)), ""

    match = _QUERY_ID_ONLY.match(text)
    if match:
        prefix, section_id = match.group(1), match.group(2)
        unambiguous = bool(prefix) or any(ch.isdigit() for ch in section_id) or section_id.isupper()
        if unambiguous:
            return _canonical_id(section_id), ""

    return "", text


# --------------------------------------------------------------------------- #
# So sánh mã mục
# --------------------------------------------------------------------------- #


def roman_to_int(numeral: str) -> int:
    total = previous = 0
    for char in reversed(str(numeral or "").upper()):
        value = _ROMAN_VALUES.get(char, 0)
        if value < previous:
            total -= value
        else:
            total += value
            previous = value
    return total


def section_id_to_numbers(section_id: str) -> list[int]:
    """``"III.2"`` → ``[3, 2]``. Mã không hợp lệ → ``[]``."""
    parts = str(section_id or "").strip().strip(".").split(".")
    numbers: list[int] = []
    for index, part in enumerate(parts):
        if part.isdigit():
            numbers.append(int(part))
        elif index == 0 and part and _ROMAN_FULL.fullmatch(part):
            numbers.append(roman_to_int(part))
        else:
            return []
    return numbers


def same_section_id(left: str, right: str) -> bool:
    """So sánh hai mã mục, không phân biệt hoa thường (``iii.2`` ≡ ``III.2``)."""
    return bool(left) and _canonical_id(left) == _canonical_id(right)


def should_end_section(current: str, found: str) -> bool:
    """Tiêu đề ``found`` có kết thúc mục ``current`` đang đọc hay không.

    * Đang ở ``4``, gặp ``5`` → dừng (mục ngang cấp kế tiếp).
    * Đang ở ``IV``, gặp ``IV.1`` → dừng (chỉ lấy phần mở đầu của mục cha).
    * Đang ở ``4``, gặp ``1`` → không dừng (danh sách đánh số trong thân bài).
    """
    current_numbers = section_id_to_numbers(current)
    found_numbers = section_id_to_numbers(found)
    if not current_numbers or not found_numbers or current_numbers == found_numbers:
        return False

    depth = len(current_numbers)
    if len(found_numbers) > depth and found_numbers[:depth] == current_numbers:
        return True

    for current_part, found_part in zip(current_numbers, found_numbers, strict=False):
        if found_part != current_part:
            return found_part > current_part
    return False


# --------------------------------------------------------------------------- #
# So khớp tên mục
# --------------------------------------------------------------------------- #


def title_similarity(query: str, title: str) -> float:
    """Độ giống nhau trong khoảng 0–1 giữa tên mục người dùng gõ và tên trong tài liệu."""
    left, right = normalize(query), normalize(title)
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    if left in right or right in left:
        shorter, longer = sorted((len(left), len(right)))
        return 0.75 + 0.25 * shorter / longer
    return SequenceMatcher(None, left, right).ratio()


def titles_match(query: str, title: str) -> bool:
    """Cho phép gõ lệch nhẹ: "Giá mã" vẫn khớp "Giả mã"."""
    return title_similarity(query, title) >= TITLE_MATCH_THRESHOLD


# --------------------------------------------------------------------------- #
# Nội bộ
# --------------------------------------------------------------------------- #


def _one_line(text: str) -> str:
    return " ".join(str(text or "").split())


def _canonical_id(section_id: str) -> str:
    return section_id.strip().strip(".").upper()
