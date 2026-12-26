"""Tầng dịch vụ: phân loại câu hỏi, trả lời, lưu trữ theo phiên."""

from __future__ import annotations

import os
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest
from semantic_fakes import ConceptEncoder

from ai_notebook.models import AnswerKind
from ai_notebook.pdf import PdfError
from ai_notebook.semantic import SemanticEngine
from ai_notebook.services import (
    Meaning,
    NotebookService,
    NotebookStorage,
    UploadError,
    parse_intent,
    safe_pdf_name,
)

SESSION = "a" * 32
OTHER_SESSION = "b" * 32
PDF_BYTES = b"%PDF-1.7\n%stub\n"


# --------------------------------------------------------------------------- #
# Phân loại câu hỏi
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Mục lục", (AnswerKind.TOC, None)),
        ("xem mục lục", (AnswerKind.TOC, None)),
        ("TOC", (AnswerKind.TOC, None)),
        ("Hình 2", (AnswerKind.FIGURE, 2)),
        ("cho xem hình 12", (AnswerKind.FIGURE, 12)),
        ("Figure 3", (AnswerKind.FIGURE, 3)),
        ("fig 4", (AnswerKind.FIGURE, 4)),
        ("4. Giả mã", (AnswerKind.SECTION, None)),
        ("Hình thức trình bày", (AnswerKind.SECTION, None)),  # "hình" không kèm số
        ("tìm: đệ quy", (AnswerKind.SEARCH, None)),
        ("Tim kiem : hình 2", (AnswerKind.SEARCH, None)),  # tiền tố thắng mọi cách hiểu khác
        ("search: recursion", (AnswerKind.SEARCH, None)),
        ("Tìm kiếm nhị phân", (AnswerKind.SECTION, None)),  # không có dấu hai chấm: là tên mục
        ("4. Giả mã: tổng quan", (AnswerKind.SECTION, None)),
    ],
)
def test_parse_intent(query, expected):
    assert parse_intent(query) == expected


# --------------------------------------------------------------------------- #
# Trả lời
# --------------------------------------------------------------------------- #


@pytest.fixture()
def service(settings):
    return NotebookService(settings)


