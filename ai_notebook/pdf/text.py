"""Chuẩn hoá và làm sạch văn bản trích xuất từ PDF.

Hai nhóm hàm, hai mục đích khác nhau:

* ``normalize`` / ``compact`` — tạo khoá **so sánh** (bỏ dấu, chữ thường, bỏ ký
  hiệu) để "Giả mã", "gia ma" và "GIẢ MÃ" được coi là một.
* ``clean_display_text`` — làm sạch văn bản để **hiển thị**, giữ nguyên dấu và
  nội dung, chỉ dọn ký tự điều khiển và khoảng trắng thừa.
"""

from __future__ import annotations

import re
import unicodedata

from .spacing import repair_known_glued_phrases

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f¶]")
_INLINE_SPACE = re.compile(r"[ \t\xa0]+")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def remove_accents(text: str) -> str:
    """Bỏ dấu tiếng Việt: ``"Độ phức tạp"`` → ``"Do phuc tap"``."""
    decomposed = unicodedata.normalize("NFD", str(text or ""))
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d").replace("Đ", "D")


def normalize(text: str) -> str:
    """Khoá so sánh: không dấu, chữ thường, các từ cách nhau một khoảng trắng."""
    return _NON_ALNUM.sub(" ", remove_accents(text).lower()).strip()


def compact(text: str) -> str:
    """Như ``normalize`` nhưng bỏ luôn khoảng trắng: ``"III. 2"`` → ``"iii2"``."""
    return normalize(text).replace(" ", "")


def clean_display_text(text: str) -> str:
    """Làm sạch văn bản để hiển thị; mỗi dòng được dọn riêng, dòng trống bị bỏ."""
    raw = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    raw = _CONTROL_CHARS.sub("", raw)

    lines = []
    for line in raw.split("\n"):
        line = _INLINE_SPACE.sub(" ", line).strip()
        if line:
            lines.append(repair_known_glued_phrases(line))
    return "\n".join(lines)
