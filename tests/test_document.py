"""Lớp đọc PDF: ghép ký tự, gộp hàng, nối đoạn, bỏ header/footer, cắt ảnh."""

from __future__ import annotations

import pytest

from ai_notebook.pdf import (
    PdfDocument,
    PdfError,
    clear_analysis_cache,
    detect_headings,
    document,
    search,
    search_document,
    sections,
)
from ai_notebook.pdf.backend import pymupdf
from ai_notebook.pdf.document import PageBlock, Row, _assemble_line, _join_wrapped, _paragraphs

# --------------------------------------------------------------------------- #
# Ghép ký tự thành dòng (không cần tệp PDF)
# --------------------------------------------------------------------------- #


def _line(*spans: dict) -> dict:
    return {"bbox": (0, 0, 200, 12), "spans": list(spans)}


def _span(pieces, *, size=10.0, flags=0, font="Body"):
    """``pieces``: danh sách (ký tự, x0, x1)."""
    return {
        "size": size,
        "flags": flags,
        "font": font,
        "chars": [{"c": char, "bbox": (x0, 0, x1, 10)} for char, x0, x1 in pieces],
    }


def _run(text: str, start: float, width: float = 5.0, gap: float = 0.5):
    """Các ký tự liền nhau của một từ, bắt đầu tại ``start``."""
    pieces, x = [], start
    for char in text:
        pieces.append((char, x, x + width))
        x += width + gap
    return pieces, x


class TestAssembleLine:
    def test_inserts_space_where_the_pdf_lost_one(self):
        first, end = _run("nhị", 0)
        second, _ = _run("phân", end + 3.0)  # hở 0,35 em nhưng không có ký tự cách
        segment = _assemble_line(_line(_span(first + second)))
        assert segment.text == "nhị phân"

    def test_keeps_tightly_set_letters_together(self):
        letters, _ = _run("left", 0, gap=1.0)  # hở 0,1 em: vẫn là một từ
        assert _assemble_line(_line(_span(letters))).text == "left"

    def test_does_not_double_an_existing_space(self):
        first, end = _run("tìm", 0)
        space = [(" ", end, end + 3)]
        second, _ = _run("kiếm", end + 3.5)
        assert _assemble_line(_line(_span(first + space + second))).text == "tìm kiếm"

    def test_drops_filler_spaces_in_monospace_text(self):
        # Trình dàn trang chèn dấu cách rất hẹp để căn cột: "arr ," phải thành "arr,".
        word, end = _run("arr", 0, width=5.25, gap=0.75)
        filler = [(" ", end - 0.75, end + 1.0)]
        comma = [(",", end + 1.0, end + 6.25)]
        segment = _assemble_line(_line(_span(word + filler + comma, flags=8)))
        assert segment.text == "arr,"

    def test_detects_leading_line_number(self):
        number = _span([("7", 0, 3)], size=6)
        code, _ = _run("return", 20, width=5.25, gap=0.75)
        segment = _assemble_line(_line(number, _span(code, flags=8)))
        assert (segment.number, segment.body_x0) == ("7", 20)
        assert segment.tally.is_mono  # số dòng không làm hỏng nhận diện chữ đơn cách

    def test_empty_line_is_skipped(self):
        assert _assemble_line(_line(_span([(" ", 0, 3)]))) is None

    @pytest.mark.parametrize("separator", ["gap", "space"])
    def test_measures_the_width_of_the_first_word(self, separator):
        word, end = _run("tìm", 2)  # ba ký tự rộng 5 pt, cách nhau 0,5 pt: từ x = 2 tới x = 18
        if separator == "space":
            rest = [(" ", end, end + 3), *_run("kiếm", end + 3.5)[0]]
        else:
            rest = _run("kiếm", end + 3.0)[0]  # khoảng trắng bị mất, chỉ còn khoảng hở
        leading = [(" ", 0, 2)]  # dấu cách đứng đầu line không thuộc từ nào
        segment = _assemble_line(_line(_span(leading + word + rest)))
        assert (segment.text, segment.lead_width) == ("tìm kiếm", 16.0)


# --------------------------------------------------------------------------- #
# Tài liệu tiếng Việt thật
# --------------------------------------------------------------------------- #


RIGHT_MARGIN = 300.0


