"""Chuẩn hoá và làm sạch văn bản."""

from __future__ import annotations

import pytest

from ai_notebook.pdf.spacing import KNOWN_GLUED_PHRASES, repair_known_glued_phrases
from ai_notebook.pdf.text import clean_display_text, compact, normalize, remove_accents


def test_remove_accents_handles_vietnamese_letters():
    assert remove_accents("Đường đệ quy") == "Duong de quy"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  4. Giả   mã ", "4 gia ma"),
        ("III.2. Chunking", "iii 2 chunking"),
        ("Chọn chunk_size", "chon chunk size"),
        ("", ""),
        (None, ""),
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected


def test_compact_removes_every_separator():
    assert compact("III.2. Chunking") == "iii2chunking"


def test_clean_display_text_collapses_spaces_but_keeps_line_breaks():
    assert clean_display_text("a   b \n\n  c\td ") == "a b\nc d"


def test_clean_display_text_removes_control_characters():
    assert clean_display_text("xin\x00 chào\x07") == "xin chào"


def test_known_glued_phrases_are_repaired():
    glued, repaired = next(iter(KNOWN_GLUED_PHRASES.items()))
    assert repair_known_glued_phrases(f"trước {glued} sau") == f"trước {repaired} sau"


def test_repair_leaves_correct_text_untouched():
    text = "Binary Search là thuật toán tìm kiếm nhị phân."
    assert repair_known_glued_phrases(text) == text