class TestAnswer:
    def test_section(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "  4.   Giả mã ", tmp_path)
        assert answer.kind is AnswerKind.SECTION and answer.found
        assert answer.query == "4. Giả mã"  # khoảng trắng thừa được dọn
        assert answer.section.title == "4. Giả mã"

    def test_section_not_found_offers_alternatives(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "Cài đặt Java nâng cao", tmp_path)
        assert answer.kind is AnswerKind.MESSAGE and not answer.found
        assert "Không tìm thấy" in answer.message
        assert "2–3 từ khoá" in answer.message  # chỉ cách hỏi lại, bằng lời thường
        assert "5. Cài đặt Python (vòng lặp)" in answer.suggestions

    def test_keywords_fall_back_to_content_search(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "mảng đã sắp xếp", tmp_path)
        assert answer.kind is AnswerKind.SEARCH and answer.found
        assert "Không có mục nào tên “mảng đã sắp xếp”" in answer.message
        assert [hit.section for hit in answer.hits] == ["2. Điều kiện áp dụng", "1. Khái niệm"]
        assert answer.suggestions == ()  # mỗi kết quả đã dẫn tới mục của nó

    def test_section_title_wins_over_content_search(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "vòng lặp", tmp_path)
        assert answer.kind is AnswerKind.SECTION
        assert answer.section.title == "5. Cài đặt Python (vòng lặp)"

    def test_search_prefix_forces_content_search(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "tìm: vòng lặp", tmp_path)
        assert answer.kind is AnswerKind.SEARCH and answer.message == ""
        assert answer.query == "tìm: vòng lặp"
        # Từ cần tìm nằm trong đoạn, hoặc trong tên mục chứa đoạn đó.
        assert all("vòng lặp" in f"{hit.section} {hit.text}" for hit in answer.hits)
        assert "vòng lặp" in answer.hits[0].text  # đoạn nhắc thẳng tới nó đứng trước

    def test_search_prefix_without_keywords_explains_itself(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "tìm:", tmp_path)
        assert answer.kind is AnswerKind.MESSAGE and "từ khoá" in answer.message

    def test_search_without_results_says_so(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "search: quantum computing", tmp_path)
        assert answer.kind is AnswerKind.MESSAGE and not answer.found
        assert "Không có đoạn nào khớp với “quantum computing”" in answer.message

    def test_keyword_found_only_in_a_title_brings_up_that_section(self, service, sample_pdf, tmp_path):
        # "Giả mã" chỉ có ở tên mục; thân mục là một khung mã không chứa hai từ này.
        answer = service.answer(sample_pdf, "tìm: giả mã", tmp_path)
        assert answer.kind is AnswerKind.SEARCH and answer.sure
        assert [hit.section for hit in answer.hits] == ["4. Giả mã"]

    def test_search_debug_dict_is_compact_json(self, service, sample_pdf, tmp_path):
        import json

        data = service.answer(sample_pdf, "đệ quy", tmp_path).to_debug_dict()
        assert data["kind"] == "search" and len(data["hits"]) == 4
        assert all("spans" not in hit and hit["score"] > 0 for hit in data["hits"])
        json.dumps(data)

    def test_nothing_similar_still_suggests_the_first_sections(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "zzzz", tmp_path)
        assert answer.suggestions[0] == "1. Khái niệm"

    def test_figure(self, service, synthetic_pdf, tmp_path):
        answer = service.answer(synthetic_pdf, "figure 1", tmp_path)
        assert answer.kind is AnswerKind.FIGURE
        assert answer.figure.caption == "Figure 1: A red square"

    def test_missing_figure_suggests_existing_ones(self, service, synthetic_pdf, tmp_path):
        answer = service.answer(synthetic_pdf, "Hình 7", tmp_path)
        assert answer.kind is AnswerKind.MESSAGE
        assert answer.suggestions == ("Hình 1",)

    def test_missing_figure_in_document_without_figures(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "Hình 2", tmp_path)
        assert "không có hình nào" in answer.message and answer.suggestions == ()

    def test_toc_page(self, service, toc_pdf, tmp_path):
        answer = service.answer(toc_pdf, "Mục lục", tmp_path)
        assert answer.kind is AnswerKind.TOC
        assert answer.toc[0].title == "I. Introduction" and answer.toc[0].page == "2"

    def test_outline_when_there_is_no_toc_page(self, service, sample_pdf, tmp_path):
        answer = service.answer(sample_pdf, "Mục lục", tmp_path)
        assert answer.kind is AnswerKind.OUTLINE
        assert [entry.title for entry in answer.toc][:2] == ["1. Khái niệm", "2. Điều kiện áp dụng"]
        assert answer.toc[-1].page == "2"
        assert "tự động" in answer.message

    def test_empty_query(self, service, sample_pdf, tmp_path):
        assert service.answer(sample_pdf, "   ", tmp_path).kind is AnswerKind.MESSAGE

    def test_unreadable_file_becomes_a_message(self, service, tmp_path):
        broken = tmp_path / "broken.pdf"
        broken.write_bytes(b"%PDF-1.7 broken")
        answer = service.answer(broken, "1. Mở đầu", tmp_path / "out")
        assert answer.kind is AnswerKind.MESSAGE and "broken.pdf" in answer.message

    def test_debug_dict_is_compact_json(self, service, sample_pdf, tmp_path):
        import json

        data = service.answer(sample_pdf, "6. Bài tập thực hành", tmp_path).to_debug_dict()
        assert data["kind"] == "section" and "copy_text" not in data["section"]
        assert all(len(block.get("text", "")) <= 161 for block in data["section"]["blocks"])
        json.dumps(data)  # phải chuyển được sang JSON