def _row(text: str, x0: float, y0: float, *, x1: float | None = None, **style) -> Row:
    """Một hàng chữ cỡ 10 pt; mặc định mỗi ký tự rộng 5 pt."""
    return Row(text=text, x0=x0, y0=y0, x1=x0 + 5.0 * len(text) if x1 is None else x1, y1=y0 + 10.0, size=10.0, **style)


def _block(*rows: Row) -> PageBlock:
    rect = pymupdf.Rect(min(r.x0 for r in rows), rows[0].y0, max(r.x1 for r in rows), rows[-1].y1)
    return PageBlock(
        kind="text",
        page_index=0,
        rect=rect,
        rows=rows,
        size=10.0,
        mono=all(row.mono for row in rows),
        bold=all(row.bold for row in rows),
    )


class TestParagraphs:
    """Ranh giới đoạn do hình học quyết định, không theo cách PyMuPDF chia khối."""

    def test_soft_wrapped_rows_form_one_paragraph(self):
        block = _block(
            _row("A line that runs all the way to the right", 50, 100, x1=RIGHT_MARGIN),
            _row("margin and then continues here.", 50, 112),
        )
        (paragraph,) = _paragraphs(block, RIGHT_MARGIN)
        assert paragraph.text == "A line that runs all the way to the right margin and then continues here."

    def test_short_row_ends_the_paragraph(self):
        block = _block(_row("A short closing line.", 50, 100), _row("Next paragraph starts here.", 50, 112))
        first, second = _paragraphs(block, RIGHT_MARGIN)
        assert (first.text, second.text) == ("A short closing line.", "Next paragraph starts here.")
        assert (first.rect.y1, second.rect.y0) == (110, 112)

    def test_indented_bold_label_becomes_its_own_bold_block(self):
        block = _block(
            _row("Body text that reaches the right margin.", 50, 100, x1=RIGHT_MARGIN),
            _row("Example:", 68, 112, bold=True),
        )
        body, label = _paragraphs(block, RIGHT_MARGIN)
        assert (body.bold, label.bold) == (False, True)
        assert label.rect.x0 == 68

    def test_hanging_indent_keeps_a_list_item_together(self):
        block = _block(
            _row("• An item long enough to reach the margin", 50, 100, x1=RIGHT_MARGIN),
            _row("and wrap under its own text.", 62, 112),
        )
        (item,) = _paragraphs(block, RIGHT_MARGIN)
        assert item.text == "• An item long enough to reach the margin and wrap under its own text."

    def test_code_block_is_not_split(self):
        block = _block(_row("a = 1", 50, 100, mono=True), _row("b = 2", 50, 112, mono=True))
        (code,) = _paragraphs(block, RIGHT_MARGIN)
        assert code.text.splitlines() == ["a = 1", "b = 2"]

    def test_without_reflow_the_block_is_kept_whole(self):
        block = _block(_row("A short closing line.", 50, 100), _row("Next paragraph starts here.", 50, 112))
        (kept,) = _paragraphs(block, None)
        assert kept.text.splitlines() == ["A short closing line.", "Next paragraph starts here."]

    @pytest.mark.parametrize(
        ("first_word", "lead_width", "paragraphs"),
        [
            pytest.param("mm", 16.7, 1, id="wide-word-does-not-fit"),
            pytest.param("it", 5.0, 2, id="narrow-word-would-fit"),
        ],
    )
    def test_measured_width_of_the_next_word_decides(self, first_word, lead_width, paragraphs):
        # Hàng trên (47 ký tự, trung bình 5 pt một ký tự) dừng cách lề phải 15 pt.
        # "mm" rộng 16,7 pt, cộng một khoảng trắng thì không vừa chỗ đó: hàng trên
        # xuống dòng vì hết chỗ. Ước lượng theo bề rộng ký tự trung bình cho "mm"
        # chỉ cần 15 pt — vừa khít — và đoạn văn từng bị cắt đôi ở đây.
        block = _block(
            _row("Text set flush left stops a little short of the", 50, 100, x1=RIGHT_MARGIN - 15),
            _row(f"{first_word} next row.", 50, 112, lead_width=lead_width),
        )
        assert len(_paragraphs(block, RIGHT_MARGIN)) == paragraphs


FULL_ITEM = "• An item long enough to reach the margin"


