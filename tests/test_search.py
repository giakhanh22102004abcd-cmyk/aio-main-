"""Tìm kiếm theo nội dung: tách từ, chấm điểm BM25, trích đoạn, lập chỉ mục tài liệu."""

from __future__ import annotations

import math
import unicodedata

import pytest

from ai_notebook.models import Heading
from ai_notebook.pdf import SearchIndex, collect_passages, search_document
from ai_notebook.pdf.search import (
    ACCENT_MISMATCH_WEIGHT,
    ELLIPSIS,
    K1,
    B,
    Passage,
    QueryTerm,
    asks_question,
    make_excerpt,
    parse_query,
    titles_containing,
    tokenize,
    words,
)


def _index(*texts: str) -> SearchIndex:
    return SearchIndex([Passage(text=text, page=1) for text in texts])


def _texts(hits) -> list[str]:
    return [hit.text for hit in hits]


def _marked(hit) -> list[str]:
    """Những từ được tô sáng trong trích đoạn."""
    return [hit.text[start:end] for start, end in hit.spans]


# --------------------------------------------------------------------------- #
# Tách từ
# --------------------------------------------------------------------------- #


class TestTokenize:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("Độ phức tạp O(log n)", ["do", "phuc", "tap", "o", "log", "n"]),
            ("binary_search(arr, x)", ["binary", "search", "arr", "x"]),
            ("GIẢ MÃ — giả mã", ["gia", "ma", "gia", "ma"]),
            ("Bài 2: x = -1", ["bai", "2", "x", "1"]),
            ("", []),
            ("… — !?", []),
        ],
    )
    def test_keys_are_lowercase_and_accent_free(self, text, expected):
        assert tokenize(text) == expected

    def test_composed_and_decomposed_accents_give_the_same_keys(self):
        composed = unicodedata.normalize("NFC", "Điều kiện áp dụng")
        decomposed = unicodedata.normalize("NFD", composed)
        assert composed != decomposed
        assert tokenize(composed) == tokenize(decomposed) == ["dieu", "kien", "ap", "dung"]

    def test_words_remember_where_they_came_from(self):
        text = "Tìm kiếm nhị phân"
        assert [(word.key, text[word.start : word.end]) for word in words(text)] == [
            ("tim", "Tìm"),
            ("kiem", "kiếm"),
            ("nhi", "nhị"),
            ("phan", "phân"),
        ]

    def test_words_in_other_scripts_are_skipped_not_mangled(self):
        assert tokenize("検索 search поиск") == ["search"]


class TestParseQuery:
    def test_terms_are_distinct_and_keep_their_order(self):
        assert [term.key for term in parse_query("tìm kiếm, TÌM kiếm nhị phân")] == ["tim", "kiem", "nhi", "phan"]

    def test_remembers_whether_the_user_typed_accents(self):
        assert parse_query("mã ma_tran") == [QueryTerm("ma", "mã"), QueryTerm("tran", None)]

    def test_empty_query_has_no_terms(self):
        assert parse_query("  ?! ") == []