class TestOutline:
    def test_outline_of_sample(self, service, sample_pdf):
        outline = service.outline(sample_pdf)
        assert outline.page_count == 2 and len(outline.headings) == 6
        assert outline.has_text_layer and not outline.has_toc_page
        assert outline.suggested_queries(4) == ["1. Khái niệm", "2. Điều kiện áp dụng", "Mục lục"]

    def test_outline_lists_only_primary_headings_and_figures(self, service, synthetic_pdf):
        outline = service.outline(synthetic_pdf)
        assert "1. Prepare the data" not in [heading.title for heading in outline.headings]
        assert outline.figure_numbers == (1,)
        assert outline.suggested_queries(4)[-1] == "Hình 1"

    def test_outline_detects_toc_page(self, service, toc_pdf):
        assert service.outline(toc_pdf).has_toc_page

    def test_outline_raises_for_broken_file(self, service, tmp_path):
        broken = tmp_path / "broken.pdf"
        broken.write_bytes(b"nope")
        with pytest.raises(PdfError):
            service.outline(broken)


# --------------------------------------------------------------------------- #
# Lưu trữ
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Bài giảng RAG (v2).PDF", "Bài giảng RAG (v2).pdf"),
        ("../../etc/passwd", "passwd.pdf"),
        ("C:\\Users\\x\\secret.pdf", "secret.pdf"),
        ('a<b>:"c|d?.pdf', "a_b_c_d_.pdf"),
        ("...pdf", "tai-lieu.pdf"),
        ("", "tai-lieu.pdf"),
        ("x" * 300 + ".pdf", "x" * 80 + ".pdf"),
    ],
)
def test_safe_pdf_name(raw, expected):
    assert safe_pdf_name(raw) == expected


class TestStorage:
    def test_saves_a_valid_pdf_inside_the_session_folder(self, settings):
        storage = NotebookStorage(settings, SESSION)
        path = storage.save_upload("../bài 1.pdf", PDF_BYTES)
        assert path == storage.uploads_dir / "bài 1.pdf"
        assert path.read_bytes() == PDF_BYTES
        assert settings.sessions_dir in path.parents

    @pytest.mark.parametrize(
        ("data", "reason"),
        [(b"", "rỗng"), (b"<html>not a pdf</html>", "không phải là tệp PDF")],
    )
    def test_rejects_invalid_uploads(self, settings, data, reason):
        with pytest.raises(UploadError, match=reason):
            NotebookStorage(settings, SESSION).save_upload("x.pdf", data)

    def test_rejects_oversized_uploads(self, tmp_path):
        from ai_notebook.config import Settings

        tiny_limit = Settings(runtime_dir=tmp_path, max_upload_mb=0)
        with pytest.raises(UploadError, match="lớn hơn giới hạn"):
            NotebookStorage(tiny_limit, SESSION).save_upload("x.pdf", PDF_BYTES)

    def test_sessions_do_not_share_files(self, settings):
        mine, theirs = NotebookStorage(settings, SESSION), NotebookStorage(settings, OTHER_SESSION)
        mine.save_upload("a.pdf", PDF_BYTES)
        theirs.save_upload("a.pdf", PDF_BYTES + b"other")
        mine.clear()
        assert not mine.root.exists()
        assert (theirs.uploads_dir / "a.pdf").is_file()

    @pytest.mark.parametrize("bad_id", ["", "short", "../escape-attempt", "a/b" * 8, "x" * 100])
    def test_rejects_unsafe_session_ids(self, settings, bad_id):
        with pytest.raises(ValueError):
            NotebookStorage(settings, bad_id)

    def test_render_dir_is_stable_and_specific(self, settings):
        storage = NotebookStorage(settings, SESSION)
        first = storage.render_dir("doc.pdf", "4. Giả mã")
        assert first == storage.render_dir("doc.pdf", "4.  giả   MÃ")  # cùng câu hỏi
        assert first != storage.render_dir("doc.pdf", "5. Cài đặt")
        assert first != storage.render_dir("other.pdf", "4. Giả mã")
        assert storage.rendered_dir in first.parents

    def test_render_dir_names_are_filesystem_safe(self, settings):
        directory = NotebookStorage(settings, SESSION).render_dir("d.pdf", '<>:"/\\|?* ../..')
        assert all(char.isalnum() or char == "-" for char in directory.name)

    def test_purge_removes_only_expired_sessions(self, settings):
        fresh, stale = NotebookStorage(settings, SESSION), NotebookStorage(settings, OTHER_SESSION)
        fresh.save_upload("a.pdf", PDF_BYTES)
        stale.save_upload("a.pdf", PDF_BYTES)
        two_days_ago = time.time() - 48 * 3600
        os.utime(stale.root, (two_days_ago, two_days_ago))

        assert NotebookStorage.purge_stale(settings) == 1
        assert fresh.root.exists() and not stale.root.exists()

    def test_purge_on_missing_runtime_dir_is_a_no_op(self, settings):
        assert NotebookStorage.purge_stale(settings) == 0
        assert not Path(settings.runtime_dir).exists()