class TestJoinWrapped:
    """PyMuPDF 1.24 có thể cắt một đoạn thành hai khối; 2.x thì không. Kết quả phải như nhau."""

    def test_item_split_into_two_blocks_is_joined_back(self):
        first = _block(_row(FULL_ITEM, 50, 100, x1=RIGHT_MARGIN))
        second = _block(_row("and wrap under its own text.", 62, 112))
        (joined,) = _join_wrapped([first, second], RIGHT_MARGIN)
        assert joined.rect == pymupdf.Rect(50, 100, RIGHT_MARGIN, 122)
        (item,) = _paragraphs(joined, RIGHT_MARGIN)
        assert item.text == "• An item long enough to reach the margin and wrap under its own text."

    @pytest.mark.parametrize(
        ("previous", "following"),
        [
            pytest.param(_row(FULL_ITEM, 50, 100, x1=RIGHT_MARGIN), _row("• Next item.", 50, 112), id="new-item"),
            pytest.param(
                _row(FULL_ITEM, 50, 100, x1=RIGHT_MARGIN), _row("and wrap under its own text.", 62, 140), id="far-below"
            ),
            pytest.param(_row("• A short item.", 50, 100), _row("Next paragraph.", 62, 112), id="short-row"),
            pytest.param(
                _row(FULL_ITEM, 50, 100, x1=RIGHT_MARGIN), _row("def run():", 62, 112, mono=True), id="code-below"
            ),
        ],
    )
    def test_blocks_that_do_not_continue_stay_apart(self, previous, following):
        blocks = [_block(previous), _block(following)]
        assert _join_wrapped(blocks, RIGHT_MARGIN) == blocks

    def test_nothing_is_joined_without_reflow(self):
        blocks = [
            _block(_row(FULL_ITEM, 50, 100, x1=RIGHT_MARGIN)),
            _block(_row("and wrap under its own text.", 62, 112)),
        ]
        assert _join_wrapped(blocks, None) == blocks


def _all_text(doc: PdfDocument) -> str:
    return "\n".join(block.text for page in range(doc.page_count) for block in doc.blocks(page))


def _raw_text(path) -> str:
    """Lớp chữ của PDF đúng như PyMuPDF trả về, chưa qua xử lý nào của ứng dụng."""
    with pymupdf.open(str(path)) as raw:
        return "".join(page.get_text() for page in raw)