class TestQuestionWords:
    """Câu hỏi kiểu nói chuyện: bỏ từ để hỏi, giữ từ nội dung."""

    @staticmethod
    def _keys(query: str) -> list[str]:
        return [term.key for term in parse_query(query)]

    @pytest.mark.parametrize(
        ("query", "keys"),
        [
            ("được nghỉ phép bao nhiêu ngày", ["nghi", "phep", "ngay"]),
            ("xin nghỉ phép như thế nào", ["xin", "nghi", "phep"]),
            ("mật khẩu phải dài bao nhiêu ký tự?", ["mat", "khau", "phai", "dai", "ky", "tu"]),
            ("nghỉ ốm có cần giấy bác sĩ không", ["nghi", "om", "can", "giay", "bac", "si"]),
            ("đi làm muộn thì báo cho ai", ["di", "lam", "muon", "bao", "cho"]),
        ],
    )
    def test_question_words_are_dropped(self, query, keys):
        assert self._keys(query) == keys

    def test_without_accents_only_phrases_are_dropped(self):
        # "duoc" có thể là "được" hay "dược": không đoán; "bao nhieu" thì không nhầm được.
        assert self._keys("duoc nghi phep bao nhieu ngay") == ["duoc", "nghi", "phep", "ngay"]
        assert self._keys("embedding la gi") == ["embedding"]

    def test_look_alikes_with_other_accents_are_kept(self):
        assert self._keys("lá cây") == ["la", "cay"]  # "lá", không phải "là"
        assert self._keys("thẻ nào") == ["the"]  # chỉ "nào" là từ để hỏi

    def test_a_query_of_question_words_only_is_kept_whole(self):
        assert self._keys("là gì") == ["la", "gi"]
        assert self._keys("bao nhiêu") == ["bao", "nhieu"]

    def test_tells_questions_from_keywords(self):
        assert asks_question("được nghỉ phép bao nhiêu ngày")
        assert not asks_question("nghỉ phép năm")
        assert not asks_question("là gì")  # không còn từ nội dung nào

    def test_conversational_question_finds_the_passage(self):
        index = _index("Nhân viên được 12 ngày phép năm.", "Giờ làm việc từ 8:30 đến 17:30.")
        # Trước đây "được", "bao", "nhiêu" cũng tính vào ngưỡng đa số: 3/6 từ có mặt, không đủ.
        assert _texts(index.search("được nghỉ phép bao nhiêu ngày")) == ["Nhân viên được 12 ngày phép năm."]
        hit = index.search("được nghỉ phép bao nhiêu ngày")[0]
        assert _marked(hit) == ["ngày", "phép"]  # từ để hỏi không được tô sáng


# --------------------------------------------------------------------------- #
# BM25
# --------------------------------------------------------------------------- #


