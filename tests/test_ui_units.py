"""Các phần của giao diện kiểm thử được mà không cần chạy ứng dụng:
bảng màu (độ tương phản WCAG), dựng HTML, trạng thái phiên."""

from __future__ import annotations

import pytest

from ai_notebook.config import PROJECT_ROOT, Settings
from ai_notebook.models import (
    Answer,
    AnswerKind,
    DocumentOutline,
    Heading,
    SearchHit,
    SectionContent,
    SectionRange,
    TextBlock,
    TocEntry,
)
from ai_notebook.services import UploadError
from ai_notebook.ui import components, theme, uploads
from ai_notebook.ui.compat import stretch
from ai_notebook.ui.state import QUERY_INPUT_KEY, Exchange, NotebookState, Source

# --------------------------------------------------------------------------- #
# Bảng màu
# --------------------------------------------------------------------------- #

AA_NORMAL_TEXT = 4.5  # WCAG 2.2, tiêu chí 1.4.3

TEXT_PAIRS = [
    ("text", "background"),
    ("text", "surface"),
    ("muted", "background"),
    ("muted", "surface"),
    ("accent", "background"),
    ("accent", "surface"),
    ("accent", "accent_soft"),
    ("text", "accent_soft"),  # dòng đang chọn ở thanh bên
    ("muted", "accent_soft"),
    ("text", "surface_strong"),  # dòng đang rê chuột
    ("text", "mark"),  # từ khớp được tô dạ quang trong kết quả tìm kiếm
    ("on_accent", "accent"),
    ("on_accent", "danger"),  # nút "Xoá hết"
]

AA_NON_TEXT = 3.0  # WCAG 2.2, tiêu chí 1.4.11: viền ô nhập, vùng thả tệp


