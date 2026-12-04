"""Quy tắc về tiêu đề, mã mục và câu hỏi của người dùng."""

from __future__ import annotations

import pytest

from ai_notebook.pdf.headings import (
    looks_like_heading,
    parse_section_id,
    roman_to_int,
    same_section_id,
    section_id_to_numbers,
    should_end_section,
    split_query,
    strip_section_id,
    title_similarity,
    titles_match,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("III.2. Chunking", "III.2"),
        ("4. Giả mã", "4"),
        ("IV.2.1. Chi tiết", "IV.2.1"),
        ("Không có mã mục", ""),
        ("1.5 lần nhanh hơn", ""),  # số thập phân, không phải mục 1
        ("c. Nếu arr[mid] < x", ""),  # chữ thường không phải số La Mã
    ],
)
def test_parse_section_id(text, expected):
    assert parse_section_id(text) == expected


def test_strip_section_id_returns_normalized_title():
    assert strip_section_id("4. Giả mã") == "gia ma"


class TestLooksLikeHeading:
    def test_numbered_title(self):
        assert looks_like_heading("III.2. Chunking")

    def test_requires_a_title_after_the_id(self):
        assert not looks_like_heading("III.2.")

    def test_rejects_long_paragraphs(self):
        assert not looks_like_heading("1. " + "rất dài " * 40)

    def test_strict_mode_rejects_numbered_code(self):
        assert not looks_like_heading("1. return left", strict=True)

    def test_styled_text_skips_the_code_filter(self):
        assert looks_like_heading("1. return left", strict=False)


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("III.2. Chunking", ("III.2", "Chunking")),
        ("iii.2. chunking", ("III.2", "chunking")),
        ("4. Giả mã", ("4", "Giả mã")),
        ("III.2 Chunking", ("III.2", "Chunking")),  # thiếu dấu chấm cuối
        ("mục 4", ("4", "")),
        ("Mục IV", ("IV", "")),
        ("IV", ("IV", "")),
        ("4", ("4", "")),
        ("Giả mã", ("", "Giả mã")),
        ("Vi du minh hoa", ("", "Vi du minh hoa")),  # "Vi" không phải mục VI
        ("2 con trỏ", ("", "2 con trỏ")),  # số đứng đầu tên mục
        ("  ", ("", "")),
    ],
)
def test_split_query(query, expected):
    assert split_query(query) == expected


@pytest.mark.parametrize(("numeral", "value"), [("I", 1), ("IV", 4), ("IX", 9), ("XIV", 14), ("xl", 40)])
def test_roman_to_int(numeral, value):
    assert roman_to_int(numeral) == value


@pytest.mark.parametrize(
    ("section_id", "numbers"),
    [("III.2", [3, 2]), ("4", [4]), ("IV.2.1", [4, 2, 1]), ("", []), ("abc", [])],
)
def test_section_id_to_numbers(section_id, numbers):
    assert section_id_to_numbers(section_id) == numbers


def test_same_section_id_ignores_case():
    assert same_section_id("iii.2", "III.2")


def test_same_section_id_does_not_confuse_digit_groupings():
    # Lỗi của bản cũ: so sánh sau khi bỏ dấu chấm khiến 1.12 ≡ 11.2.
    assert not same_section_id("1.12", "11.2")


def test_same_section_id_is_false_for_empty_ids():
    assert not same_section_id("", "")


@pytest.mark.parametrize(
    ("current", "found", "ends"),
    [
        ("4", "5", True),  # mục ngang cấp kế tiếp
        ("III.2", "III.3", True),
        ("III.2", "IV", True),  # sang mục cha kế tiếp
        ("IV", "IV.1", True),  # mục cha dừng ở mục con đầu tiên
        ("III.2", "III.2.1", True),
        ("4", "1", False),  # danh sách đánh số trong thân bài
        ("4", "4", False),  # chính nó
        ("III.2", "III.1", False),
        ("4", "", False),
    ],
)
def test_should_end_section(current, found, ends):
    assert should_end_section(current, found) is ends


class TestTitleSimilarity:
    def test_identical_titles(self):
        assert title_similarity("Giả mã", "gia ma") == 1.0

    def test_typo_still_matches(self):
        assert titles_match("Giá mã", "Giả mã")

    def test_partial_title_matches(self):
        assert titles_match("Cài đặt", "Cài đặt Python (vòng lặp)")

    def test_unrelated_titles_do_not_match(self):
        assert not titles_match("Khái niệm", "Bài tập thực hành")

    def test_empty_input_scores_zero(self):
        assert title_similarity("", "Giả mã") == 0.0