class TestBm25:
    def test_idf_matches_the_formula(self):
        index = _index("red apple", "green apple pie recipe", "blue sky")
        assert index.idf("apple") == pytest.approx(math.log(1 + 1.5 / 2.5))  # có ở 2/3 đoạn
        assert index.idf("sky") == pytest.approx(math.log(1 + 2.5 / 1.5))  # có ở 1/3 đoạn
        assert index.idf("apple") < index.idf("sky") < index.idf("missing")

    def test_idf_stays_positive_for_a_word_found_everywhere(self):
        index = _index("apple one", "apple two", "apple three")
        assert index.idf("apple") > 0

    def test_score_matches_the_formula(self):
        index = _index("red apple", "green apple pie recipe", "blue sky")
        average = (2 + 4 + 2) / 3
        idf = math.log(1 + 1.5 / 2.5)

        def expected(length: int, count: int = 1) -> float:
            return idf * count * (K1 + 1) / (count + K1 * (1 - B + B * length / average))

        terms = parse_query("apple")
        assert index.score(terms, 0) == pytest.approx(expected(length=2))
        assert index.score(terms, 1) == pytest.approx(expected(length=4))
        assert index.score(terms, 2) == 0.0

    def test_shorter_passage_wins_when_the_match_is_the_same(self):
        hits = _index("green apple pie recipe from the old book", "red apple").search("apple")
        assert _texts(hits) == ["red apple", "green apple pie recipe from the old book"]

    def test_repeating_a_word_helps_less_and_less(self):
        index = _index("apple pear plum fig", "apple apple plum fig", "apple apple apple apple", "kiwi lime")
        once, twice, four_times = (index.score(parse_query("apple"), position) for position in range(3))
        assert once < twice < four_times
        assert twice - once > (four_times - twice) / 2  # mỗi lần lặp thêm đáng giá ít hơn
        assert four_times < K1 + 1 and four_times < 4 * once

    def test_rare_words_weigh_more_than_common_ones(self):
        index = _index("the cat sat", "the dog ran", "the bird flew", "a zebra and the cat")
        hits = index.search("the zebra")
        assert hits[0].text == "a zebra and the cat"

    def test_ties_keep_document_order(self):
        hits = _index("alpha beta", "gamma delta", "alpha beta").search("alpha")
        assert [hit.score for hit in hits] == [hits[0].score] * 2
        index = SearchIndex([Passage("alpha beta", page=1), Passage("alpha beta", page=7)])
        assert [hit.page for hit in index.search("alpha")] == [1, 7]

    @pytest.mark.parametrize(
        ("query", "found"),
        [
            ("alpha", True),  # 1/1
            ("alpha zzz", False),  # 1/2: một nửa là chưa đủ
            ("alpha beta zzz", True),  # 2/3
            ("alpha beta zzz yyy", False),  # 2/4
            ("alpha beta gamma zzz", True),  # 3/4
        ],
    )
    def test_most_query_words_must_be_present(self, query, found):
        assert bool(_index("alpha beta gamma delta", "other words here").search(query)) is found

    def test_weak_results_are_dropped(self):
        strong = "zebra"
        weak = "zebra " + "filler " * 80
        hits = _index(strong, weak, "nothing", "to", "see", "here").search("zebra")
        assert _texts(hits) == [strong]

    def test_limit(self):
        index = _index(*[f"apple number {number}" for number in range(9)])
        assert len(index.search("apple")) == 5
        assert len(index.search("apple", limit=2)) == 2

    def test_nothing_to_search_or_nothing_asked(self):
        assert SearchIndex([]).search("apple") == []
        assert _index("apple").search("   ") == []
        assert _index("apple").search("pear") == []
        assert len(_index("apple", "pear")) == 2

    def test_hit_reports_the_matched_terms(self):
        (hit,) = _index("Mảng phải được sắp xếp.").search("mảng đã sắp xếp")
        assert hit.terms == ("mang", "sap", "xep")
        assert _marked(hit) == ["Mảng", "sắp", "xếp"]


class TestAccents:
    def test_query_without_accents_finds_accented_text(self):
        assert _texts(_index("Viết lại dưới dạng đệ quy.", "Dùng vòng lặp.").search("de quy")) == [
            "Viết lại dưới dạng đệ quy."
        ]

    def test_typed_accents_prefer_the_exact_word(self):
        index = _index("ghi chú về má của quả táo", "ghi chú về mã của hàm sort", "đoạn không liên quan")
        assert _texts(index.search("mã"))[0] == "ghi chú về mã của hàm sort"
        # Gõ không dấu thì hai đoạn ngang nhau: giữ thứ tự trong tài liệu.
        assert _texts(index.search("ma"))[0] == "ghi chú về má của quả táo"

    def test_accent_mismatch_halves_the_term_weight(self):
        index = _index("ghi chú về má của quả táo", "ghi chú về mã của hàm sort")
        exact, mismatch = index.score(parse_query("mã"), 1), index.score(parse_query("mã"), 0)
        assert mismatch == pytest.approx(exact * ACCENT_MISMATCH_WEIGHT)

    def test_decomposed_text_is_found_and_highlighted_as_whole_words(self):
        """Một số PDF lưu dấu thanh thành ký tự rời (NFD); từ không được vỡ đôi vì thế."""
        passage = unicodedata.normalize("NFD", "Viết lại dưới dạng đệ quy.")
        (hit,) = _index(passage, "đoạn khác").search("đệ quy")
        assert _marked(hit) == ["đệ", "quy"]

    def test_mismatch_still_finds_text_extracted_without_accents(self):
        """PDF đôi khi mất dấu khi trích xuất; gõ có dấu vẫn phải tìm ra."""
        assert _texts(_index("Do phuc tap cua thuat toan", "Noi dung khac").search("độ phức tạp")) == [
            "Do phuc tap cua thuat toan"
        ]


