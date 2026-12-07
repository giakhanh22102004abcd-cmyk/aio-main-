"""Chạy cả ứng dụng (không cần trình duyệt) bằng ``streamlit.testing.v1.AppTest``.

Mỗi kiểm thử đi một luồng thao tác của người dùng và khẳng định hai điều:
không có ngoại lệ nào lọt ra giao diện, và thứ người dùng cần thấy có trên trang.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ai_notebook.config import get_settings
from ai_notebook.ui.components import plain_label
from ai_notebook.ui.state import DEBUG_TOGGLE_KEY, QUERY_INPUT_KEY, SESSION_PARAM

pytestmark = pytest.mark.ui

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest

APP_FILE = str(Path(__file__).resolve().parents[1] / "app.py")
SUBMIT_LABEL = "Tìm"


@pytest.fixture()
def runtime_dir(tmp_path, monkeypatch) -> Path:
    """Chuyển thư mục dữ liệu tạm của ứng dụng vào thư mục của kiểm thử."""
    directory = tmp_path / "runtime"
    monkeypatch.setenv("AI_NOTEBOOK_RUNTIME_DIR", str(directory))
    get_settings.cache_clear()
    yield directory
    get_settings.cache_clear()


@pytest.fixture()
def app(runtime_dir):
    return _checked(AppTest.from_file(APP_FILE, default_timeout=60).run())


@pytest.fixture()
def reading(app):
    """Ứng dụng sau khi đã mở tài liệu mẫu."""
    return _checked(app.button(key="nb_use_sample").click().run())


def _checked(app):
    assert not app.exception, [error.value for error in app.exception]
    return app


def _keys(app, prefix: str) -> list[str]:
    return sorted(button.key for button in app.button if button.key and button.key.startswith(prefix))


def _page(app) -> str:
    """Toàn bộ HTML mà vùng đọc đã vẽ."""
    return "\n".join(element.value for element in app.main.markdown)


def _images(app) -> list:
    """Các ảnh trong vùng đọc ("imgs" ở Streamlit cũ, "image" ở bản mới)."""
    return list(app.main.get("image")) or list(app.main.get("imgs"))


def _ask(app, query: str):
    app.text_input(key=QUERY_INPUT_KEY).set_value(query)
    submit = next(button for button in app.button if button.label == SUBMIT_LABEL)
    return _checked(submit.click().run())


class TestEmptyState:
    def test_explains_the_app_and_offers_a_sample(self, app):
        page = _page(app)
        assert "Khánh AI Notebook" in page
        assert page.count('class="nb-step"') == 3
        assert _keys(app, "nb_use_sample") == ["nb_use_sample"]

    def test_says_what_problem_it_solves_with_input_and_output(self, app):
        page = _page(app)
        for term in ("Bài toán", "Đầu vào", "Đầu ra", "Dùng vào", "Chưa làm được"):
            assert f"<dt>{term}</dt>" in page
        assert "không gửi cho dịch vụ bên ngoài" in page

    def test_offers_a_business_sample_first(self, app):
        handbook = app.button(key="nb_use_handbook")
        assert handbook.label == "Sổ tay nhân viên (công ty hư cấu)" and handbook.proto.type == "primary"
        assert app.button(key="nb_use_sample").label == "Bài giảng tìm kiếm nhị phân"

    def test_nothing_to_ask_or_delete_yet(self, app):
        assert QUERY_INPUT_KEY not in [widget.key for widget in app.text_input]
        assert _keys(app, "nb_reset") == []
        assert _keys(app, "nb_outline_") == []


class TestReading:
    def test_opening_a_document_shows_query_box_outline_and_suggestions(self, reading):
        assert reading.text_input(key=QUERY_INPUT_KEY).value == ""
        assert len(_keys(reading, "nb_outline_")) == 6
        assert [reading.button(key=key).label for key in _keys(reading, "nb_suggest_")] == [
            plain_label("1. Khái niệm"),
            plain_label("2. Điều kiện áp dụng"),
            "Mục lục",
        ]
        assert "binary-search-algorithm.pdf" in _page(reading)

    def test_typed_query_shows_the_section_with_its_source(self, reading):
        app = _ask(reading, "4. Giả mã")
        page = _page(app)
        assert '<span class="nb-chip">Mục</span>' in page
        assert "<span>trang 1</span>" in page and "1 hình hoặc khung mã" in page
        assert 'aria-level="2">4. Giả mã</div>' in page
        assert len(_images(app)) == 1
        # Khung mã là ảnh; phần văn bản thay thế phải có để đọc bằng trình đọc màn hình và để sao chép.
        assert [expander.label for expander in app.main.expander] == ["Sao chép mã (dạng văn bản)"]
        assert app.code[0].value.startswith("1. Gán left = 0, right = n - 1")

    def test_answer_replaces_the_suggestions_and_enters_history(self, reading):
        app = _ask(reading, "4. Giả mã")
        assert _keys(app, "nb_suggest_") == []
        assert app.button(key="nb_history_0").label == plain_label("4. Giả mã")

    def test_suggestion_button_asks_and_fills_the_query_box(self, reading):
        app = _checked(reading.button(key="nb_suggest_0").click().run())
        assert app.text_input(key=QUERY_INPUT_KEY).value == "1. Khái niệm"
        assert 'aria-level="2">1. Khái niệm</div>' in _page(app)

    def test_widget_labels_keep_their_numbering(self, reading):
        """Streamlit đọc nhãn như Markdown; "1. Khái niệm" không được biến thành mục danh sách."""
        assert reading.button(key="nb_outline_0").label.startswith(r"1\.")
        assert reading.button(key="nb_suggest_0").label.startswith(r"1\.")

    def test_outline_button_opens_that_section(self, reading):
        app = _checked(reading.button(key="nb_outline_4").click().run())
        page = _page(app)
        assert "5. Cài đặt Python (vòng lặp)" in page
        assert "Trang 2" in page  # mục này vắt sang trang sau
        assert len(_images(app)) == 2

    def test_section_has_previous_and_next_buttons(self, reading):
        app = _checked(reading.button(key="nb_outline_0").click().run())
        assert _keys(app, "nb_prev") == []  # mục đầu tiên: không có mục trước
        assert app.button(key="nb_next").label == plain_label("Mục tiếp: 2. Điều kiện áp dụng")

        app = _checked(app.button(key="nb_next").click().run())
        assert 'aria-level="2">2. Điều kiện áp dụng</div>' in _page(app)
        assert app.button(key="nb_prev").label == plain_label("Mục trước: 1. Khái niệm")
        assert app.text_input(key=QUERY_INPUT_KEY).value == "2. Điều kiện áp dụng"

    def test_outline_marks_the_section_being_read(self, reading):
        def marked(app):
            return [key for key in _keys(app, "nb_outline_") if app.button(key=key).proto.type == "primary"]

        assert marked(reading) == []
        app = _checked(reading.button(key="nb_outline_3").click().run())
        assert marked(app) == ["nb_outline_3"]
        app = _ask(app, "mảng đã sắp xếp")  # kết quả tìm kiếm không phải một mục
        assert marked(app) == []

    def test_table_of_contents_falls_back_to_an_outline(self, reading):
        app = _ask(reading, "Mục lục")
        page = _page(app)
        assert "Dàn ý tự động" in page and '<ol class="nb-toc">' in page
        assert page.count('class="nb-toc-title"') == 6

    def test_unknown_section_offers_alternatives_that_work(self, reading):
        app = _ask(reading, "Cài đặt Java nâng cao")
        assert "Không tìm thấy" in _page(app)
        assert app.button(key="nb_alt_0").label == plain_label("5. Cài đặt Python (vòng lặp)")
        assert _keys(app, "nb_history_") == []  # câu hỏi hỏng không vào lịch sử

        app = _checked(app.button(key="nb_alt_0").click().run())
        assert 'aria-level="2">5. Cài đặt Python (vòng lặp)</div>' in _page(app)

    def test_keywords_show_matching_passages_with_a_way_into_the_section(self, reading):
        app = _ask(reading, "mảng đã sắp xếp")
        page = _page(app)
        assert '<span class="nb-chip">Tìm theo nội dung</span>' in page
        assert "Không có mục nào tên" in page
        assert "<mark>Mảng</mark> phải được <mark>sắp xếp</mark> theo một thứ tự nhất định" in page
        assert [app.button(key=key).label for key in _keys(app, "nb_hit_")] == [
            plain_label("Đọc mục 2. Điều kiện áp dụng"),
            plain_label("Đọc mục 1. Khái niệm"),
        ]
        assert app.button(key="nb_history_0").label == plain_label("mảng đã sắp xếp")

        app = _checked(app.button(key="nb_hit_0").click().run())
        assert app.text_input(key=QUERY_INPUT_KEY).value == "2. Điều kiện áp dụng"
        assert 'aria-level="2">2. Điều kiện áp dụng</div>' in _page(app)

    def test_search_prefix_searches_even_when_a_section_has_that_name(self, reading):
        app = _ask(reading, "tìm: vòng lặp")
        page = _page(app)
        assert '<span class="nb-chip">Tìm theo nội dung</span>' in page
        assert "<mark>vòng lặp</mark>" in page
        assert 'class="nb-note"' not in page  # người dùng chủ động tìm: không cần lời giải thích

    def test_keyword_found_only_in_a_title_leads_to_that_section(self, reading):
        app = _ask(reading, "tìm: giả mã")
        assert "có mục mang tên này" in _page(app)
        assert [app.button(key=key).label for key in _keys(app, "nb_alt_")] == [plain_label("4. Giả mã")]

        app = _checked(app.button(key="nb_alt_0").click().run())
        assert 'aria-level="2">4. Giả mã</div>' in _page(app)

    def test_blank_query_is_answered_with_guidance(self, reading):
        app = _ask(reading, "   ")
        assert 'class="nb-note"' in _page(app)

    def test_typed_query_is_html_escaped(self, reading):
        app = _ask(reading, "<script>alert(1)</script>")
        page = _page(app)
        assert "<script>" not in page and "&lt;script&gt;" in page

    def test_debug_toggle_is_hidden_from_users(self, reading):
        app = _ask(reading, "1. Khái niệm")
        assert not app.json
        assert not [toggle for toggle in app.toggle if toggle.key == DEBUG_TOGGLE_KEY]

    def test_debug_details_are_opt_in_for_developers(self, runtime_dir, monkeypatch):
        monkeypatch.setenv("AI_NOTEBOOK_DEV", "1")
        get_settings.cache_clear()
        app = _checked(AppTest.from_file(APP_FILE, default_timeout=60).run())
        app = _ask(_checked(app.button(key="nb_use_sample").click().run()), "1. Khái niệm")
        assert not app.json
        app.toggle(key=DEBUG_TOGGLE_KEY).set_value(True)
        app = _checked(app.run())
        assert len(app.json) == 1


def _reload(session_id: str):
    """Như người dùng bấm F5: một phiên Streamlit mới, cùng đường dẫn ``?phien=...``."""
    fresh = AppTest.from_file(APP_FILE, default_timeout=60)
    fresh.query_params[SESSION_PARAM] = session_id
    return _checked(fresh.run())


class TestReload:
    def test_reload_keeps_documents_history_and_the_open_section(self, reading):
        app = _ask(reading, "4. Giả mã")
        session_id = app.session_state["nb_session_id"]
        # Mã phiên nằm trên đường dẫn. AppTest của Streamlit 1.35 trả về danh sách giá
        # trị, các bản mới trả về một chuỗi.
        assert app.query_params[SESSION_PARAM] in (session_id, [session_id])

        again = _reload(session_id)
        assert again.session_state["nb_session_id"] == session_id
        assert len(_keys(again, "nb_outline_")) == 6
        assert again.button(key="nb_history_0").label == plain_label("4. Giả mã")
        assert again.text_input(key=QUERY_INPUT_KEY).value == "4. Giả mã"
        assert 'aria-level="2">4. Giả mã</div>' in _page(again)
        assert len(_images(again)) == 1

    @pytest.mark.parametrize("session_id", ["", "../../etc", "c" * 32])
    def test_unknown_or_unsafe_ids_open_an_empty_notebook(self, runtime_dir, session_id):
        app = _reload(session_id)
        assert app.session_state["nb_session_id"] != session_id
        assert _keys(app, "nb_use_sample") == ["nb_use_sample"]
        assert SESSION_PARAM not in app.query_params  # đường dẫn hỏng được dọn đi

    def test_empty_notebook_is_not_saved(self, app, runtime_dir):
        assert SESSION_PARAM not in app.query_params
        assert not list(runtime_dir.rglob("notebook.json"))


class TestHandbook:
    """Tình huống doanh nghiệp: nhân viên tra một quy định trong sổ tay."""

    @pytest.fixture()
    def handbook(self, app):
        return _checked(app.button(key="nb_use_handbook").click().run())

    def test_opens_with_its_outline_and_tips_from_the_document(self, handbook):
        assert len(_keys(handbook, "nb_outline_")) == 10
        page = _page(handbook)
        assert '<span class="nb-key">4. Nghỉ ốm và nghỉ việc riêng</span>' in page
        assert '<span class="nb-key">Hình' not in page  # sổ tay không có hình

    def test_answer_ends_with_its_source(self, handbook):
        app = _ask(handbook, "nghỉ phép")
        page = _page(app)
        assert 'aria-level="2">3. Nghỉ phép năm</div>' in page
        assert "Ngày phép chưa dùng được chuyển sang năm sau" in page
        citation = "<span>Nguồn</span> “so-tay-nhan-vien-mau.pdf”, trang 1, mục “3. Nghỉ phép năm”"
        assert citation in page

    def test_unknown_policy_is_not_invented(self, handbook):
        app = _ask(handbook, "nghỉ thai sản")
        page = _page(app)
        assert "Không tìm thấy" in page and 'class="nb-cite"' not in page
        assert _keys(app, "nb_history_") == []

    def test_reload_keeps_the_handbook(self, handbook):
        app = _ask(handbook, "hoàn ứng")
        again = _reload(app.session_state["nb_session_id"])
        assert len(_keys(again, "nb_outline_")) == 10
        assert 'aria-level="2">6. Công tác phí và hoàn ứng chi phí</div>' in _page(again)


class TestReset:
    def test_reset_needs_confirmation(self, reading):
        app = _checked(reading.button(key="nb_reset").click().run())
        assert len(app.warning) == 1
        assert _keys(app, "nb_reset") == ["nb_reset_cancel", "nb_reset_confirm"]
        assert len(_keys(app, "nb_outline_")) == 6  # chưa có gì bị xoá

    def test_cancel_keeps_everything(self, reading):
        app = _ask(reading, "4. Giả mã")
        app = _checked(app.button(key="nb_reset").click().run())
        app = _checked(app.button(key="nb_reset_cancel").click().run())
        assert _keys(app, "nb_reset") == ["nb_reset"]
        assert app.button(key="nb_history_0").label == plain_label("4. Giả mã")

    def test_confirm_returns_to_the_empty_state_and_deletes_files(self, reading, runtime_dir):
        app = _ask(reading, "4. Giả mã")
        assert list(runtime_dir.rglob("*.png")), "ảnh cắt phải nằm trong thư mục của phiên"

        app = _checked(app.button(key="nb_reset").click().run())
        app = _checked(app.button(key="nb_reset_confirm").click().run())
        assert _keys(app, "nb_use_sample") == ["nb_use_sample"]
        assert _keys(app, "nb_history_") == []
        assert [message.value for message in app.info] == [plain_label("Đã xoá notebook.")]
        assert not list(runtime_dir.rglob("*.png"))
        assert not list(runtime_dir.rglob("notebook.json"))
        assert SESSION_PARAM not in app.query_params  # tải lại trang không đưa notebook cũ trở về
