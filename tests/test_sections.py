"""Dò tiêu đề và xác định vùng của một mục."""

from __future__ import annotations

import pytest

from ai_notebook.pdf import detect_headings, find_section, primary_headings, suggest_headings


def _titles(headings):
    return [heading.title for heading in headings]


class TestDetectHeadings:
    def test_sample_headings(self, sample_doc):
        assert _titles(detect_headings(sample_doc)) == [
            "1. Khái niệm",
            "2. Điều kiện áp dụng",
            "3. Độ phức tạp",
            "4. Giả mã",
            "5. Cài đặt Python (vòng lặp)",
            "6. Bài tập thực hành",
        ]

    def test_numbered_code_lines_are_not_headings(self, sample_doc):
        # "1. Gán left = 0…" trong khung giả mã trông giống tiêu đề nhưng là chữ đơn cách.
        rows = [row.body for block in sample_doc.blocks(0) if block.mono for row in block.rows]
        assert "1. Gán left = 0, right = n - 1" in rows
        assert all("Gán left" not in title for title in _titles(detect_headings(sample_doc)))

    def test_body_lists_are_candidates_but_not_primary(self, synthetic_doc):
        headings = detect_headings(synthetic_doc)
        assert "1. Prepare the data" in _titles(headings)
        assert _titles(primary_headings(headings)) == [
            "I. Introduction",
            "I.1. Background",
            "II. Method",
            "II.1. Details",
            "III. Results",
            "IV. Conclusion",
        ]

    def test_heading_levels(self, synthetic_doc):
        levels = {h.section_id: h.level for h in primary_headings(detect_headings(synthetic_doc))}
        assert levels["II"] == 1 and levels["II.1"] == 2

    def test_toc_page_is_skipped(self, toc_doc):
        headings = detect_headings(toc_doc)
        assert _titles(headings) == ["I. Introduction", "II. Method"]
        assert {heading.page for heading in headings} == {2}

    def test_unstyled_document_keeps_all_candidates(self):
        from ai_notebook.models import Heading

        plain = [Heading("1", "1. A", 0, 10.0), Heading("2", "2. B", 0, 50.0)]
        assert primary_headings(plain) == plain


class TestFindSection:
    @pytest.mark.parametrize(
        "query",
        ["4. Giả mã", "4. Giá mã", "Giả mã", "Giá mã", "mục 4", "4", "4. tên gõ sai hoàn toàn"],
    )
    def test_finds_the_same_section_however_it_is_asked(self, sample_doc, query):
        section = find_section(sample_doc, query)
        assert section is not None and section.title == "4. Giả mã"

    def test_section_ends_at_the_next_heading(self, sample_doc):
        headings = detect_headings(sample_doc)
        section = find_section(sample_doc, "4. Giả mã", headings)
        following = next(h for h in headings if h.section_id == "5")
        assert (section.end_page, section.end_y) == (following.page_index, following.y0)

    def test_last_section_runs_to_the_end_of_the_document(self, sample_doc):
        section = find_section(sample_doc, "6. Bài tập thực hành")
        assert section.end_y is None
        assert section.end_page == sample_doc.page_count - 1

    def test_section_can_span_pages(self, sample_doc):
        section = find_section(sample_doc, "5. Cài đặt Python")
        assert (section.start_page, section.end_page) == (0, 1)

    def test_parent_section_stops_at_its_first_child(self, synthetic_doc):
        headings = detect_headings(synthetic_doc)
        section = find_section(synthetic_doc, "I. Introduction", headings)
        child = next(h for h in headings if h.section_id == "I.1")
        assert section.end_y == child.y0

    def test_body_list_does_not_cut_the_section_short(self, synthetic_doc):
        # "1. Prepare the data" nằm trong mục II; mục II chỉ kết thúc ở II.1 (trang 2).
        section = find_section(synthetic_doc, "II. Method")
        assert section.end_page == 1

    def test_lowercase_roman_query(self, synthetic_doc):
        assert find_section(synthetic_doc, "ii.1. details").title == "II.1. Details"

    def test_unknown_section_returns_none(self, sample_doc):
        assert find_section(sample_doc, "7. Không có") is None

    def test_unknown_id_with_known_title_falls_back_to_title(self, sample_doc):
        assert find_section(sample_doc, "9. Giả mã").title == "4. Giả mã"


class TestSuggestHeadings:
    def test_suggests_closest_titles_first(self, sample_doc):
        headings = detect_headings(sample_doc)
        suggestions = _titles(suggest_headings(headings, "Cài đặt Java"))
        assert suggestions[0] == "5. Cài đặt Python (vòng lặp)"

    def test_respects_the_limit(self, sample_doc):
        headings = detect_headings(sample_doc)
        assert len(suggest_headings(headings, "a", limit=2)) <= 2
