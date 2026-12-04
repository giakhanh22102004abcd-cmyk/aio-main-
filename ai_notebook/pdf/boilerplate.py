"""Nhận diện header/footer — phần lặp lại ở lề trang, không thuộc nội dung.

Có hai cơ chế bổ sung cho nhau:

1. **Tổng quát** (``running_key``): ``document.py`` đếm các khối nằm ở dải lề
   trên/dưới; khối nào lặp lại trên phần lớn số trang thì là header/footer.
   Cách này đúng với mọi tài liệu, không cần biết trước nội dung.
2. **Danh sách đã biết** (``is_known_boilerplate``): các dòng của mẫu tài liệu
   AI VIET NAM mà bản cũ đã lọc, giữ lại để tài liệu một trang vẫn sạch. Khối
   khớp trọn một dòng đã biết (``KNOWN_EXACT``, nhãn "Trang N") bị loại ở mọi vị
   trí; còn các mảnh của dòng liên hệ (``KNOWN_FRAGMENTS``: "SĐT Zalo",
   "facebook.com"…) chỉ được xét khi khối nằm trong dải lề trên/dưới, để một
   đoạn thân bài có nhắc tới "facebook.com" không bị xoá theo.

Khối không còn chữ cái hay chữ số Latin nào sau khi chuẩn hoá cũng được xét theo
vị trí: chỉ gồm ký hiệu ("•", "—") thì là đồ trang trí ở mọi nơi, nhưng có chữ
của hệ chữ khác (Hán, Hy Lạp, Kirin…) thì chỉ bị loại khi nằm ở dải lề.
"""

from __future__ import annotations

import re

from .text import normalize

#: Trùng khớp toàn bộ khối (sau khi chuẩn hoá).
KNOWN_EXACT = frozenset(
    {
        "ai viet nam aio2026",
        "aivietnam edu vn",
        "daily ai exercise aio",
    }
)

#: Xuất hiện ở bất kỳ đâu trong khối (sau khi chuẩn hoá). Chỉ áp dụng cho khối
#: nằm trong dải lề trên/dưới — xem tham số ``in_band`` của ``is_known_boilerplate``.
KNOWN_FRAGMENTS = (
    "sdt zalo",
    "facebook com",
    "ai viet nam aio2026 aivietnam edu vn",
)

_PAGE_LABEL = re.compile(r"(?:trang|page)\s+\d+")
_PAGE_NUMBER = re.compile(r"(?:(?:trang|page)\s+)?\d{1,4}(?:\s+(?:of\s+|tren\s+)?\d{1,4})?")
_DIGITS = re.compile(r"\d+")
_SPACES = re.compile(r"\s+")


def is_known_boilerplate(text: str, *, in_band: bool = True) -> bool:
    """Khối rỗng, khối chỉ gồm ký hiệu, nhãn "Trang N" hoặc dòng header/footer đã biết.

    ``in_band`` cho biết khối nằm trong dải lề trên/dưới của trang. Chỉ ở đó mới
    xét các mảnh của dòng liên hệ (``KNOWN_FRAGMENTS``) và mới coi khối không có
    chữ Latin nào là đồ trang trí: ở giữa trang, một câu có "facebook.com" hay một
    dòng toàn chữ Hán, Hy Lạp, Kirin là nội dung. Khối chỉ gồm ký hiệu và các
    phép khớp trọn khối thì được xét ở mọi vị trí.
    """
    key = normalize(text)
    if not key:
        # Không còn chữ cái hay chữ số Latin nào sau khi chuẩn hoá.
        return in_band or not any(char.isalnum() for char in text)
    if key in KNOWN_EXACT or _PAGE_LABEL.fullmatch(key):
        return True
    return in_band and any(fragment in key for fragment in KNOWN_FRAGMENTS)


def is_page_number(text: str) -> bool:
    """Khối chỉ gồm số trang: ``7``, ``Trang 7``, ``7 / 12``."""
    return bool(_PAGE_NUMBER.fullmatch(normalize(text)))


def running_key(text: str) -> str:
    """Khoá để so khớp header/footer giữa các trang (bỏ số để "Trang 3" ≡ "Trang 4")."""
    return _SPACES.sub(" ", _DIGITS.sub("", normalize(text))).strip()