class TestVietnameseSample:
    def test_words_are_not_glued(self, sample_doc, sample_pdf):
        raw, text = _raw_text(sample_pdf), _all_text(sample_doc)
        for glued in ("nhịphân", "thểcài", "đệquy", "Giảmã", "trảvề", "chỉsố"):
            assert glued in raw  # lớp chữ của tệp mẫu thật sự mang lỗi này…
            assert glued not in text  # …và ứng dụng sửa được
        assert "Tìm kiếm nhị phân là cách tìm một giá trị x trong mảng đã sắp xếp" in text
        assert "Có thể cài đặt bằng vòng lặp hoặc bằng đệ quy." in text

    def test_no_spurious_space_inside_big_o(self, sample_doc):
        text = _all_text(sample_doc)
        assert "O(1)" in text and "O (1)" not in text

    def test_running_header_and_footer_are_removed(self, sample_doc, sample_pdf):
        raw, text = _raw_text(sample_pdf), _all_text(sample_doc)
        for running in ("tài liệu mẫu", "Tài liệu do dự án tự soạn", "Trang 1/2", "Trang 2/2"):
            assert running in raw and running not in text
        # Phần phải của header trùng tên bài: chỉ còn ở tiêu đề trang 1 và câu mở đầu mục 1.
        assert text.count("Tìm kiếm nhị phân") == 2

    def test_soft_wrapped_lines_are_joined(self, sample_doc):
        paragraph = next(b.text for b in sample_doc.blocks(0) if b.text.startswith("Tìm kiếm nhị phân là"))
        assert "\n" not in paragraph
        assert paragraph.endswith("số bước cần thiết tăng rất chậm khi mảng lớn dần.")

    def test_list_item_wrapped_over_two_lines_is_one_block(self, sample_doc):
        """PyMuPDF 1.24 cắt mục này thành hai khối, 2.x giữ một khối: ứng dụng phải ra cùng kết quả."""
        texts = [block.text for block in sample_doc.blocks(0)]
        assert "• Truy cập được phần tử bất kỳ theo chỉ số trong thời gian hằng số, như với list của Python." in texts
        assert "với list của Python." not in texts

    def test_each_paragraph_is_its_own_block(self, sample_doc):
        """Nhãn "Ví dụ:" thụt vào và in đậm là một khối riêng, không dính vào đoạn trước nó."""
        blocks = sample_doc.blocks(1)
        texts = [block.text for block in blocks]
        start = texts.index("Bài 1: Đếm số bước")
        assert texts[start + 1 : start + 3] == [
            "Sửa hàm binary_search ở mục 5 để trả về cặp (chỉ số, số bước), trong đó số bước là số lần thân vòng "
            "while được thực hiện.",
            "Ví dụ:",
        ]
        paragraph, label = blocks[start + 1], blocks[start + 2]
        assert label.bold and not paragraph.bold
        assert label.rect.x0 > paragraph.rect.x0

    def test_reflow_can_be_turned_off(self, sample_pdf):
        with PdfDocument(sample_pdf, reflow=False) as doc:
            paragraph = next(b.text for b in doc.blocks(0) if b.text.startswith("Tìm kiếm nhị phân là"))
        assert "\n" in paragraph

    def test_code_rows_are_monospace_with_line_numbers(self, sample_doc):
        rows = [row for block in sample_doc.blocks(0) if block.mono for row in block.rows]
        assert rows, "khung mã phải được nhận diện là chữ đơn cách"
        first = next(row for row in rows if "def binary_search" in row.text)
        assert first.line_number == "1"
        assert first.body == "def binary_search(arr, x):"

    def test_headings_are_bold_and_larger_than_body(self, sample_doc):
        heading = next(b for b in sample_doc.blocks(0) if b.text == "4. Giả mã")
        assert heading.bold
        assert heading.size > sample_doc.body_font_size == 12.0

    def test_expand_to_panel_covers_the_shaded_code_box(self, sample_doc):
        # Khung giả mã của mục 4 nằm phía trên tiêu đề mục 5.
        next_heading = next(b for b in sample_doc.blocks(0) if b.text.startswith("5. Cài đặt"))
        code = [b for b in sample_doc.blocks(0) if b.mono and b.rect.y1 < next_heading.rect.y0]
        union = pymupdf.Rect(code[0].rect)
        for block in code[1:]:
            union |= block.rect
        expanded = sample_doc.expand_to_panel(0, union)
        assert expanded.x1 > union.x1 + 50  # nền tô màu rộng hơn phần chữ
        assert expanded.contains(union)


# --------------------------------------------------------------------------- #
# Tài liệu tổng hợp
# --------------------------------------------------------------------------- #


class TestSyntheticDocument:
    def test_page_numbers_and_running_parts_are_removed(self, synthetic_doc):
        text = _all_text(synthetic_doc)
        assert "Demo Course Notes" not in text
        assert "example.org" not in text
        assert all(not block.text.isdigit() for page in range(3) for block in synthetic_doc.blocks(page))

    def test_blocks_are_in_reading_order(self, synthetic_doc):
        tops = [block.rect.y0 for block in synthetic_doc.blocks(0)]
        assert tops == sorted(tops)

    def test_line_number_is_merged_into_its_code_row(self, synthetic_doc):
        code = [block.text for block in synthetic_doc.blocks(0) if block.mono]
        assert code == ["1 def run(items):", "2 total = len(items)", "3 return total"]

    def test_images_become_image_blocks(self, synthetic_doc):
        images = [block for block in synthetic_doc.blocks(0) if block.is_image]
        assert len(images) == 1
        assert (round(images[0].rect.width), round(images[0].rect.height)) == (120, 80)

    def test_body_font_size_ignores_headings_and_code(self, synthetic_doc):
        assert synthetic_doc.body_font_size == 11.0

    def test_has_text_layer(self, synthetic_doc):
        assert synthetic_doc.has_text_layer

    def test_crop_writes_png_and_clamps_to_page(self, synthetic_doc, tmp_path):
        out = tmp_path / "nested" / "crop.png"
        clip = synthetic_doc.crop(0, pymupdf.Rect(-50, -50, 100, 100), out, zoom=1.0)
        assert out.is_file() and out.read_bytes().startswith(b"\x89PNG")
        assert (clip.x0, clip.y0) == (0, 0)


