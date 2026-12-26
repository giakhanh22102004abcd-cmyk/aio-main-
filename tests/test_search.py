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
    Marker,
    Passage,
    QueryTerm,
    asks_question,
    excerpt_around,
    make_excerpt,
    parse_query,
    titles_containing,
    tokenize,
    words,
)
from ai_notebook.pdf.words import split_sentences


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


class TestSentences:
    def test_splits_at_sentence_ends_and_semicolons(self):
        text = (
            "Ngày phép chưa dùng được chuyển sang năm sau. Sau thời hạn đó thì được trả bằng tiền; không cộng dồn thêm."
        )
        assert split_sentences(text) == [
            "Ngày phép chưa dùng được chuyển sang năm sau.",
            "Sau thời hạn đó thì được trả bằng tiền;",
            "không cộng dồn thêm.",
        ]

    def test_scraps_join_their_neighbour(self):
        assert split_sentences("Hà Nội và TP. Hồ Chí Minh là hai thành phố lớn.") == [
            "Hà Nội và TP. Hồ Chí Minh là hai thành phố lớn."
        ]

    def test_code_is_one_piece(self):
        code = "x = 1; y = 2\nreturn x. y"
        assert split_sentences(code) == [code]

    def test_numbers_are_not_sentence_ends(self):
        assert split_sentences("Tối đa 900.000 đồng/đêm tại Hà Nội.") == ["Tối đa 900.000 đồng/đêm tại Hà Nội."]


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
        assert asks_question("tắt cửa sổ rồi mà phần mềm cũ còn chạy")  # dài như một câu nói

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
        others = ["nothing", "to", "see", "here", "just", "some", "other", "short", "words"]
        hits = _index(strong, weak, *others).search("zebra")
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


class TestContext:
    """Tên mục và tiêu đề phụ nói thay những gì đoạn văn không nhắc lại."""

    WINDOWS = "5. Chạy trên Windows"

    def _index(self) -> SearchIndex:
        return SearchIndex(
            [
                Passage("Phím tắt", 3, self.WINDOWS, is_label=True),
                Passage("Ví dụ:", 3, self.WINDOWS, "Phím tắt"),
                Passage("Ctrl + K tìm kiếm.", 3, self.WINDOWS, "Phím tắt"),
                Passage("Alt + N thêm người mới vào danh sách đang mở.", 3, self.WINDOWS, "Phím tắt"),
                Passage("Tải tệp nén về rồi giải nén.", 4, "6. Chạy trên MacBook"),
            ]
        )

    @pytest.mark.parametrize(
        ("section", "label", "context"),
        [
            ("5. Chạy trên Windows", "Phím tắt", "Chạy trên Windows. Phím tắt"),
            ("III.2 Chunking", "", "Chunking"),
            ("IV. Kết luận", "", "Kết luận"),
            ("DIY tại nhà", "", "DIY tại nhà"),  # không phải số La Mã
            ("", "", ""),
        ],
    )
    def test_context_drops_the_section_number(self, section, label, context):
        assert Passage("…", 1, section, label).context == context

    def test_words_of_the_section_count(self):
        hits = self._index().search("macbook giải nén")
        assert hits[0].section == "6. Chạy trên MacBook"

    def test_borrowed_words_weigh_the_same_for_short_and_long_passages(self):
        index = self._index()
        terms = parse_query("windows")
        assert index.score(terms, 2) == index.score(terms, 3) > 0
        assert index.score(terms, 4) == 0

    def test_a_label_gives_way_to_the_text_below_it(self):
        hits = self._index().search("phím tắt")
        assert _texts(hits)[:2] == ["Ctrl + K tìm kiếm.", "Phím tắt"]
        assert hits[0].label == "Phím tắt"

    def test_a_lead_in_is_never_a_result(self):
        assert "Ví dụ:" not in _texts(self._index().search("ví dụ phím tắt"))

    def test_labels_are_read_from_the_document(self, sample_doc):
        by_text = {passage.text: passage for passage in collect_passages(sample_doc)}
        label = by_text["Bài 2: Lần xuất hiện cuối cùng"]
        assert label.is_label and label.label == ""
        below = next(passage for text, passage in by_text.items() if text.startswith("Mảng có thể chứa"))
        assert below.label == label.text and not below.is_label
        assert not by_text["Ví dụ:"].is_label


