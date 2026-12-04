"""Header/footer đã biết: một số quy tắc chỉ áp dụng khi khối nằm ở dải lề.

Một đoạn thân bài nhắc tới "facebook.com", hay viết bằng chữ Hán, phải được giữ
nguyên; dòng footer chứa địa chỉ tương tự ở lề dưới thì vẫn bị loại như trước.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ai_notebook.pdf import PdfDocument
from ai_notebook.pdf.backend import pymupdf
from ai_notebook.pdf.boilerplate import is_known_boilerplate

# --------------------------------------------------------------------------- #
# Hàm nhận diện (không cần tệp PDF)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("text", "at_margin", "mid_page"),
    [
        # Mảnh của dòng liên hệ: chỉ là footer khi nằm ở dải lề.
        ("SĐT Zalo: 0900 000 000", True, False),
        ("www.facebook.com/aivietnam.edu.vn", True, False),
        ("Hỏi thêm tại facebook.com/groups/demo nhé.", True, False),
        # Khớp trọn khối: bị loại ở mọi vị trí, như trước.
        ("AI VIET NAM – AIO2026", True, True),
        ("aivietnam.edu.vn", True, True),
        ("Trang 3", True, True),
        # Chỉ gồm ký hiệu: đồ trang trí ở mọi vị trí.
        ("  •  ", True, True),
        ("— | —", True, True),
        # Không có chữ Latin nhưng có chữ của hệ chữ khác: nội dung khi ở giữa trang.
        ("二分查找", True, False),
        ("α + β = γ", True, False),
        ("Двоичный поиск", True, False),
        # Câu bình thường: không bao giờ bị loại.
        ("Tìm kiếm nhị phân chia đôi khoảng tìm kiếm sau mỗi bước.", False, False),
    ],
)
def test_some_rules_only_apply_in_the_margin_band(text, at_margin, mid_page):
    assert is_known_boilerplate(text) is at_margin  # mặc định: khối ở dải lề
    assert is_known_boilerplate(text, in_band=True) is at_margin
    assert is_known_boilerplate(text, in_band=False) is mid_page


# --------------------------------------------------------------------------- #
# Trên một PDF dựng ngay lúc chạy
# --------------------------------------------------------------------------- #

PAGE_WIDTH, PAGE_HEIGHT = 595, 842  # A4: dải lề dưới bắt đầu từ y ≈ 775
LEFT = 72
FOOTER = "Demo Course Notes - facebook.com/demo"


def _mid_page_paragraph(number: int) -> str:
    return f"Questions about chapter {number} go to facebook.com/groups/demo."


def _build_pdf(path: Path, pages: int) -> Path:
    """Mỗi trang: một tiêu đề đánh số, hai đoạn thân bài (đoạn thứ hai nằm giữa
    trang và nhắc tới facebook.com) và cùng một dòng footer ở lề dưới."""
    doc = pymupdf.open()
    for number in range(1, pages + 1):
        page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        page.insert_text((LEFT, 110), f"{number}. Chapter {number}", fontname="hebo", fontsize=16)
        page.insert_text((LEFT, 150), f"Chapter {number} opens with an introduction.", fontname="helv", fontsize=11)
        page.insert_text((LEFT, PAGE_HEIGHT / 2), _mid_page_paragraph(number), fontname="helv", fontsize=11)
        page.insert_text((LEFT, 815), FOOTER, fontname="helv", fontsize=9)
    doc.save(str(path))
    doc.close()
    return path


def _texts(path: Path) -> list[str]:
    with PdfDocument(path) as doc:
        return [block.text for page in range(doc.page_count) for block in doc.blocks(page)]


def test_body_paragraph_with_a_link_survives_and_the_footer_is_removed(tmp_path):
    texts = _texts(_build_pdf(tmp_path / "three-pages.pdf", pages=3))
    for number in (1, 2, 3):
        assert f"{number}. Chapter {number}" in texts
        assert _mid_page_paragraph(number) in texts
    assert not any("facebook.com/demo" in text for text in texts)


def test_contact_footer_of_a_single_page_is_still_removed(tmp_path):
    """Một trang thì không có gì "lặp lại": chỉ danh sách đã biết nhận ra footer."""
    texts = _texts(_build_pdf(tmp_path / "one-page.pdf", pages=1))
    assert _mid_page_paragraph(1) in texts
    assert not any("facebook.com/demo" in text for text in texts)


def test_paragraph_without_latin_letters_is_kept_mid_page(tmp_path):
    """Chữ Hán giữa trang là nội dung; cùng dòng chữ đó ở dải lề dưới thì bị loại."""
    path = tmp_path / "cjk.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    page.insert_text((LEFT, 110), "1. Chapter 1", fontname="hebo", fontsize=16)
    page.insert_text((LEFT, PAGE_HEIGHT / 2), "二分查找", fontname="china-s", fontsize=11)
    page.insert_text((LEFT, 815), "二分查找", fontname="china-s", fontsize=9)
    doc.save(str(path))
    doc.close()
    assert _texts(path) == ["1. Chapter 1", "二分查找"]