class TestHandbookSample:
    """Tài liệu mẫu kiểu doanh nghiệp: hỏi một quy định, nhận nguyên văn kèm trang."""

    def test_outline_has_the_ten_numbered_sections(self, service, handbook_pdf):
        outline = service.outline(handbook_pdf)
        assert outline.page_count == 3
        assert [heading.title for heading in outline.headings][:3] == [
            "1. Giới thiệu và phạm vi",
            "2. Giờ làm việc và chấm công",
            "3. Nghỉ phép năm",
        ]
        assert len(outline.headings) == 10

    @pytest.mark.parametrize(
        ("query", "section"),
        [
            ("3. Nghỉ phép năm", "3. Nghỉ phép năm"),
            ("nghỉ phép", "3. Nghỉ phép năm"),
            ("hoàn ứng", "6. Công tác phí và hoàn ứng chi phí"),
            ("bao mat", "7. Bảo mật thông tin"),  # gõ không dấu
        ],
    )
    def test_questions_open_the_right_policy(self, service, handbook_pdf, tmp_path, query, section):
        answer = service.answer(handbook_pdf, query, tmp_path)
        assert answer.kind is AnswerKind.SECTION and answer.section.title == section

    def test_conversational_question_lists_passages_and_asks_to_check(self, service, handbook_pdf, tmp_path):
        answer = service.answer(handbook_pdf, "được nghỉ phép bao nhiêu ngày", tmp_path)
        assert answer.kind is AnswerKind.SEARCH
        assert "so theo chữ" in answer.message and "Không có mục nào tên" not in answer.message
        assert any("12 ngày phép năm" in hit.text for hit in answer.hits)

    def test_section_spanning_two_pages_keeps_its_text_in_order(self, service, handbook_pdf, tmp_path):
        section = service.answer(handbook_pdf, "7. Bảo mật thông tin", tmp_path).section
        assert section.page_span == (2, 3)
        text = " ".join(block.text for block in section.blocks if hasattr(block, "text"))
        assert text.index("ít nhất 12 ký tự") < text.index("Khoá màn hình") < text.index("trong vòng 1 giờ")
        assert "Sổ tay nhân viên" not in text  # header lặp lại ở đầu trang 3 không lọt vào nội dung

    def test_keyword_returns_the_exact_rule_with_its_page(self, service, handbook_pdf, tmp_path):
        answer = service.answer(handbook_pdf, "quên chấm công", tmp_path)
        assert answer.kind is AnswerKind.SEARCH
        first = answer.hits[0]
        assert first.section == "2. Giờ làm việc và chấm công" and first.page == 1
        assert "3 ngày làm việc" in first.text

    def test_missing_policy_is_reported_not_invented(self, service, handbook_pdf, tmp_path):
        answer = service.answer(handbook_pdf, "nghỉ thai sản", tmp_path)
        assert answer.kind is AnswerKind.MESSAGE and answer.section is None and not answer.hits
        assert "Không tìm thấy" in answer.message


