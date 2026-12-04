"""Dựng nội dung một mục: thứ tự khối, ảnh cắt, văn bản thay thế của mã."""

from __future__ import annotations

from pathlib import Path

from ai_notebook.models import ImageBlock, TextBlock
from ai_notebook.pdf import build_section_content, detect_headings, find_section
from ai_notebook.pdf.backend import pymupdf

PYTHON_LISTING = """\
def binary_search(arr, x):
    left, right = 0, len(arr) - 1
    while left <= right:
        mid = (left + right) // 2
        if arr[mid] == x:
            return mid
        if arr[mid] < x:
            left = mid + 1
        else:
            right = mid - 1
    return -1"""


def _build(doc, query: str, image_dir: Path):
    headings = detect_headings(doc)
    section = find_section(doc, query, headings)
    assert section is not None, query
    return build_section_content(doc, section, image_dir, headings=headings)


def _shape(content):
    """Dạng rút gọn của kết quả: ("text", vai trò) hoặc ("image", vai trò)."""
    return [(block.type, block.role) for block in content.blocks]


class TestSampleDocument:
    def test_plain_section_is_all_text(self, sample_doc, tmp_path):
        content = _build(sample_doc, "1. Khái niệm", tmp_path)
        assert _shape(content) == [("text", "heading"), ("text", "body")]
        assert content.blocks[0].text == "1. Khái niệm"
        assert content.page_span == (1, 1)

    def test_section_does_not_leak_into_the_next_one(self, sample_doc, tmp_path):
        content = _build(sample_doc, "2. Điều kiện áp dụng", tmp_path)
        text = content.copy_text
        assert "Mảng phải được sắp xếp" in text
        assert "Độ phức tạp" not in text and "Khái niệm" not in text

    def test_pseudo_code_becomes_one_cropped_image(self, sample_doc, tmp_path):
        content = _build(sample_doc, "4. Giả mã", tmp_path)
        assert _shape(content) == [("text", "heading"), ("image", "code")]
        image = content.blocks[1]
        assert Path(image.image_path).is_file()
        assert image.width_pt > 400  # cắt trọn khung nền, không chỉ sát mép chữ
        assert image.alt_text.splitlines()[2] == "   a. mid = (left + right) // 2"

    def test_code_split_by_a_page_break_keeps_one_text_alternative(self, sample_doc, tmp_path):
        content = _build(sample_doc, "5. Cài đặt Python", tmp_path)
        assert _shape(content) == [("text", "heading"), ("image", "code"), ("image", "code")]
        first, second = content.blocks[1:]
        assert (first.page, second.page) == (1, 2)
        assert first.alt_text == ""  # văn bản được dồn về phần cuối
        assert second.alt_text == PYTHON_LISTING
        assert content.copy_text.endswith(PYTHON_LISTING)

    def test_bold_lines_are_marked_strong(self, sample_doc, tmp_path):
        content = _build(sample_doc, "6. Bài tập thực hành", tmp_path)
        strong = [block.text for block in content.blocks if block.role == "strong"]
        assert strong == [
            "Bài 1: Đếm số bước",
            "Ví dụ:",
            # Bài 2 có "Ví dụ:" in đậm nhưng chung dòng với chữ thường: cả dòng không phải tiêu đề phụ.
            "Bài 2: Lần xuất hiện cuối cùng",
            "Bài 3: Căn bậc hai nguyên của n ≥ 0",
            "Ví dụ:",
            "Bài 4: Viết lại bằng đệ quy",
        ]
        assert content.count("image") == 0


class TestSyntheticDocument:
    def test_blocks_follow_the_order_of_the_pdf(self, synthetic_doc, tmp_path):
        content = _build(synthetic_doc, "II. Method", tmp_path)
        assert _shape(content) == [
            ("text", "heading"),  # II. Method
            ("text", "body"),  # The method has two steps.
            ("text", "body"),  # 1. Prepare the data
            ("text", "body"),  # 2. Run the search
            ("image", "code"),
            ("image", "figure"),
            ("text", "body"),  # Text after the figure.
        ]

    def test_body_list_items_stay_text(self, synthetic_doc, tmp_path):
        content = _build(synthetic_doc, "II. Method", tmp_path)
        texts = [block.text for block in content.blocks if isinstance(block, TextBlock)]
        assert "1. Prepare the data" in texts and "2. Run the search" in texts

    def test_code_text_drops_line_numbers_and_restores_indentation(self, synthetic_doc, tmp_path):
        content = _build(synthetic_doc, "II. Method", tmp_path)
        code = next(b for b in content.blocks if isinstance(b, ImageBlock) and b.role == "code")
        assert code.alt_text == "def run(items):\n    total = len(items)\n    return total"

    def test_figure_caption_is_text_not_pixels(self, synthetic_doc, tmp_path):
        content = _build(synthetic_doc, "II. Method", tmp_path)
        figure = next(b for b in content.blocks if isinstance(b, ImageBlock) and b.role == "figure")
        assert figure.caption == "Figure 1: A red square"
        assert all(getattr(block, "text", "") != figure.caption for block in content.blocks)
        # Ảnh chỉ gồm hình (80 pt + lề 6 pt mỗi phía, phóng 2 lần), không kèm dòng chú thích.
        assert abs(pymupdf.Pixmap(figure.image_path).height - 2 * (80 + 2 * 6)) <= 2

    def test_parent_section_excludes_its_subsection(self, synthetic_doc, tmp_path):
        content = _build(synthetic_doc, "I. Introduction", tmp_path)
        assert "Background" not in content.copy_text
        assert _shape(content) == [("text", "heading"), ("text", "body")]

    def test_bullets_stay_text(self, synthetic_doc, tmp_path):
        content = _build(synthetic_doc, "I.1. Background", tmp_path)
        assert [block.text for block in content.blocks][-2:] == ["- First point", "- Second point"]

    def test_callout_is_cropped_with_its_body(self, synthetic_doc, tmp_path):
        content = _build(synthetic_doc, "III. Results", tmp_path)
        assert _shape(content) == [("text", "heading"), ("text", "body"), ("image", "callout")]
        callout = content.blocks[-1]
        assert callout.alt_text == "Embedding la gi?\nAn embedding is a vector of numbers."
        assert callout.width_pt > 400

    def test_section_stops_before_the_next_page_heading(self, synthetic_doc, tmp_path):
        content = _build(synthetic_doc, "III. Results", tmp_path)
        assert "Conclusion" not in content.copy_text
        assert content.page_span == (2, 2)

    def test_old_images_are_replaced_on_each_run(self, synthetic_doc, tmp_path):
        stale = tmp_path / "old_99_p9.png"
        stale.write_bytes(b"stale")
        content = _build(synthetic_doc, "II. Method", tmp_path)
        produced = {Path(b.image_path).name for b in content.blocks if isinstance(b, ImageBlock)}
        assert not stale.exists()
        assert {path.name for path in tmp_path.glob("*.png")} == produced
