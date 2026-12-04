"""Phân loại khối: mã nguồn, gạch đầu dòng, chú thích, tiêu đề khung."""

from __future__ import annotations

import pytest

from ai_notebook.pdf.classify import (
    is_bullet,
    is_callout_title,
    is_caption,
    is_code_line,
    is_code_panel_title,
    is_numbered_line,
)


@pytest.mark.parametrize(
    "line",
    [
        "def binary_search(arr, x):",
        "return -1",
        "import chromadb",
        "from pypdf import PdfReader",
        "for page in reader.pages:",
        "if arr[mid] == x:",
        "else:",
        "client = chromadb.Client()",
        "collection.add(ids=ids, documents=chunks)",
        "# chú thích trong mã",
        "12 chunks = []",  # có số dòng ở đầu
        "3 | return x",
        "7",  # dòng mã trống, chỉ còn số dòng
        'print("xin chào")',
    ],
)
def test_code_lines(line):
    assert is_code_line(line)


@pytest.mark.parametrize(
    "line",
    [
        "Binary Search là thuật toán tìm kiếm nhị phân.",
        "This is useful for sorted arrays if they are large.",  # "for", "if" trong văn xuôi
        "Each collection stores documents.",
        "1. Khái niệm",  # mục danh sách, không phải dòng mã có số dòng
        "2. Run the search",
        "• arr = [1, 3, 5], x = 5",  # gạch đầu dòng luôn là văn bản
        "- x = 2",
        "",
    ],
)
def test_prose_lines(line):
    assert not is_code_line(line)


def test_only_the_first_line_of_a_block_decides():
    assert not is_code_line("Đoạn văn mở đầu.\nreturn x")


@pytest.mark.parametrize("text", ["• Mảng phải được sắp xếp.", "- First point", "* sao", "– gạch dài"])
def test_bullets(text):
    assert is_bullet(text)


@pytest.mark.parametrize("text", ["-1 là giá trị trả về", "*args", "Văn bản thường"])
def test_not_bullets(text):
    assert not is_bullet(text)


@pytest.mark.parametrize(
    "text",
    ["Hình 2: Kiến trúc RAG", "Figure 3. Pipeline", "Fig. 4 - Flow", "như Hinh 5 cho thấy"],
)
def test_captions(text):
    assert is_caption(text)


def test_plain_text_is_not_a_caption():
    assert not is_caption("Hình minh hoạ không đánh số")


@pytest.mark.parametrize(("text", "expected"), [("12 x = 1", True), ("12", True), ("12. Mục", False), ("abc", False)])
def test_numbered_line(text, expected):
    assert is_numbered_line(text) is expected


def test_panel_titles_are_matched_without_accents():
    assert is_code_panel_title("Hàm cắt nhỏ văn bản")
    assert is_callout_title("Embedding là gì?")
    assert is_callout_title("Chọn chunk_size và chunk_overlap")


def test_long_paragraph_mentioning_a_title_is_not_a_title():
    paragraph = "Ở phần trước ta đã thấy embedding là gì, " + "và còn nhiều điều khác nữa " * 5
    assert not is_callout_title(paragraph)