class TestQuestions:
    """Câu hỏi như khi nói chuyện, khi chưa có mô hình tìm theo nghĩa."""

    def test_a_question_that_names_a_section_opens_it(self, service, handbook_pdf, tmp_path):
        answer = service.answer(handbook_pdf, "bảo mật thông tin là gì", tmp_path)
        assert answer.kind is AnswerKind.SECTION and answer.section.title == "7. Bảo mật thông tin"

    def test_a_question_about_something_in_a_section_gets_the_passage(self, service, handbook_pdf, tmp_path):
        answer = service.answer(handbook_pdf, "nghỉ phép năm được bao nhiêu ngày", tmp_path)
        assert answer.kind is AnswerKind.SEARCH and answer.is_question and answer.sure
        assert "12 ngày phép năm" in answer.hits[0].text

    @pytest.mark.parametrize("query", ["mục 4 nói gì", "phần 4", "4."])
    def test_a_section_number_opens_the_section(self, service, handbook_pdf, tmp_path, query):
        answer = service.answer(handbook_pdf, query, tmp_path)
        assert answer.section is not None and answer.section.title == "4. Nghỉ ốm và nghỉ việc riêng"

    def test_arabic_number_finds_a_roman_section(self, service, synthetic_pdf, tmp_path):
        answer = service.answer(synthetic_pdf, "mục 4", tmp_path)
        assert answer.section is not None and answer.section.title.startswith("IV.")

    def test_typing_without_accents_says_what_was_searched(self, service, handbook_pdf, tmp_path):
        answer = service.answer(handbook_pdf, "mat khau phai dai bao nhieu ky tu", tmp_path)
        assert answer.corrected == "mật khẩu phải dài bao nhiêu ký tự"
        assert "ít nhất 12 ký tự" in answer.hits[0].text

    def test_an_answer_the_document_lacks_is_flagged(self, service, handbook_pdf, tmp_path):
        answer = service.answer(handbook_pdf, "quán ăn trưa gần văn phòng nào ngon", tmp_path)
        assert not answer.sure and "Có thể tài liệu này không nói về" in answer.message


class TestMeaning:
    """Có mô hình (giả): kết quả tính cả nghĩa, và giao diện biết mọi việc đang tới đâu."""

    @staticmethod
    def _service(settings, tmp_path, **options) -> NotebookService:
        defaults = {
            "load": lambda _directory: ConceptEncoder(),
            "has_packages": lambda: True,
            "installed": lambda _d: True,
        }
        return NotebookService(settings, SemanticEngine(tmp_path / "models", **{**defaults, **options}))

    def test_question_in_other_words_finds_the_rule(self, settings, handbook_pdf, tmp_path):
        service = self._service(settings, tmp_path)
        answer = service.answer(handbook_pdf, "cưới vợ được nghỉ mấy ngày", tmp_path)
        assert answer.by_meaning and answer.is_question
        assert any("kết hôn" in hit.text for hit in answer.hits)

    def test_keywords_that_nothing_mentions_get_the_nearest_passages(self, settings, handbook_pdf, tmp_path):
        answer = self._service(settings, tmp_path).answer(handbook_pdf, "tìm: tiệc cưới ở nhà hàng", tmp_path)
        assert answer.by_meaning and not answer.sure
        assert "Không có đoạn nào nói rõ về “tiệc cưới ở nhà hàng”" in answer.message

    def test_status_follows_the_document(self, settings, handbook_pdf, tmp_path):
        service = self._service(settings, tmp_path)
        assert service.meaning_status().state is Meaning.ON
        service.prepare(handbook_pdf)
        service.answer(handbook_pdf, "cưới vợ được nghỉ mấy ngày", tmp_path)  # chờ đọc xong
        assert service.meaning_status(handbook_pdf).state is Meaning.ON

    def test_answers_by_words_while_the_document_is_being_read(self, settings, handbook_pdf, tmp_path):
        release = threading.Event()

        class Slow(ConceptEncoder):
            def encode_passages(self, texts, report=None):
                release.wait(10)
                return super().encode_passages(texts, report)

        service = self._service(replace(settings, semantic_wait_seconds=0.05), tmp_path, load=lambda _d: Slow())
        answer = service.answer(handbook_pdf, "được nghỉ phép bao nhiêu ngày", tmp_path)
        assert not answer.by_meaning and "đang đọc tài liệu" in answer.message
        assert service.meaning_status(handbook_pdf).state is Meaning.READING
        release.set()

    def test_turning_it_on_downloads_the_model(self, settings, tmp_path):
        calls = []
        service = self._service(
            settings,
            tmp_path,
            installed=lambda _d: bool(calls),
            fetch=lambda directory, report, *, base_url: calls.append(directory),
        )
        status = service.meaning_status()
        assert status.state is Meaning.OFF and status.megabytes == 135
        service.turn_on_meaning()
        for _attempt in range(200):
            if service.meaning_status().state is Meaning.ON:
                break
            time.sleep(0.02)
        assert calls == [tmp_path / "models"]

    @pytest.mark.parametrize(
        ("options", "state"),
        [({"has_packages": lambda: False}, Meaning.UNAVAILABLE), ({"load": lambda _d: 1 / 0}, Meaning.BROKEN)],
    )
    def test_it_steps_aside_when_it_cannot_run(self, settings, handbook_pdf, tmp_path, options, state):
        service = self._service(settings, tmp_path, **options)
        answer = service.answer(handbook_pdf, "được nghỉ phép bao nhiêu ngày", tmp_path)
        assert answer.hits and not answer.by_meaning
        assert service.meaning_status(handbook_pdf).state is state

    def test_switched_off_or_unreadable_file(self, settings, handbook_pdf, tmp_path):
        off = NotebookService(settings)
        off.turn_on_meaning()
        assert off.meaning_status().state is Meaning.UNAVAILABLE and off.prepare(handbook_pdf) is None
        broken = tmp_path / "broken.pdf"
        broken.write_bytes(b"%PDF-1.7 broken")
        assert self._service(settings, tmp_path).prepare(broken) is None


