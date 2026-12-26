"""Dữ liệu dùng chung cho bộ kiểm thử.

Hai nguồn PDF:

* ``sample_pdf`` — tài liệu tiếng Việt thật trong ``samples/`` (kiểm tra dấu,
  khoảng trắng, khung mã của LaTeX);
* ``synthetic_pdf`` — tài liệu dựng bằng PyMuPDF ngay trong lúc chạy, chứa đủ
  các tình huống mà tài liệu mẫu không có: mục nhiều cấp, mục con, hình có chú
  thích, khung ghi chú, header/footer, danh sách đánh số trong thân bài.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ai_notebook.config import PROJECT_ROOT, Settings
from ai_notebook.pdf import PdfDocument, clear_analysis_cache
from ai_notebook.pdf.backend import pymupdf

PAGE_WIDTH, PAGE_HEIGHT = 595, 842  # A4
LEFT, RIGHT = 72, 523
SHADE = (0.95, 0.95, 0.92)

LONG_PARAGRAPH = (
    "This guide explains how a small search tool reads a document and returns the "
    "requested section in its original order. Every paragraph in this file is long "
    "enough to wrap across several lines so that the reader has to join them again."
)


def _text(page: pymupdf.Page, x: float, y: float, text: str, font: str = "helv", size: float = 11) -> None:
    page.insert_text((x, y), text, fontname=font, fontsize=size)


def _running_parts(page: pymupdf.Page, number: int) -> None:
    _text(page, LEFT, 30, "Demo Course Notes", size=9)
    _text(page, LEFT, 815, "example.org", size=9)
    _text(page, 290, 830, str(number), size=9)


def build_synthetic_pdf(path: Path) -> Path:
    """Tạo tài liệu thử ba trang. Xem cấu trúc ở docstring của mô-đun."""
    doc = pymupdf.open()

    # ---- Trang 1 ----------------------------------------------------------
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    _running_parts(page, 1)
    _text(page, LEFT, 105, "Synthetic Guide", font="hebo", size=20)

    _text(page, LEFT, 150, "I. Introduction", font="hebo", size=16)
    page.insert_textbox(pymupdf.Rect(LEFT, 162, RIGHT, 230), LONG_PARAGRAPH, fontname="helv", fontsize=11)

    _text(page, LEFT, 262, "I.1. Background", font="hebo", size=13)
    _text(page, LEFT, 284, "Background text about the topic.")
    _text(page, LEFT, 312, "- First point")
    _text(page, LEFT, 340, "- Second point")

    _text(page, LEFT, 384, "II. Method", font="hebo", size=16)
    _text(page, LEFT, 408, "The method has two steps.")
    _text(page, LEFT, 436, "1. Prepare the data")
    _text(page, LEFT, 464, "2. Run the search")

    # Khung mã: nền tô màu, số dòng cỡ nhỏ ở lề, mã bằng phông đơn cách.
    page.draw_rect(pymupdf.Rect(LEFT, 486, RIGHT, 540), color=None, fill=SHADE)
    code = ["def run(items):", "    total = len(items)", "    return total"]
    for index, line in enumerate(code):
        y = 502 + 14 * index
        _text(page, 62, y, str(index + 1), size=6)
        indent = len(line) - len(line.lstrip())
        _text(page, 78 + 6 * indent, y, line.lstrip(), font="cour", size=10)

    # Hình bitmap và chú thích ngay bên dưới.
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 120, 80), False)
    pixmap.set_rect(pixmap.irect, (200, 40, 40))
    page.insert_image(pymupdf.Rect(220, 570, 340, 650), pixmap=pixmap)
    _text(page, 220, 668, "Figure 1: A red square", size=10)
    _text(page, LEFT, 710, "Text after the figure.")

    # ---- Trang 2 ----------------------------------------------------------
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    _running_parts(page, 2)
    _text(page, LEFT, 110, "II.1. Details", font="hebo", size=13)
    _text(page, LEFT, 134, "Details text on the second page.")

    _text(page, LEFT, 190, "III. Results", font="hebo", size=16)
    _text(page, LEFT, 214, "Results are good.")

    # Khung ghi chú: tiêu đề có trong danh sách CALLOUT_TITLES.
    page.draw_rect(pymupdf.Rect(LEFT, 250, RIGHT, 310), color=None, fill=SHADE)
    _text(page, 84, 270, "Embedding la gi?", font="hebo", size=11)
    _text(page, 84, 294, "An embedding is a vector of numbers.")

    # ---- Trang 3 ----------------------------------------------------------
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    _running_parts(page, 3)
    _text(page, LEFT, 110, "IV. Conclusion", font="hebo", size=16)
    _text(page, LEFT, 134, "The end of the guide.")

    doc.save(str(path))
    doc.close()
    return path


def build_toc_pdf(path: Path) -> Path:
    """Tài liệu hai trang: trang 1 là mục lục có chấm dẫn, trang 2 là nội dung."""
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    _text(page, LEFT, 100, "Table of contents", font="hebo", size=16)
    entries = [
        ("I. Introduction", 2),
        ("I.1. Background", 2),
        ("II. Method", 2),
        ("II.1. Details", 3),
        ("III. Results", 3),
        ("IV. Conclusion", 4),
    ]
    for index, (title, number) in enumerate(entries):
        _text(page, LEFT, 140 + 22 * index, f"{title} " + ". " * 30 + str(number))

    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    _text(page, LEFT, 110, "I. Introduction", font="hebo", size=16)
    _text(page, LEFT, 134, "Introductory text.")
    _text(page, LEFT, 190, "II. Method", font="hebo", size=16)
    _text(page, LEFT, 214, "Method text.")

    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture(autouse=True)
def fresh_analysis_cache():
    """Mỗi kiểm thử bắt đầu với bộ nhớ đệm trống, để kết quả không phụ thuộc thứ tự chạy."""
    clear_analysis_cache()
    yield
    clear_analysis_cache()


@pytest.fixture(scope="session")
def sample_pdf() -> Path:
    path = PROJECT_ROOT / "samples" / "binary-search-algorithm.pdf"
    if not path.is_file():
        pytest.skip("Thiếu tài liệu mẫu trong samples/")
    return path


@pytest.fixture(scope="session")
def handbook_pdf() -> Path:
    """Sổ tay nhân viên của một công ty hư cấu (scripts/make_handbook_pdf.py) — tình huống doanh nghiệp."""
    path = PROJECT_ROOT / "samples" / "so-tay-nhan-vien-mau.pdf"
    if not path.is_file():
        pytest.skip("Thiếu tài liệu mẫu trong samples/")
    return path


@pytest.fixture(scope="session")
def synthetic_pdf(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_synthetic_pdf(tmp_path_factory.mktemp("pdf") / "synthetic.pdf")


@pytest.fixture(scope="session")
def toc_pdf(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_toc_pdf(tmp_path_factory.mktemp("pdf") / "with-toc.pdf")


@pytest.fixture()
def sample_doc(sample_pdf: Path):
    with PdfDocument(sample_pdf) as doc:
        yield doc


@pytest.fixture()
def synthetic_doc(synthetic_pdf: Path):
    with PdfDocument(synthetic_pdf) as doc:
        yield doc


@pytest.fixture()
def toc_doc(toc_pdf: Path):
    with PdfDocument(toc_pdf) as doc:
        yield doc


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    """Thiết lập với thư mục dữ liệu tạm riêng cho từng kiểm thử; không dùng mô hình tìm theo nghĩa."""
    return Settings(runtime_dir=tmp_path / "runtime", semantic=False)
