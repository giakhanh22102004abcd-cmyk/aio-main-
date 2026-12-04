"""Phân loại khối văn bản: chú thích hình, dòng mã, tiêu đề khung mã, khung ghi chú.

Hai loại dấu hiệu được kết hợp:

* **hình thức** — kiểu chữ đơn cách (monospace) do ``document.py`` cung cấp;
  đây là dấu hiệu chính và đúng với mọi tài liệu;
* **từ khoá** — các mẫu câu lệnh và danh sách tiêu đề bên dưới. Danh sách tiêu
  đề được tinh chỉnh cho loạt bài hướng dẫn RAG của AI VIET NAM; khi dùng với
  bộ tài liệu khác, đây là nơi cần bổ sung.
"""

from __future__ import annotations

import re

from .document import PageBlock
from .text import normalize

MAX_PANEL_TITLE_LENGTH = 90

#: Tiêu đề của khung mã (đã chuẩn hoá: không dấu, chữ thường).
CODE_PANEL_TITLES = (
    "ham cat nho van ban",
    "tao embedding va luu vector database",
    "prompt va ham hoi dap rag",
    "cai dat thu vien python",
    "doc noi dung file pdf",
    "tao file ung dung",
    "tim kiem doan lien quan",
    "ham tim doan lien quan",
    "ham tim kiem doan lien quan",
    "retrieve",
    "hoi dap voi llm",
    "chay ung dung",
)

#: Tiêu đề của khung ghi chú / giải thích thêm (đã chuẩn hoá).
CALLOUT_TITLES = (
    "embedding la gi",
    "tai sao can overlap",
    "chon chunk size",
    "file pdf mau",
    "temperature la gi",
    "luu tru lau dai",
    "luu trulau dai",
    "tim kiem bang vector hoat dong the nao",
)

#: Chuỗi con chỉ xuất hiện trong mã nguồn, không lẫn với văn xuôi.
CODE_MARKERS = (
    "print(", "ollama.", "chromadb.", "PROMPT =", "messages=", "options=",
    "page.extract_text", "client =", "reader =", "full_text =", "chunks =",
)  # fmt: skip

# Số dòng của khung mã: "12 chunks = []", "3 | return x". Sau số phải là khoảng
# trắng hoặc dấu ngăn, để "1. Khái niệm" (mục danh sách) không bị coi là mã.
_LINE_NUMBER = re.compile(r"^\d+(?:\s*[|:]\s*|\s+)(?=\S)")
_NUMBERED = re.compile(r"^\d+(?:\s|$)")

# Một dòng mở đầu như một câu lệnh Python.
_STATEMENT = re.compile(
    r"""^(?:
        (?:def|class)\s+\w+\s*[(:]                          # định nghĩa hàm, lớp
      | (?:from\s+[\w.]+\s+)?import\s+[\w.]                 # import
      | (?:return|yield|raise|assert|pass|break|continue)\b
      | (?:for|while|if|elif|with|try|except|finally)\b.*:\s*(?:\#.*)?$
      | else\s*:
      | \w+(?:\.\w+)+\s*\(                                  # client.chat(
      | [\w.\[\]"']+\s*[-+*/]?=(?!=)\s*\S                   # phép gán
      | [\#\]\)\}]                                          # chú thích, đóng ngoặc
      | \"{3}|'{3}                                          # chuỗi nhiều dòng
    )""",
    re.X,
)
_BRACKETS = ("=", "(", ")", "[", "]", "{", "}")

_CAPTION = re.compile(r"\b(?:Hình|Hinh|Figure|Fig\.?)\s*\d+", re.I)
_BULLET = re.compile(r"^(?:[•▪◦‣●]|[-*–]\s)")


def is_caption(text: str) -> bool:
    """Có nhãn hình: ``Hình 2: …``, ``Figure 3.``"""
    return bool(_CAPTION.search(str(text or "")))


def is_bullet(text: str) -> bool:
    """Đoạn gạch đầu dòng — luôn là văn bản thường, kể cả khi chứa mã ngắn."""
    return bool(_BULLET.match(str(text or "").strip()))


def is_numbered_line(text: str) -> bool:
    """Dòng mở đầu bằng số dòng (``12 …``) — một dòng của khung mã có đánh số."""
    return bool(_NUMBERED.match(str(text or "").strip()))


def is_code_line(text: str) -> bool:
    """Nhận diện dòng mã bằng nội dung (dùng khi không có thông tin kiểu chữ).

    Chỉ xét dòng đầu của khối: một đoạn văn xuôi dài tình cờ chứa chữ "for"
    hay "if" không phải là mã.
    """
    lines = str(text or "").strip().splitlines()
    line = lines[0].strip() if lines else ""
    if not line or is_bullet(line):
        return False
    if line.isdigit():
        return True  # số dòng đứng riêng của một dòng mã trống

    numbered = _LINE_NUMBER.match(line)
    if numbered:
        rest = line[numbered.end() :]
        if _STATEMENT.match(rest) or any(symbol in rest for symbol in _BRACKETS):
            return True

    return bool(_STATEMENT.match(line)) or any(marker in line for marker in CODE_MARKERS)


def is_code_block(block: PageBlock) -> bool:
    """Khối là mã nguồn: chữ đơn cách, hoặc có nội dung của một câu lệnh."""
    if is_bullet(block.text):
        return False
    return block.mono or is_code_line(block.text)


def is_code_panel_title(text: str) -> bool:
    return _matches_title(text, CODE_PANEL_TITLES)


def is_callout_title(text: str) -> bool:
    return _matches_title(text, CALLOUT_TITLES)


def _matches_title(text: str, titles: tuple[str, ...]) -> bool:
    key = normalize(text)
    return len(key) <= MAX_PANEL_TITLE_LENGTH and any(title in key for title in titles)