# --------------------------------------------------------------------------- #
# Trích đoạn
# --------------------------------------------------------------------------- #


class TestExcerpt:
    def test_short_text_is_kept_whole_on_one_line(self):
        text, spans = make_excerpt("def run(items):\n    total = len(items)\n    return total", ["total"])
        assert text == "def run(items): total = len(items) return total"
        assert [text[start:end] for start, end in spans] == ["total", "total"]

    def test_long_text_is_cut_around_the_match(self):
        filler = "lorem ipsum dolor sit amet " * 30
        text, spans = make_excerpt(f"{filler}the zebra crossing {filler}", ["zebra"], max_chars=120)
        assert text.startswith(ELLIPSIS + " ") and text.endswith(" " + ELLIPSIS)
        assert len(text) <= 120 + 2 * len(ELLIPSIS + " ")
        assert [text[start:end] for start, end in spans] == ["zebra"]

    def test_cuts_fall_between_words(self):
        source = " ".join(f"word{number:03d}" for number in range(200))
        text, _spans = make_excerpt(source, ["word100"], max_chars=90)
        inner = text.strip(ELLIPSIS + " ")
        assert all(len(word) == 7 for word in inner.split())  # không từ nào bị cắt đôi
        assert "word100" in inner

    def test_start_of_a_long_text_has_no_leading_ellipsis(self):
        text, _spans = make_excerpt("zebra " + "filler " * 100, ["zebra"], max_chars=80)
        assert text.startswith("zebra") and text.endswith(ELLIPSIS)

    def test_window_covers_as_many_different_query_words_as_possible(self):
        filler = "lorem ipsum dolor sit amet " * 20
        source = f"alpha alone here. {filler}later alpha meets beta again. {filler}"
        text, spans = make_excerpt(source, ["alpha", "beta"], max_chars=100)
        assert {text[start:end] for start, end in spans} == {"alpha", "beta"}

    def test_no_match_falls_back_to_the_beginning(self):
        text, spans = make_excerpt("opening words " + "filler " * 100, ["absent"], max_chars=60)
        assert text.startswith("opening words") and spans == ()

    @pytest.mark.parametrize("bullet", ["• ", "- ", "– ", "* "])
    def test_list_marker_is_dropped(self, bullet):
        text, spans = make_excerpt(f"{bullet}Mảng phải được sắp xếp.", ["mang"])
        assert text == "Mảng phải được sắp xếp." and spans == ((0, 4),)

    def test_minus_sign_is_not_a_list_marker(self):
        assert make_excerpt("-1 nếu không tìm thấy", [])[0] == "-1 nếu không tìm thấy"

    def test_highlight_follows_accent_insensitive_matching(self):
        text, spans = make_excerpt("Giả mã và gia vị", ["gia"])
        assert [text[start:end] for start, end in spans] == ["Giả", "gia"]


# --------------------------------------------------------------------------- #
# Trên tài liệu thật
# --------------------------------------------------------------------------- #


class TestTitlesContaining:
    HEADINGS = [
        Heading(section_id="1", title="1. Khái niệm", page_index=0, y0=10),
        Heading(section_id="4", title="4. Giả mã", page_index=0, y0=30),
        Heading(section_id="5", title="5. Cài đặt Python (vòng lặp)", page_index=1, y0=10),
        Heading(section_id="6", title="6. Cài đặt Python (đệ quy)", page_index=1, y0=30),
    ]

    def titles(self, query: str, limit: int = 3) -> list[str]:
        return [heading.title for heading in titles_containing(self.HEADINGS, query, limit=limit)]

    def test_matches_ignore_accents_and_case(self):
        assert self.titles("gia ma") == ["4. Giả mã"]
        assert self.titles("PYTHON") == ["5. Cài đặt Python (vòng lặp)", "6. Cài đặt Python (đệ quy)"]

    def test_every_word_must_be_in_the_title(self):
        assert self.titles("cài đặt đệ quy") == ["6. Cài đặt Python (đệ quy)"]
        assert self.titles("giả mã python") == []

    def test_limit_and_empty_query(self):
        assert self.titles("python", limit=1) == ["5. Cài đặt Python (vòng lặp)"]
        assert self.titles("") == [] and self.titles("?!") == []