class TestFind:
    """Từ khoá thì lọc chặt; câu hỏi thì luôn đưa ra đoạn gần nhất, kèm mức độ chắc."""

    TEXTS = ("Nhân viên được 12 ngày phép năm.", "Giờ làm việc từ 8:30 đến 17:30.", "Mật khẩu dài ít nhất 12 ký tự.")

    def test_keywords_without_a_match_find_nothing(self):
        findings = _index(*self.TEXTS).find("quy trình tuyển dụng", strict=True)
        assert findings.hits == () and not findings.sure

    def test_a_question_far_from_the_text_is_answered_but_not_trusted(self):
        findings = _index(*self.TEXTS).find("công ty có trả tiền gửi xe hằng ngày không", strict=False)
        assert findings.hits and not findings.sure

    def test_a_question_close_to_the_text_is_sure(self):
        findings = _index(*self.TEXTS).find("mat khau dai bao nhieu ky tu", strict=False)
        assert findings.sure and findings.query == "mật khẩu dài bao nhiêu ký tự"
        assert findings.hits[0].text == self.TEXTS[2]

    def test_coverage_counts_rare_words_more(self):
        index = _index("báo cáo tuần", "báo cáo tháng", "báo cáo năm", "sổ tay nhân viên")
        assert index.coverage(parse_query("báo cáo tuần"), 0) == pytest.approx(1.0)
        assert index.coverage(parse_query("báo cáo quý"), 0) < 0.6
        assert index.coverage([], 0) == 0.0

    def test_words_scattered_over_a_long_passage_are_not_an_answer(self):
        long = (
            "Nhân viên gửi đơn trên ứng dụng nội bộ. Kế toán chi trả công tác phí theo kỳ lương gần nhất. "
            "Xe máy để ở tầng hầm trong giờ hành chính."
        )
        index = _index(long, "Mật khẩu dài ít nhất 12 ký tự.", "Khoá màn hình khi rời chỗ ngồi.")
        together, scattered = parse_query("kế toán chi trả công tác phí"), parse_query("nhân viên kế toán để xe máy")
        assert index.closeness(together, 0) == pytest.approx(1.0) == index.coverage(scattered, 0)
        assert index.closeness(scattered, 0) < 0.6
        assert index.closeness(parse_query("khoá màn hình"), 2) == 1.0  # đoạn một câu: như nhau

    def test_a_compound_word_is_marked_only_as_a_whole(self):
        index = _index("Phụ cấp cho mỗi ngày công tác.", "Đi công tác bằng phương tiện công cộng.")
        best = index.find("đi công tác", strict=False).hits[0]
        assert best.text == "Đi công tác bằng phương tiện công cộng."
        assert _marked(best) == ["Đi", "công", "tác"]  # không tô chữ "công" trong "công cộng"

    def test_linking_words_do_not_make_compounds(self):
        index = SearchIndex([Passage("Mảng phải được sắp xếp.", 1), Passage("Cho một mảng đã sắp xếp.", 1)])
        hits = {hit.text: _marked(hit) for hit in index.find("mảng đã sắp xếp", strict=False).hits}
        assert hits["Mảng phải được sắp xếp."] == ["Mảng", "sắp", "xếp"]

    def test_only_the_typed_form_is_marked(self):
        index = _index("Gửi đơn trên ứng dụng nội bộ.", "Ngày phép chưa dùng được chuyển sang năm sau.")
        hits = {hit.text: hit for hit in index.find("phép chưa dùng trên ứng", strict=False).hits}
        assert "dụng" not in _marked(hits["Gửi đơn trên ứng dụng nội bộ."])
        assert "dùng" in _marked(hits["Ngày phép chưa dùng được chuyển sang năm sau."])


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


class TestMarker:
    WORK_TRIP = Marker(forms={"cong": "công"}, compounds=frozenset({("cong", "tac")}))

    def test_other_words_are_still_marked(self):
        text, spans = make_excerpt("Đi xe công cộng.", ["di", "cong", "tac"], marker=self.WORK_TRIP)
        assert [text[start:end] for start, end in spans] == ["Đi"]

    def test_half_a_compound_is_better_than_nothing(self):
        text, spans = make_excerpt("Phương tiện công cộng.", ["cong", "tac"], marker=self.WORK_TRIP)
        assert [text[start:end] for start, end in spans] == ["công"]


class TestExcerptAround:
    """Trích đoạn giữ trọn câu đáng đọc nhất và cho biết nó nằm ở đâu."""

    FIRST = "Công ty cấp máy tính xách tay và phụ kiện cần cho công việc."
    LAST = "Khi nghỉ việc, nhân viên hoàn trả thiết bị trước ngày làm việc cuối cùng."

    def test_short_passage_is_whole(self):
        text, spans, focus = excerpt_around(f"• {self.FIRST}  {self.LAST}", ["thiet"], self.LAST)
        assert text == f"{self.FIRST} {self.LAST}"
        assert text[slice(*focus)] == self.LAST
        assert [text[start:end] for start, end in spans] == ["thiết"]

    def test_long_passage_starts_at_the_sentence_when_it_would_not_fit(self):
        filler = "Phần này nói về việc khác và khá dài dòng. " * 8
        text, _spans, focus = excerpt_around(f"{filler}{self.LAST} {filler}", [], self.LAST, max_chars=200)
        assert text.startswith(f"{ELLIPSIS} {self.LAST}") and text.endswith(ELLIPSIS)
        assert text[slice(*focus)] == self.LAST

    def test_long_passage_keeps_its_beginning_when_the_sentence_fits(self):
        filler = "Phần này nói về việc khác và khá dài dòng. " * 8
        text, _spans, focus = excerpt_around(f"{self.FIRST} {self.LAST} {filler}", [], self.LAST, max_chars=200)
        assert text.startswith(self.FIRST) and text[slice(*focus)] == self.LAST

    def test_without_a_sentence_it_is_an_ordinary_excerpt(self):
        assert excerpt_around(self.FIRST, ["may"]) == (*make_excerpt(self.FIRST, ["may"]), None)
        assert excerpt_around(self.FIRST, [], "câu này không có trong đoạn")[2] is None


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
        code = search_document(sample_doc, "mid = (left + right)")
        assert {hit.section for hit in code[:2]} == {"4. Giả mã", "5. Cài đặt Python (vòng lặp)"}

    def test_unrelated_words_find_nothing(self, sample_doc):
        assert search_document(sample_doc, "Cài đặt Java nâng cao") == []
        assert search_document(sample_doc, "zzzz") == []

    def test_reuses_the_headings_it_is_given(self, synthetic_doc):
        from ai_notebook.pdf import detect_headings

        headings = detect_headings(synthetic_doc)
        (hit,) = search_document(synthetic_doc, "vector of numbers", headings)
        assert (hit.section, hit.page) == ("III. Results", 2)
        assert hit.text == "An embedding is a vector of numbers."