class TestManifest:
    """``notebook.json``: thứ cho phép tải lại trang mà không mất notebook."""

    def test_round_trip(self, settings):
        storage = NotebookStorage(settings, SESSION)
        assert storage.load_manifest() == {}
        assert not NotebookStorage.has_notebook(settings, SESSION)

        storage.save_manifest({"version": 1, "name": "Sổ tay", "history": ["4. Giả mã"]})
        assert storage.load_manifest() == {"version": 1, "name": "Sổ tay", "history": ["4. Giả mã"]}
        assert NotebookStorage.has_notebook(settings, SESSION)
        assert not list(storage.root.glob("*.tmp"))  # không để lại tệp ghi dở

        storage.drop_manifest()
        storage.drop_manifest()  # xoá lần hai không lỗi
        assert not NotebookStorage.has_notebook(settings, SESSION)

    @pytest.mark.parametrize("content", ["{không phải json", "[1, 2]", ""])
    def test_broken_manifest_reads_as_empty(self, settings, content):
        storage = NotebookStorage(settings, SESSION)
        storage.root.mkdir(parents=True)
        storage.manifest_path.write_text(content, encoding="utf-8")
        assert storage.load_manifest() == {}

    @pytest.mark.parametrize("bad_id", ["", "short", "../escape-attempt", "x" * 100])
    def test_unsafe_or_unknown_session_ids_have_no_notebook(self, settings, bad_id):
        assert not NotebookStorage.has_notebook(settings, bad_id)
        assert not NotebookStorage.has_notebook(settings, OTHER_SESSION)

    def test_owns_only_its_own_uploads(self, settings, sample_pdf):
        mine, theirs = NotebookStorage(settings, SESSION), NotebookStorage(settings, OTHER_SESSION)
        path = mine.save_upload("a.pdf", PDF_BYTES)
        assert mine.owns(path) and mine.owns(str(path))
        assert not theirs.owns(path)
        assert not mine.owns(mine.uploads_dir / ".." / ".." / OTHER_SESSION / "uploads" / "a.pdf")
        assert not mine.owns(sample_pdf)
        assert not mine.owns(mine.uploads_dir / "missing.pdf")
        assert not mine.owns("\0bad")