LEFT_ALIGNED = (
    "Binary search keeps two indices, low and high, that bound the part of the sorted list "
    "where the target can still be. Each step compares the target with the middle element and "
    "throws away the half that cannot contain it, so a list of a million items needs at most "
    "twenty comparisons before the search either finds the target or proves it is missing.",
    "Linear search is simpler to write and works on lists that are not sorted at all, which "
    "makes it the right choice for short lists or for data that changes between queries. Its "
    "cost grows with the length of the list, while the cost of binary search grows only with "
    "the number of times the list can be halved.",
    "When the list contains repeated values, a small change to the comparison decides whether "
    "the search returns the first match, the last match, or any match. Writing down the loop "
    "invariant before the code makes these variants much easier to get right, and the same "
    "reasoning shows why the loop always terminates.",
)
JUSTIFIED = (
    "A search tool reads the document once, keeps every paragraph in order, and answers each "
    "question with the passages that match it best, so the reader never has to scroll through "
    "pages of unrelated text to find the part that matters."
)


def test_left_aligned_paragraphs_are_not_split(tmp_path):
    """Văn bản canh trái, nhiều bề rộng cột: đoạn nào cũng ra đúng một khối.

    Đoạn đầu canh đều nên lề phải được ước lượng đúng bằng mép hộp chữ — như ở
    một tài liệu dài, nơi hàng dài nhất chạm sát lề. Trước khi bề rộng từ đầu
    hàng được đo thật, 13 trên 27 bề rộng cột ở đây có đoạn bị cắt rời giữa câu.
    """
    split = []
    for right in range(335, 524, 7):
        path = tmp_path / f"left-{right}.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=595, height=842)
        page.insert_textbox(pymupdf.Rect(72, 60, right, 200), JUSTIFIED, fontname="helv", fontsize=11, align=3)
        top = 200.0
        for text in LEFT_ALIGNED:
            unused = page.insert_textbox(pymupdf.Rect(72, top, right, top + 200), text, fontname="helv", fontsize=11)
            top += 200 - unused + 12
        doc.save(str(path))
        doc.close()
        with PdfDocument(path) as parsed:
            texts = [block.text for block in parsed.blocks(0)]
        if texts != [JUSTIFIED, *LEFT_ALIGNED]:
            split.append(right)
    assert split == []


class TestOpening:
    def test_closes_file_on_exit(self, synthetic_pdf):
        with PdfDocument(synthetic_pdf) as doc:
            assert doc.page_count == 3
        assert doc._doc.is_closed
        assert doc.page_count == 3  # vẫn đọc được sau khi đóng

    def test_corrupt_file_raises_pdf_error(self, tmp_path):
        broken = tmp_path / "broken.pdf"
        broken.write_bytes(b"%PDF-1.7\nnot really a pdf")
        with pytest.raises(PdfError):
            PdfDocument(broken)

    def test_missing_file_raises_pdf_error(self, tmp_path):
        with pytest.raises(PdfError):
            PdfDocument(tmp_path / "missing.pdf")

    def test_image_only_pdf_has_no_text_layer(self, tmp_path):
        path = tmp_path / "scan.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50), False)
        pixmap.set_rect(pixmap.irect, (10, 10, 10))
        page.insert_image(pymupdf.Rect(100, 100, 300, 300), pixmap=pixmap)
        doc.save(str(path))
        doc.close()
        with PdfDocument(path) as scanned:
            assert not scanned.has_text_layer


# --------------------------------------------------------------------------- #
# Bộ nhớ đệm kết quả phân tích
# --------------------------------------------------------------------------- #


def _one_line_pdf(path, text: str):
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 100), text, fontname="helv", fontsize=11)
    doc.save(str(path))
    doc.close()
    return path


def _forbid_parsing(monkeypatch) -> list[int]:
    """Từ đây trở đi, mọi lần đọc lại một trang đều được ghi nhận."""
    calls: list[int] = []

    def read_page(self, page_index):
        calls.append(page_index)
        return []

    monkeypatch.setattr(PdfDocument, "_read_page", read_page)
    return calls