class TestDocument:
    def test_passages_carry_their_section_and_page(self, sample_doc):
        passages = collect_passages(sample_doc)
        by_text = {passage.text: passage for passage in passages}
        bullet = by_text["• Mảng phải được sắp xếp theo một thứ tự nhất định, thường là tăng dần."]
        assert (bullet.section, bullet.page) == ("2. Điều kiện áp dụng", 1)
        # Mục danh sách dài hai dòng vẫn là một đoạn, kể cả khi PyMuPDF tách nó làm hai khối.
        assert "• Truy cập được phần tử bất kỳ theo chỉ số trong thời gian hằng số, như với list của Python." in by_text
        assert passages[0].section == ""  # tên tài liệu đứng trước tiêu đề đầu tiên

    def test_headings_themselves_are_not_passages(self, sample_doc):
        texts = [passage.text for passage in collect_passages(sample_doc)]
        assert "4. Giả mã" not in texts and "1. Khái niệm" not in texts

    def test_code_lines_are_merged_and_line_numbers_dropped(self, sample_doc):
        code = [
            passage
            for passage in collect_passages(sample_doc)
            if passage.section.startswith("5.") and passage.page == 1
        ]
        assert len(code) == 1
        assert code[0].text.splitlines()[:2] == ["def binary_search(arr, x):", "left, right = 0, len(arr) - 1"]

    def test_code_block_of_the_synthetic_document(self, synthetic_doc):
        texts = [passage.text for passage in collect_passages(synthetic_doc)]
        assert "def run(items):\ntotal = len(items)\nreturn total" in texts
        assert "1. Prepare the data" in texts  # danh sách đánh số trong thân bài là nội dung

    def test_table_of_contents_page_is_not_indexed(self, toc_doc):
        assert [passage.text for passage in collect_passages(toc_doc)] == ["Introductory text.", "Method text."]
        assert search_document(toc_doc, "Conclusion") == []  # chỉ có trong mục lục

    def test_finds_content_by_keywords(self, sample_doc):
        hits = search_document(sample_doc, "mảng đã sắp xếp")
        assert (hits[0].section, hits[0].page) == ("2. Điều kiện áp dụng", 1)
        assert _marked(hits[0]) == ["Mảng", "sắp", "xếp"]
        assert hits[1].section == "1. Khái niệm"

    def test_accents_are_optional(self, sample_doc):
        with_accents = search_document(sample_doc, "đệ quy")
        assert len(with_accents) == 4
        assert _texts(search_document(sample_doc, "de quy")) == _texts(with_accents)

    def test_finds_symbols_and_code(self, sample_doc):
        big_o = search_document(sample_doc, "O(log n)")
        assert big_o and all(hit.section == "3. Độ phức tạp" for hit in big_o)
        code_hit = search_document(sample_doc, "mid = (left + right)")[0]
        assert code_hit.section == "5. Cài đặt Python (vòng lặp)"

    def test_unrelated_words_find_nothing(self, sample_doc):
        assert search_document(sample_doc, "Cài đặt Java nâng cao") == []
        assert search_document(sample_doc, "zzzz") == []

    def test_reuses_the_headings_it_is_given(self, synthetic_doc):
        from ai_notebook.pdf import detect_headings

        headings = detect_headings(synthetic_doc)
        (hit,) = search_document(synthetic_doc, "vector of numbers", headings)
        assert (hit.section, hit.page) == ("III. Results", 2)
        assert hit.text == "An embedding is a vector of numbers."
