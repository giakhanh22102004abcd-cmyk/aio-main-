"""Tìm hình theo số thứ tự và đọc trang mục lục."""

from __future__ import annotations

from pathlib import Path

from ai_notebook.models import TocEntry
from ai_notebook.pdf import PdfDocument, extract_toc, find_figure, list_figure_numbers
from ai_notebook.pdf.backend import pymupdf
from ai_notebook.pdf.toc import looks_like_toc_text, parse_toc_line


class TestFigures:
    def test_lists_captioned_figures(self, synthetic_doc, sample_doc):
        assert list_figure_numbers(synthetic_doc) == [1]
        assert list_figure_numbers(sample_doc) == []

    def test_crops_the_image_above_the_caption(self, synthetic_doc, tmp_path):
        figure = find_figure(synthetic_doc, 1, tmp_path, zoom=1.0)
        assert figure is not None
        assert (figure.number, figure.page, figure.caption) == (1, 1, "Figure 1: A red square")
        assert Path(figure.image_path).is_file()
        # Ảnh 120 pt + lề 6 pt mỗi bên.
        assert round(figure.width_pt) == 132

    def test_unknown_figure_returns_none(self, synthetic_doc, tmp_path):
        assert find_figure(synthetic_doc, 9, tmp_path) is None
        assert list(tmp_path.iterdir()) == []

    def test_vector_figure_falls_back_to_the_band_above_the_caption(self, tmp_path):
        """Hình vẽ bằng nét không có khối ảnh: cắt vùng giữa đoạn văn và chú thích."""
        path = tmp_path / "vector.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=595, height=842)
        page.insert_textbox(
            pymupdf.Rect(72, 90, 523, 140),
            "A paragraph of body text that is wide enough to span most of the column width here.",
            fontname="helv",
            fontsize=11,
        )
        page.draw_rect(pymupdf.Rect(200, 180, 400, 300), color=(0, 0, 1), width=2)
        page.insert_text((200, 330), "Hình 3: Sơ đồ khối", fontname="helv", fontsize=10)
        doc.save(str(path))
        doc.close()

        with PdfDocument(path) as vector_doc:
            paragraph_bottom = vector_doc.blocks(0)[0].rect.y1
            caption_top = vector_doc.blocks(0)[-1].rect.y0
            figure = find_figure(vector_doc, 3, tmp_path / "out", zoom=1.0)

        assert figure is not None and figure.number == 3
        height = pymupdf.Pixmap(figure.image_path).height  # zoom 1.0: 1 pixel = 1 point
        # Dải cắt đi từ đáy đoạn văn tới đỉnh chú thích (cộng lề), không lấy cả trang.
        assert abs(height - (caption_top - paragraph_bottom + 12)) <= 2


class TestToc:
    def test_title_marks_a_toc_page(self):
        assert looks_like_toc_text("MỤC LỤC\nI. Giới thiệu 2")
        assert looks_like_toc_text("Mục lục\n")

    def test_dot_leaders_mark_a_toc_page(self):
        page = "\n".join(f"{n}. Mục {n} . . . . . . . . {n + 1}" for n in range(1, 7))
        assert looks_like_toc_text(page)

    def test_content_page_with_many_headings_is_not_a_toc(self):
        assert not looks_like_toc_text("IV. Cài đặt\nIV.1. Thư viện\nIV.2. Mã nguồn\nNội dung…")

    def test_parse_line_with_page_number(self):
        assert parse_toc_line("III.2. Chunking . . . . . . . 7") == TocEntry("III.2. Chunking", "7", 2)
        assert parse_toc_line("4. Giả mã ........ 12") == TocEntry("4. Giả mã", "12", 1)

    def test_parse_line_without_page_number(self):
        assert parse_toc_line("Phụ lục") == TocEntry("Phụ lục", "", 1)

    def test_page_title_and_blank_lines_are_dropped(self):
        assert parse_toc_line("Mục lục") is None
        assert parse_toc_line("Table of contents") is None
        assert parse_toc_line("   ") is None

    def test_extract_toc_from_document(self, toc_doc):
        entries = extract_toc(toc_doc)
        assert [entry.title for entry in entries] == [
            "I. Introduction",
            "I.1. Background",
            "II. Method",
            "II.1. Details",
            "III. Results",
            "IV. Conclusion",
        ]
        assert [entry.page for entry in entries] == ["2", "2", "2", "3", "3", "4"]
        assert [entry.level for entry in entries] == [1, 2, 1, 2, 1, 1]

    def test_document_without_toc_page(self, sample_doc):
        assert extract_toc(sample_doc) == []
