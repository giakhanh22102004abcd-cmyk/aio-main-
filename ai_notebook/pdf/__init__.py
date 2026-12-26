"""Tầng xử lý PDF: đọc tài liệu, tìm mục, dựng nội dung, tìm hình, tìm theo nội dung.

Tầng này không biết gì về Streamlit. Thứ tự phụ thuộc bên trong::

    text, spacing, boilerplate, headings   (xử lý chuỗi thuần tuý)
        └── words ── spelling              (tách từ, đoán lại chữ gõ sai)
    backend                                (nơi duy nhất nạp PyMuPDF)
        └── toc ── document                (đọc PDF, dựng dòng và đoạn)
                └── classify, sections
                        └── interleave, figures, search
"""

from .document import PageBlock, PdfDocument, PdfError, Row, clear_analysis_cache
from .figures import find_figure, list_figure_numbers
from .interleave import build_section_content
from .search import SearchIndex, asks_question, collect_passages, search_document, search_index, titles_containing
from .sections import detect_headings, find_section, primary_headings, suggest_headings
from .toc import extract_toc

__all__ = [
    "PageBlock",
    "PdfDocument",
    "PdfError",
    "Row",
    "SearchIndex",
    "asks_question",
    "build_section_content",
    "clear_analysis_cache",
    "collect_passages",
    "detect_headings",
    "extract_toc",
    "find_figure",
    "find_section",
    "list_figure_numbers",
    "primary_headings",
    "search_document",
    "search_index",
    "suggest_headings",
    "titles_containing",
]
