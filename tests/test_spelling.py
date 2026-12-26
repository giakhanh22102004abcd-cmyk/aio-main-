"""Đoán lại chữ gõ không dấu, sai dấu, sai chữ: theo chữ của tài liệu, rồi tới các từ thường gặp."""

from __future__ import annotations

import unicodedata

import pytest

from ai_notebook.pdf.spelling import FREQUENT_COUNT, Speller, common_phrases

TEXTS = [
    "Căn bậc hai nguyên của n là số nguyên lớn nhất có bình phương không vượt quá n.",
    "Viết lại hàm dưới dạng đệ quy rồi so sánh với vòng lặp.",
    "Điện thoại không vào được: kiểm tra cùng Wi-Fi với máy tính.",
    "Đồng bộ báo sai token: sao chép lại token ở tab cấu hình.",
    "An embedding is a vector. An embedding model reads text. Each embedding has a length.",
]


@pytest.fixture(scope="module")
def speller() -> Speller:
    return Speller(TEXTS)


class TestAccents:
    @pytest.mark.parametrize(
        ("typed", "meant"),
        [
            ("dien thoai khong vao duoc", "điện thoại không vào được"),
            ("can bac hai", "căn bậc hai"),
            ("vong lap la gi", "vòng lặp là gì"),
            ("Dien thoai?", "Điện thoại?"),  # viết hoa và dấu câu giữ như đã gõ
        ],
    )
    def test_accents_come_from_the_document(self, speller, typed, meant):
        assert speller.correct(typed) == meant

    def test_a_lone_ambiguous_word_is_not_guessed(self):
        speller = Speller(["má của quả táo", "mã của hàm", "đệ quy"])
        assert speller.correct("ma") == "ma"  # "má" hay "mã"? để tìm cả hai
        assert speller.correct("quy") == "quy"

    def test_question_words_are_known_even_when_the_document_lacks_them(self, speller):
        assert speller.correct("mat bao lau") == "mất bao lâu"
        assert speller.correct("bao nhieu ngay") == "bao nhiêu ngày"

    def test_one_missing_accent_in_an_accented_question(self, speller):
        assert speller.correct("đồng bô báo sai") == "đồng bộ báo sai"

    def test_everyday_words_need_not_be_in_the_document(self, speller):
        assert speller.correct("mat may cham cong thi bao ai") == "mất máy chấm công thì báo ai"
        assert speller.correct("nghi om co can giay bac si khong") == "nghỉ ốm có cần giấy bác sĩ không"

    def test_the_document_comes_before_everyday_words(self):
        speller = Speller(["Thẻ nắm giữ quyền vào cửa. Người nắm giữ thẻ phải ký nhận."])
        assert speller.correct("nam giu the") == "nắm giữ thẻ"  # "năm" hay gặp hơn, nhưng ở đây là "nắm giữ"

    def test_unknown_words_stay_as_typed(self, speller):
        assert speller.correct("xem zalo tren laptop") == "xem zalo trên laptop"

    @pytest.mark.parametrize("question", ["how can I run the model", "is the embedding a vector", "loss function"])
    def test_a_question_in_english_gets_no_accents(self, speller, question):
        assert speller.correct(question) == question

    def test_slips_in_an_english_question_are_still_fixed(self, speller):
        assert speller.correct("what is an embeding") == "what is an embedding"

    def test_an_english_name_does_not_make_the_question_english(self, speller):
        assert speller.correct("phong hop cua Bank of America o dau") == "phòng họp của Bank of America ở đâu"


class TestSlips:
    @pytest.mark.parametrize(
        ("typed", "meant"),
        [
            ("căn bậc hia", "căn bậc hai"),  # đảo hai chữ cái
            ("báo sai toke", "báo sai token"),  # thiếu một chữ
            ("embeding", "embedding"),  # dài hơn mọi âm tiết tiếng Việt: không cần từ bên cạnh
        ],
    )
    def test_one_wrong_letter(self, speller, typed, meant):
        assert speller.correct(typed) == meant

    def test_a_short_unknown_word_needs_its_neighbour(self, speller):
        # "hia" chỉ cách "hai" một chữ, nhưng không có gì cho thấy người dùng định gõ "hai".
        assert speller.correct("đôi hia bảy dặm") == "đôi hia bảy dặm"

    @pytest.mark.parametrize(
        "typed",
        [
            "điện thoại không vào được thì làm sao",
            "so sánh đệ quy với vòng lặp",
            "bảng băm",  # tài liệu không có: không được đoán bừa
            "mua cửa sổ mới",
        ],
    )
    def test_correct_typing_is_left_alone(self, speller, typed):
        assert speller.correct(typed) == typed


class TestInput:
    def test_nothing_to_correct(self, speller):
        assert speller.correct("") == ""
        assert speller.correct("?!") == "?!"

    def test_decomposed_accents_are_composed_first(self, speller):
        assert speller.correct(unicodedata.normalize("NFD", "đệ quy")) == "đệ quy"

    def test_an_empty_document_still_knows_everyday_words(self):
        assert Speller([]).correct("hoan ung o dau") == "hoàn ứng ở đâu"
        assert Speller([]).correct("kubernetes ingress") == "kubernetes ingress"


class TestCommonWords:
    def test_every_entry_is_composed_lowercase_and_listed_once(self):
        phrases = [phrase for phrase, _times in common_phrases()]
        assert all(phrase == unicodedata.normalize("NFC", phrase).lower() for phrase in phrases)
        assert len(phrases) == len(set(phrases)) > 800

    def test_the_most_frequent_group_holds_single_words(self):
        frequent = [phrase for phrase, times in common_phrases() if times == FREQUENT_COUNT]
        assert {"là", "của", "không"} <= set(frequent) and not any(" " in phrase for phrase in frequent)