def test_contrast_ratio_reference_values():
    assert theme.contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert theme.contrast_ratio("#777777", "#777777") == pytest.approx(1.0)
    assert theme.contrast_ratio("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)


@pytest.mark.parametrize(("foreground", "background"), TEXT_PAIRS)
def test_text_colors_meet_wcag_aa(foreground, background):
    ratio = theme.contrast_ratio(theme.PALETTE[foreground], theme.PALETTE[background])
    assert ratio >= AA_NORMAL_TEXT, f"{foreground} trên {background}: {ratio:.2f}:1"


@pytest.mark.parametrize("background", ["background", "surface"])
def test_control_borders_are_visible(background):
    ratio = theme.contrast_ratio(theme.PALETTE["control"], theme.PALETTE[background])
    assert ratio >= AA_NON_TEXT, f"control trên {background}: {ratio:.2f}:1"


def test_streamlit_english_is_translated_in_the_page_not_hidden_by_css():
    """Nhãn tiếng Việt do i18n.js đặt vào DOM (trình đọc màn hình đọc được), không phải CSS ``content``."""
    import json
    import re

    from ai_notebook.ui import i18n

    css = theme.stylesheet()
    assert "--nb-upload" not in css and "content: var(" not in css
    assert i18n.LOADER_MARKER in css  # iframe nạp mã được đưa ra khỏi dòng chảy của trang

    markup = i18n.loader_html(Settings().max_upload_mb)
    assert f'data-nb="{i18n.LOADER_MARKER}"' in markup
    assert markup.count("</") == 1 and markup.endswith("</script>")  # mã nhúng không đóng thẻ sớm
    payload = json.loads(re.search(r"const data = (\{.*\});\n", markup).group(1))
    assert payload["labels"]["limit"] == f"Tối đa {Settings().max_upload_mb} MB mỗi tệp"
    assert payload["labels"]["browse"] == "Chọn tệp"
    code = payload["code"]
    for original in ("Browse files", "files are not allowed", "File must be", "Press Enter to "):
        assert original in code
    # Mọi nhãn mà mã dùng đều được khai báo.
    # Nhãn của luật đổi lỗi có dạng [/mẫu/, "khoá"].
    used = set(re.findall(r"labels\.(\w+)", code)) | set(re.findall(r'/, "(\w+)"\],', code))
    assert {"tooLarge", "wrongType", "failed"} <= used
    assert used <= set(payload["labels"])


def test_streamlit_theme_matches_the_palette():
    try:
        import tomllib
    except ModuleNotFoundError:  # Python 3.10
        import tomli as tomllib

    config = tomllib.loads((PROJECT_ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    streamlit_theme = config["theme"]
    assert streamlit_theme["primaryColor"] == theme.PALETTE["accent"]
    assert streamlit_theme["backgroundColor"] == theme.PALETTE["background"]
    assert streamlit_theme["secondaryBackgroundColor"] == theme.PALETTE["surface"]
    assert streamlit_theme["textColor"] == theme.PALETTE["text"]
    assert config["server"]["maxUploadSize"] == Settings().max_upload_mb


def test_stylesheet_declares_every_palette_color():
    css = theme.stylesheet()
    for name, value in theme.PALETTE.items():
        assert f"--nb-{name.replace('_', '-')}:{value};" in css
    assert ".nb-prose" in css


def test_stylesheet_uses_only_declared_variables():
    import re

    css = theme.stylesheet()
    declared = set(re.findall(r"(--nb-[a-z-]+):", css))
    used = set(re.findall(r"var\((--nb-[a-z-]+)\)", css))
    assert used <= declared


# --------------------------------------------------------------------------- #
# Dựng HTML
# --------------------------------------------------------------------------- #


def test_escape_neutralises_html_and_math_delimiters():
    assert components.escape('<script>alert("x")</script> $a$') == (
        "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &#36;a&#36;"
    )


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("1. Khái niệm", r"1\. Khái niệm"),  # không thành mục của danh sách đánh số
        ("III.2. Chunking", r"III\.2\. Chunking"),
        ("bai_giang_v2.pdf", r"bai\_giang\_v2\.pdf"),  # không thành chữ nghiêng
        ("- ghi chú *quan trọng*", r"\- ghi chú \*quan trọng\*"),
        ("Giá $5 :red[x]", r"Giá \$5 \:red\[x\]"),
        ("Mục lục", "Mục lục"),
    ],
)
def test_plain_label_escapes_markdown(text, label):
    assert components.plain_label(text) == label


def test_prose_is_a_single_line_of_html():
    markup = components.prose_html([TextBlock("dòng 1\ndòng 2", 1), TextBlock("• a", 1)])
    assert "\n" not in markup  # dòng trống hay xuống dòng sẽ khiến Markdown cắt ngang HTML


def test_prose_escapes_document_text():
    markup = components.prose_html([TextBlock("if a < b && c > d: <b>đậm</b>", 1)])
    assert "<b>" not in markup and "&lt;b&gt;" in markup


def test_prose_roles():
    markup = components.prose_html(
        [TextBlock("4. Giả mã", 1, "heading"), TextBlock("Bài 1", 1, "strong"), TextBlock("Thân bài", 1)]
    )
    assert '<div class="nb-heading" role="heading" aria-level="2">4. Giả mã</div>' in markup
    assert '<div class="nb-subheading" role="heading" aria-level="3">Bài 1</div>' in markup
    assert "<p>Thân bài</p>" in markup


def test_bold_label_is_emphasis_not_a_heading():
    markup = components.prose_html(
        [TextBlock("Ví dụ:", 1, "strong"), TextBlock("Không dùng cho mảng chưa sắp xếp.", 1, "strong")]
    )
    assert 'role="heading"' not in markup
    assert "<p><strong>Ví dụ:</strong></p>" in markup


def test_adjacent_bullet_blocks_share_one_list():
    markup = components.prose_html(
        [TextBlock("Mở đầu:", 1), TextBlock("• một", 1), TextBlock("- hai", 1), TextBlock("Kết.", 1)]
    )
    assert markup.count("<ul>") == 1
    assert "<p>Mở đầu:</p><ul><li>một</li><li>hai</li></ul><p>Kết.</p>" in markup


def test_hard_line_breaks_stay_in_the_same_paragraph():
    markup = components.prose_html([TextBlock("trả về -1.\nVí dụ:", 1)])
    assert "<p>trả về -1.<br>Ví dụ:</p>" in markup


def test_continuation_line_stays_inside_its_list_item():
    markup = components.prose_html([TextBlock("• mục dài\nphần nối tiếp", 1)])
    assert "<li>mục dài<br>phần nối tiếp</li>" in markup


def test_negative_number_is_not_a_bullet():
    assert "<ul>" not in components.prose_html([TextBlock("-1 là giá trị trả về", 1)])


def test_toc_markup():
    markup = components.toc_html([TocEntry("I. Mở đầu", "2", 1), TocEntry("I.1. <Nền>", "", 2)])
    assert '<li class="nb-level-1"><span class="nb-toc-title">I. Mở đầu</span>' in markup
    assert '<span class="nb-toc-page">trang 2</span>' in markup
    assert "I.1. &lt;Nền&gt;" in markup and markup.count("nb-toc-page") == 1


def test_meta_line():
    markup = components.meta_html("Mục", ["a.pdf", "", "trang 1–2"])
    assert markup.count("<span>") == 2 and '<span class="nb-chip">Mục</span>' in markup


@pytest.mark.parametrize(("first", "last", "label"), [(3, 3, "trang 3"), (1, 2, "trang 1–2")])
def test_page_span_label(first, last, label):
    assert components.page_span_label(first, last) == label


def test_document_header_is_the_page_heading():
    markup = components.doc_header_html("<a>.pdf", components.outline_summary(2, 6, 0))
    assert '<div class="nb-title" role="heading" aria-level="1">&lt;a&gt;.pdf</div>' in markup
    assert '<div class="nb-doc-meta">2 trang · 6 mục</div>' in markup


def test_outline_summary_mentions_figures_only_when_there_are_some():
    assert components.outline_summary(10, 3, 0) == ["10 trang", "3 mục"]
    assert components.outline_summary(10, 3, 2) == ["10 trang", "3 mục", "2 hình"]


def test_document_header_without_details_has_no_empty_line():
    assert "nb-doc-meta" not in components.doc_header_html("a.pdf", ["", ""])


def test_side_title_with_count_and_icon():
    markup = components.side_title_html("Dàn ý", "6 mục", "list")
    assert '<span class="nb-side-count">6 mục</span>' in markup
    assert markup.count("<svg") == 1 and 'aria-hidden="true"' in markup
    assert "nb-side-count" not in components.side_title_html("Tài liệu")


def test_icons_are_decorative():
    for name in ("notebook", "file", "list", "clock"):
        markup = components.icon_html(name)
        assert markup.startswith('<svg class="nb-icon"') and 'aria-hidden="true"' in markup
    with pytest.raises(KeyError):
        components.icon_html("không-có")


def test_marker_is_invisible_to_screen_readers():
    assert components.marker_html("pager") == '<span class="nb-marker nb-marker-pager" aria-hidden="true"></span>'


def test_facts_are_a_definition_list_and_escaped():
    markup = components.facts_html([("Đầu vào", "PDF <có lớp chữ>"), ("Đầu ra", "nguyên văn")])
    assert markup.startswith('<dl class="nb-facts">') and markup.count("<dt>") == 2
    assert "<có" not in markup and "&lt;có lớp chữ&gt;" in markup


def test_citation_names_file_pages_and_section():
    assert components.citation_html("sổ tay.pdf", pages="trang 1–2", section="3. Nghỉ phép năm") == (
        '<p class="nb-cite"><span>Nguồn</span> “sổ tay.pdf”, trang 1–2, mục “3. Nghỉ phép năm”</p>'
    )
    assert components.citation_html("<a>.pdf", pages="trang 4") == (
        '<p class="nb-cite"><span>Nguồn</span> “&lt;a&gt;.pdf”, trang 4</p>'
    )


def test_sample_list_skips_missing_files(tmp_path):
    handbook = PROJECT_ROOT / "samples" / "so-tay-nhan-vien-mau.pdf"
    settings = Settings(sample_pdf=tmp_path / "missing.pdf", handbook_pdf=handbook)
    assert settings.sample_pdfs == (handbook,)
    assert Settings().sample_pdfs == (Settings().handbook_pdf, Settings().sample_pdf)


class TestTips:
    """Các ví dụ "cách hỏi" lấy tên mục và số hình có thật trong tài liệu đang mở."""

    @staticmethod
    def _tips(**outline):
        from ai_notebook.ui import reader

        return [typed for typed, _ in reader._tips(DocumentOutline(page_count=1, **outline))]

    def test_uses_a_real_heading_and_figure(self):
        headings = tuple(Heading(str(n), f"{n}. Mục {n}", 0, 1.0) for n in range(1, 7))
        typed = self._tips(headings=headings, figure_numbers=(3,))
        assert typed[0] == "4. Mục 4" and "Hình 3" in typed

    def test_drops_examples_the_document_cannot_answer(self):
        typed = self._tips()
        assert not any(tip.startswith(("Hình", "4.")) for tip in typed)
        assert "Mục lục" in typed

    def test_short_outline_uses_its_last_heading(self):
        assert self._tips(headings=(Heading("1", "1. Duy nhất", 0, 1.0),))[0] == "1. Duy nhất"


def test_tips_escape_and_pair_each_example():
    markup = components.tips_html([("<b>", "x"), ("Hình 2", "xem hình")])
    assert markup.count("<li>") == 2 and "<b>" not in markup
    assert '<span class="nb-key">Hình 2</span><span class="nb-key-result">xem hình</span>' in markup


class TestSectionPosition:
    HEADINGS = [
        Heading("1", "1. Mở đầu", page_index=0, y0=10),
        Heading("2", "2. Cài đặt", page_index=1, y0=10),
        Heading("3", "1. Mở đầu", page_index=4, y0=10),  # chương sau có mục trùng tên
    ]

    @staticmethod
    def _content(title: str, start_page: int) -> SectionContent:
        return SectionContent(title=title, range=SectionRange(title, "", start_page, 0.0, start_page))

    def test_name_and_page_pick_the_right_duplicate(self):
        assert components.section_position(self.HEADINGS, self._content("1. Mở đầu", 4)) == 2
        assert components.section_position(self.HEADINGS, self._content("1. Mở đầu", 0)) == 0

    def test_falls_back_to_the_name_alone(self):
        assert components.section_position(self.HEADINGS, self._content("2. Cài đặt", 3)) == 1

    def test_unknown_section(self):
        assert components.section_position(self.HEADINGS, self._content("9. Khác", 0)) is None


def test_stretch_matches_the_installed_streamlit():
    import inspect

    import streamlit as st

    kwargs = stretch(st.button)
    assert kwargs in ({"width": "stretch"}, {"use_container_width": True})
    assert set(kwargs) <= set(inspect.signature(st.button).parameters)


# --------------------------------------------------------------------------- #
# Trạng thái phiên
# --------------------------------------------------------------------------- #


def _exchange(query: str, source: Source, found: bool = True) -> Exchange:
    kind = AnswerKind.TOC if found else AnswerKind.MESSAGE
    return Exchange(query=query, answer=Answer(kind=kind, query=query), source=source)


class TestNotebookState:
    def test_new_session_gets_an_id_once(self):
        store: dict = {}
        first = NotebookState(store)
        again = NotebookState(store)
        assert first.is_new and not again.is_new
        assert first.session_id == again.session_id and len(first.session_id) == 32

    def test_adding_a_source_makes_it_active(self):
        state = NotebookState({})
        assert state.active_source is None
        first, second = Source("a.pdf", "/a.pdf"), Source("b.pdf", "/b.pdf")
        state.add_source(first)
        state.add_source(second)
        assert state.active_source == second and state.sources == [first, second]

    def test_re_adding_a_source_does_not_duplicate_it(self):
        state = NotebookState({})
        state.add_source(Source("a.pdf", "/a.pdf"))
        state.add_source(Source("a (mới).pdf", "/a.pdf"))
        assert [source.name for source in state.sources] == ["a (mới).pdf"]

    def test_ask_queues_the_query_and_fills_the_input(self):
        store: dict = {}
        state = NotebookState(store)
        state.ask("4. Giả mã")
        assert store[QUERY_INPUT_KEY] == "4. Giả mã"
        assert state.take_pending() == "4. Giả mã"
        assert state.take_pending() is None

    def test_history_is_recent_first_unique_and_bounded(self):
        state = NotebookState({})
        source = Source("a.pdf", "/a.pdf")
        for query in ["một", "hai", "MỘT", "ba"]:
            state.record(_exchange(query, source), max_history=2)
        assert state.history == ["ba", "MỘT"]
        assert state.current.query == "ba"

    def test_failed_queries_are_shown_but_not_kept_in_history(self):
        state = NotebookState({})
        state.record(_exchange("không có", Source("a.pdf", "/a.pdf"), found=False), max_history=5)
        assert state.current is not None and state.history == []

    def test_flashes_are_shown_once(self):
        state = NotebookState({})
        state.flash("success", "Đã thêm")
        assert [flash.text for flash in state.take_flashes()] == ["Đã thêm"]
        assert state.take_flashes() == []

    def test_reset_clears_everything_but_the_session(self):
        store: dict = {}
        state = NotebookState(store)
        session_id, uploader_key = state.session_id, state.uploader_key
        state.add_source(Source("a.pdf", "/a.pdf"))
        state.record(_exchange("một", state.active_source), max_history=5)
        state.request_reset()
        state.reset()
        assert state.sources == [] and state.current is None and state.history == []
        assert not state.confirming_reset
        assert state.session_id == session_id
        assert state.uploader_key != uploader_key  # ô tải tệp được làm trống

    def test_blank_notebook_name_falls_back_to_default(self):
        from ai_notebook.ui.state import DEFAULT_NOTEBOOK_NAME, NOTEBOOK_NAME_KEY

        store: dict = {}
        state = NotebookState(store)
        store[NOTEBOOK_NAME_KEY] = "   "
        assert state.notebook_name == DEFAULT_NOTEBOOK_NAME


class TestSnapshot:
    """Lưu notebook ra JSON rồi dựng lại, như khi người dùng tải lại trang."""

    @staticmethod
    def _filled() -> NotebookState:
        from ai_notebook.ui.state import NOTEBOOK_NAME_KEY

        store: dict = {NOTEBOOK_NAME_KEY: "Quy trình nội bộ"}
        state = NotebookState(store)
        first, second = Source("a.pdf", "/a.pdf"), Source("b.pdf", "/b.pdf")
        state.add_source(first)
        state.add_source(second)
        state.record(_exchange("một", second), max_history=5)
        state.record(_exchange("hai", second), max_history=5)
        return state

    def test_round_trip_restores_sources_name_history_and_current_question(self):
        import json

        from ai_notebook.ui.state import NOTEBOOK_NAME_KEY

        snapshot = self._filled().snapshot()
        assert json.loads(json.dumps(snapshot)) == snapshot  # chỉ chứa dữ liệu JSON

        store: dict = {}
        restored = NotebookState(store)
        restored.restore(snapshot, allowed=lambda path: True)
        assert [source.path for source in restored.sources] == ["/a.pdf", "/b.pdf"]
        assert restored.active_source.path == "/b.pdf"
        assert store[NOTEBOOK_NAME_KEY] == "Quy trình nội bộ"
        assert restored.history == ["hai", "một"]
        assert restored.take_pending() == "hai"  # câu đang xem được hỏi lại
        assert store[QUERY_INPUT_KEY] == "hai"

    def test_default_name_and_other_documents_question_are_not_saved(self):
        state = NotebookState({})
        first, second = Source("a.pdf", "/a.pdf"), Source("b.pdf", "/b.pdf")
        state.add_source(first)
        state.record(_exchange("một", first), max_history=5)
        state.add_source(second)
        snapshot = state.snapshot()
        assert snapshot["name"] == ""
        assert snapshot["current"] is None  # câu trả lời thuộc tài liệu khác

    def test_only_allowed_documents_come_back(self):
        snapshot = self._filled().snapshot()
        restored = NotebookState({})
        restored.restore(snapshot, allowed=lambda path: path == "/a.pdf")
        assert [source.path for source in restored.sources] == ["/a.pdf"]
        assert restored.active_source.path == "/a.pdf"  # tài liệu đang đọc đã bị loại

    @pytest.mark.parametrize(
        "data",
        [
            {},
            {"version": 99, "sources": [{"name": "a.pdf", "path": "/a.pdf"}]},
            {"version": 1, "sources": "không phải danh sách"},
            {"version": 1, "sources": [None, 3, {"name": 1, "path": "/a.pdf"}, {"name": "x"}]},
        ],
    )
    def test_malformed_snapshots_leave_an_empty_notebook(self, data):
        restored = NotebookState({})
        restored.restore(data, allowed=lambda path: True)
        assert restored.sources == [] and restored.history == [] and restored.take_pending() is None

    def test_restored_fields_are_type_checked_and_bounded(self):
        from ai_notebook.ui.state import MAX_NAME_LENGTH, MAX_RESTORED_HISTORY, NOTEBOOK_NAME_KEY

        store: dict = {}
        restored = NotebookState(store)
        restored.restore(
            {
                "version": 1,
                "name": "x" * 500,
                "sources": [{"name": "a.pdf", "path": "/a.pdf"}],
                "active": "/không-có.pdf",
                "history": ["một", 2, "  ", *[f"q{i}" for i in range(200)]],
                "current": ["không phải chuỗi"],
            },
            allowed=lambda path: True,
        )
        assert len(store[NOTEBOOK_NAME_KEY]) == MAX_NAME_LENGTH
        assert restored.active_source.path == "/a.pdf"
        assert restored.history[0] == "một" and len(restored.history) == MAX_RESTORED_HISTORY
        assert restored.take_pending() is None

    def test_saved_marker(self):
        state = NotebookState({})
        assert state.is_saved(None)
        snapshot = self._filled().snapshot()
        state.mark_saved(snapshot)
        assert state.is_saved(snapshot) and not state.is_saved(None)


# --------------------------------------------------------------------------- #
# Kết quả tìm theo nội dung
# --------------------------------------------------------------------------- #


class TestSearchResults:
    def test_highlight_wraps_the_spans_and_escapes_the_rest(self):
        markup = components.highlight_html("a < b & search", ((8, 14),))
        assert markup == "a &lt; b &amp; <mark>search</mark>"

    def test_highlight_joins_neighbouring_words(self):
        text = "gọi đệ quy, rồi quy đổi"
        spans = ((4, 6), (7, 10), (16, 19))
        assert components.highlight_html(text, spans) == "gọi <mark>đệ quy</mark>, rồi <mark>quy</mark> đổi"

    def test_highlight_does_not_join_across_punctuation(self):
        assert components.highlight_html("left, right", ((0, 4), (6, 11))) == "<mark>left</mark>, <mark>right</mark>"

    @pytest.mark.parametrize("spans", [((5, 99),), ((-2, 3),), ((4, 4),), ((6, 2),)])
    def test_highlight_ignores_spans_outside_the_text(self, spans):
        assert components.highlight_html("plain text", spans) == "plain text"

    def test_highlight_ignores_overlapping_spans(self):
        assert components.highlight_html("abcdef", ((0, 4), (2, 6))) == "<mark>abcd</mark>ef"

    def test_hits_are_grouped_by_section_in_rank_order(self):
        hits = [
            SearchHit("first", page=2, section="B"),
            SearchHit("second", page=1, section="A"),
            SearchHit("third", page=3, section="B"),
        ]
        groups = components.group_hits(hits)
        assert [(section, [hit.text for hit in group]) for section, group in groups] == [
            ("B", ["first", "third"]),
            ("A", ["second"]),
        ]

    def test_hit_card_shows_section_pages_and_highlights(self):
        hits = [SearchHit("Mảng phải được sắp xếp.", page=1, section="2. Điều kiện", spans=((0, 4),))]
        markup = components.hit_group_html("2. Điều kiện", hits)
        assert 'aria-level="2">2. Điều kiện</div>' in markup
        assert '<span class="nb-hit-page">Trang 1</span><mark>Mảng</mark> phải được sắp xếp.' in markup
        assert "\n" not in markup  # HTML cho st.markdown phải nằm trên một dòng

    def test_hit_card_before_the_first_heading_gets_a_plain_title(self):
        markup = components.hit_group_html("", [SearchHit("Tên tài liệu", page=1)])
        assert "Phần mở đầu tài liệu" in markup

    def test_hit_card_escapes_document_text(self):
        hits = [SearchHit("<script>alert(1)</script>", page=1, section="<b>x</b>", spans=((1, 7),))]
        markup = components.hit_group_html("<b>x</b>", hits)
        assert "<script>" not in markup and "<b>" not in markup
        assert "&lt;<mark>script</mark>&gt;" in markup


# --------------------------------------------------------------------------- #
# Tải tệp lên
# --------------------------------------------------------------------------- #


class _Upload:
    def __init__(self, name: str, data: bytes = b"%PDF-1.4") -> None:
        self.name, self._data = name, data

    def getvalue(self) -> bytes:
        return self._data


class _Storage:
    """Kho giả: "hong.pdf" là tệp không hợp lệ, "day.pdf" là ổ đĩa đầy."""

    def save_upload(self, filename: str, data: bytes):
        if filename == "hong.pdf":
            raise UploadError("“hong.pdf” không phải tệp PDF hợp lệ.")
        if filename == "day.pdf":
            raise OSError("disk full")
        return PROJECT_ROOT / "runtime" / filename


class TestUploads:
    def test_valid_files_are_added_at_once_and_the_box_is_emptied(self):
        state = NotebookState({})
        uploader_key = state.uploader_key
        uploads.add_uploads(state, _Storage(), [_Upload("a.pdf"), _Upload("b.pdf")])
        assert [source.name for source in state.sources] == ["a.pdf", "b.pdf"]
        assert state.active_source.name == "b.pdf"
        assert [(flash.level, flash.text) for flash in state.take_flashes()] == [
            ("success", "Đã thêm 2 tài liệu vào notebook.")
        ]
        assert state.uploader_key != uploader_key

    def test_bad_files_are_reported_and_the_rest_still_added(self):
        state = NotebookState({})
        uploads.add_uploads(state, _Storage(), [_Upload("hong.pdf"), _Upload("day.pdf"), _Upload("c.pdf")])
        assert [source.name for source in state.sources] == ["c.pdf"]
        assert [(flash.level, flash.text) for flash in state.take_flashes()] == [
            ("error", "“hong.pdf” không phải tệp PDF hợp lệ."),
            ("error", "Không lưu được “day.pdf”. Hãy thử lại."),
            ("success", "Đã thêm 1 tài liệu vào notebook."),
        ]

    def test_nothing_uploaded_says_nothing(self):
        state = NotebookState({})
        uploads.add_uploads(state, _Storage(), [])
        assert state.sources == [] and state.take_flashes() == []