class TestAnalysisCache:
    def test_second_open_reuses_the_analysis(self, synthetic_pdf, monkeypatch):
        with PdfDocument(synthetic_pdf) as first:
            blocks, body_size = first.blocks(0), first.body_font_size
        calls = _forbid_parsing(monkeypatch)
        with PdfDocument(synthetic_pdf) as second:
            assert second.blocks(0) is blocks
            assert second.body_font_size == body_size
            assert not second.is_toc_page(0)
        assert calls == []

    def test_changed_file_is_analysed_again(self, tmp_path):
        path = _one_line_pdf(tmp_path / "doc.pdf", "First version")
        with PdfDocument(path) as doc:
            assert doc.blocks(0)[0].text == "First version"
        _one_line_pdf(path, "Second version, with more text")
        with PdfDocument(path) as doc:
            assert doc.blocks(0)[0].text == "Second version, with more text"

    def test_reflow_setting_has_its_own_analysis(self, synthetic_pdf):
        with PdfDocument(synthetic_pdf) as joined, PdfDocument(synthetic_pdf, reflow=False) as raw:
            paragraph = next(block for block in joined.blocks(0) if block.text.startswith("This guide"))
            same_block = next(block for block in raw.blocks(0) if block.text.startswith("This guide"))
        assert "\n" not in paragraph.text and "\n" in same_block.text

    def test_only_the_most_recent_documents_are_kept(self, tmp_path, monkeypatch):
        monkeypatch.setattr(document, "ANALYSIS_CACHE_SIZE", 2)
        paths = [_one_line_pdf(tmp_path / f"{name}.pdf", name) for name in ("a", "b", "c")]
        for path in paths[:2]:
            with PdfDocument(path) as doc:
                doc.blocks(0)
        with PdfDocument(paths[0]) as doc:  # "a" vừa được dùng lại nên "b" mới là bản cũ nhất
            doc.blocks(0)
        with PdfDocument(paths[2]) as doc:
            doc.blocks(0)
        assert len(document._analyses) == 2

        calls = _forbid_parsing(monkeypatch)
        with PdfDocument(paths[0]) as doc:
            doc.blocks(0)
        assert calls == []
        with PdfDocument(paths[1]) as doc:
            doc.blocks(0)
        assert calls == [0]  # "b" đã bị loại khỏi bộ nhớ đệm

    def test_clearing_forgets_everything(self, synthetic_pdf, monkeypatch):
        with PdfDocument(synthetic_pdf) as doc:
            doc.blocks(0)
        clear_analysis_cache()
        calls = _forbid_parsing(monkeypatch)
        with PdfDocument(synthetic_pdf) as doc:
            doc.blocks(0)
        assert calls == [0, 1, 2]

    def test_cached_analysis_holds_no_open_file(self, tmp_path):
        """Tệp đã đóng phải xoá được ngay (trên Windows, tệp còn mở thì không xoá được)."""
        path = _one_line_pdf(tmp_path / "doc.pdf", "Some text")
        with PdfDocument(path) as doc:
            doc.blocks(0)
        path.unlink()
        assert not path.exists()

    def test_reopened_document_can_still_crop(self, synthetic_pdf, tmp_path):
        with PdfDocument(synthetic_pdf) as doc:
            image = next(block for block in doc.blocks(0) if block.is_image)
        with PdfDocument(synthetic_pdf) as doc:
            doc.crop(0, image.rect, tmp_path / "figure.png")
        assert (tmp_path / "figure.png").stat().st_size > 0

    def test_memo_builds_once_per_document_content(self, synthetic_pdf):
        built = []

        def build():
            built.append(1)
            return ("value",)

        for _attempt in range(2):
            with PdfDocument(synthetic_pdf) as doc:
                assert doc.memo("example", build) == ("value",)
        assert built == [1]

    def test_headings_are_scanned_once_and_returned_as_a_fresh_list(self, synthetic_pdf, monkeypatch):
        with PdfDocument(synthetic_pdf) as doc:
            first = detect_headings(doc)
            first.clear()  # nơi gọi có sửa danh sách cũng không ảnh hưởng lần sau
        monkeypatch.setattr(sections, "_scan_headings", lambda doc: pytest.fail("phải dùng kết quả đã nhớ"))
        with PdfDocument(synthetic_pdf) as doc:
            assert [heading.title for heading in detect_headings(doc)][:2] == ["I. Introduction", "I.1. Background"]

    def test_search_index_is_built_once(self, sample_pdf, monkeypatch):
        with PdfDocument(sample_pdf) as doc:
            first = search_document(doc, "đệ quy")
        monkeypatch.setattr(search, "collect_passages", lambda *args: pytest.fail("phải dùng chỉ mục đã nhớ"))
        with PdfDocument(sample_pdf) as doc:
            assert search_document(doc, "đệ quy") == first
            assert search_document(doc, "vòng lặp")
