"""Vùng đọc: ô tìm, gợi ý và câu trả lời.

Câu trả lời mới luôn thay câu trả lời cũ và bắt đầu từ đầu trang — một mục có
thể dài vài trang, và người đọc cần thấy phần mở đầu của nó trước. (Kiểu hội
thoại cuộn dần xuống dưới sẽ đưa người đọc tới *cuối* mục.) Các câu hỏi trước
đó vẫn mở lại được từ "Đã xem gần đây" ở thanh bên, và cuối mỗi mục có nút sang
mục trước/mục tiếp theo để đọc liền một mạch.
"""

from __future__ import annotations

import streamlit as st

from ..config import Settings
from ..models import DocumentOutline, SectionContent
from ..services import Meaning, NotebookService, NotebookStorage
from ..services.query import NO_TEXT_LAYER
from . import components, uploads
from .compat import stretch
from .data import load_outline
from .state import QUERY_INPUT_KEY, Exchange, NotebookState, Source

SUBMIT_LABEL = "Tìm"

STEPS = (
    ("Tải tài liệu lên", "Thả tệp PDF vào ô phía trên. Tệp được thêm ngay, không cần bấm thêm nút nào."),
    (
        "Hỏi theo cách bạn muốn",
        "Tên mục (“3. Nghỉ phép năm”), vài từ khoá (“hoàn ứng”) hoặc một câu hỏi (“cưới vợ được nghỉ mấy ngày”).",
    ),
    ("Đọc đúng như bản gốc", "Văn bản, hình và khung mã hiện theo đúng thứ tự trong PDF, kèm tệp và số trang."),
)

#: Ứng dụng giải quyết việc gì — nói thẳng trên màn hình chào, không bắt người dùng đoán.
PURPOSE = (
    (
        "Bài toán",
        "Tìm một quy định trong sổ tay, quy trình hay tài liệu kỹ thuật dài mất nhiều thời gian; "
        "trả lời theo trí nhớ thì dễ sai.",
    ),
    (
        "Đầu vào",
        "Tệp PDF xuất từ Word hay phần mềm soạn thảo (bôi đen chọn được chữ), "
        "và một câu hỏi: tên mục, “Mục lục”, “Hình 2”, vài từ khoá hoặc hỏi như khi nói chuyện "
        "(“được nghỉ phép bao nhiêu ngày”).",
    ),
    (
        "Đầu ra",
        "Nguyên văn phần đó trong PDF, đúng thứ tự, kèm nguồn: tệp, trang, mục. "
        "Ứng dụng không tự viết thêm; đoạn tìm được ở quá xa câu hỏi thì nói rõ là không chắc.",
    ),
    (
        "Dùng vào",
        "Tra cứu quy định nội bộ, hướng dẫn nhân viên mới, đọc nhanh tài liệu kỹ thuật và bài giảng. "
        "Tài liệu được xử lý ngay trên máy chủ chạy ứng dụng, không gửi cho dịch vụ bên ngoài.",
    ),
)
#: Dòng cuối của ``PURPOSE``, tuỳ tìm theo nghĩa đã bật hay chưa.
LIMITS_WORDS_ONLY = (
    "Đang chỉ so theo chữ, chưa hiểu nghĩa câu hỏi: câu hỏi nên có chữ như trong tài liệu "
    "(“làm việc từ xa”, không phải “làm ở nhà”). Khi tài liệu không có câu trả lời, ứng dụng vẫn có thể "
    "đưa ra vài đoạn gần giống. Chưa đọc được ảnh chụp hay bản scan. Mỗi lần hỏi trên một tài liệu."
)
LIMITS_BY_MEANING = (
    "Ứng dụng đưa ra đoạn cần đọc, không tóm tắt hay suy luận. Tài liệu không có câu trả lời thì không "
    "phải lúc nào ứng dụng cũng nhận ra. Chưa đọc được ảnh chụp hay bản scan. Mỗi lần hỏi trên một tài liệu."
)

#: Các cách hỏi, hiện ngay dưới ô tìm khi chưa có câu trả lời. Ví dụ về tên mục và
#: số hình được thay bằng tên mục, số hình có thật trong tài liệu đang mở (xem ``_tips``).
TIPS = (
    ("4. Giả mã", "mở đúng mục đó"),
    ("Mục lục", "xem dàn ý của tài liệu"),
    ("Hình 2", "xem hình cùng chú thích"),
    ("vài từ khoá", "tìm các đoạn có những từ đó, có dấu hay không đều được"),
    ("một câu hỏi", "đưa ra đoạn trả lời gần nhất, kèm trang để đối chiếu"),
    ("tìm: từ khoá", "luôn tìm theo nội dung, kể cả khi trùng tên một mục"),
)


def render(
    state: NotebookState,
    service: NotebookService,
    storage: NotebookStorage,
    settings: Settings,
) -> None:
    _flashes(state)
    source = state.active_source
    if source is None:
        _empty_state(state, service, storage, settings)
        return

    outline, error = load_outline(service, source.path)
    _header(source, outline)
    if outline is None:
        components.render_html(components.note_html(error))
        return
    if not outline.has_text_layer:
        components.render_html(components.note_html(NO_TEXT_LAYER))
        return

    query = _query_form(state)
    if query is not None:
        with st.spinner("Đang đọc tài liệu…"):
            answer = service.answer(source.path, query, storage.render_dir(source.path, query))
        storage.touch()
        state.record(Exchange(query=answer.query or query, answer=answer, source=source), settings.max_history)

    current = state.current
    if current is None or current.source.path != source.path:
        _start_panel(state, outline, settings)
        return
    components.render_exchange(
        current,
        settings,
        on_suggestion=state.ask,
        offer=_offer(state, service, current),
        show_debug=settings.developer_mode and state.show_debug,
    )
    if current.answer.section is not None:
        _pager(state, outline, current.answer.section)


# --------------------------------------------------------------------------- #
# Các phần của trang
# --------------------------------------------------------------------------- #


def _flashes(state: NotebookState) -> None:
    """Thông báo của thao tác vừa xong (thêm tệp, xoá notebook), ở đầu vùng đọc cho dễ thấy."""
    for flash in state.take_flashes():
        show = {"success": st.success, "error": st.error}.get(flash.level, st.info)
        show(components.plain_label(flash.text))


def _offer(state: NotebookState, service: NotebookService, current: Exchange) -> components.Offer | None:
    """Cách có kết quả tốt hơn cho một câu hỏi vừa được trả lời theo chữ: bật mô hình, hoặc hỏi lại."""
    answer = current.answer
    if not answer.is_question or answer.by_meaning:
        return None
    status = service.meaning_status(current.source.path)
    if status.state is Meaning.OFF:
        label = f"Bật tìm theo nghĩa (tải {status.megabytes} MB, một lần)"
        return components.Offer(label, service.turn_on_meaning)
    if status.state is Meaning.ON:
        return components.Offer("Tìm lại theo nghĩa", state.ask, (current.query,))
    return None


def _header(source: Source, outline: DocumentOutline | None) -> None:
    details: list[str] = []
    if outline is not None:
        details = components.outline_summary(outline.page_count, len(outline.headings), len(outline.figure_numbers))
    components.render_html(components.doc_header_html(source.name, details))


def _query_form(state: NotebookState) -> str | None:
    """Ô hỏi và nút "Tìm" trên cùng một hàng. Trả về câu hỏi cần trả lời ở lượt vẽ này, hoặc ``None``.

    Câu hỏi đến từ hai đường: người dùng gõ rồi gửi (Enter hoặc nút), hoặc bấm một
    nút gợi ý / dàn ý / lịch sử (khi đó ``state.ask`` đã ghi sẵn câu hỏi chờ xử lý).
    """
    with st.form("nb_query_form", border=False):
        field, action = st.columns([5, 1], gap="small")
        field.text_input(
            "Bạn muốn xem gì trong tài liệu?",
            key=QUERY_INPUT_KEY,
            placeholder="Tên mục, vài từ khoá hoặc một câu hỏi",
        )
        with action:
            submitted = st.form_submit_button(SUBMIT_LABEL, type="primary", **stretch(st.form_submit_button))

    pending = state.take_pending()
    if pending:
        return pending
    if submitted:
        return str(st.session_state.get(QUERY_INPUT_KEY) or "")
    return None


def _start_panel(state: NotebookState, outline: DocumentOutline, settings: Settings) -> None:
    """Trước câu hỏi đầu tiên: gợi ý rút ra từ chính tài liệu và các cách hỏi.

    Người dùng chọn thay vì phải nhớ tên mục (Nielsen: nhận ra thay vì nhớ lại).
    """
    suggestions = outline.suggested_queries(settings.max_suggestions)
    if suggestions:
        components.render_html(components.section_label_html("Gợi ý từ tài liệu này"))
        components.render_chips(suggestions, state.ask, key_prefix="nb_suggest")
    else:
        components.render_html(
            components.note_html(
                "Không nhận diện được tiêu đề đánh số nào trong tài liệu này, nên chưa "
                "xem được theo mục. Hãy gõ vài từ khoá để tìm theo nội dung, hoặc thử “Hình 1”."
            )
        )
    components.render_html(components.section_label_html("Các cách hỏi") + components.tips_html(_tips(outline)))


def _tips(outline: DocumentOutline) -> list[tuple[str, str]]:
    """``TIPS`` với ví dụ lấy từ chính tài liệu đang mở: một tên mục có thật, một số hình có thật."""
    tips = list(TIPS)
    if outline.headings:
        tips[0] = (outline.headings[min(3, len(outline.headings) - 1)].title, tips[0][1])
    else:
        tips.pop(0)
    figure = next((tip for tip in tips if tip[0].startswith("Hình")), None)
    if figure is not None:
        if outline.figure_numbers:
            tips[tips.index(figure)] = (f"Hình {outline.figure_numbers[0]}", figure[1])
        else:
            tips.remove(figure)
    return tips


def _pager(state: NotebookState, outline: DocumentOutline, content: SectionContent) -> None:
    """Nút sang mục trước và mục tiếp theo trong dàn ý, ở cuối một mục."""
    position = components.section_position(outline.headings, content)
    if position is None:
        return
    previous = outline.headings[position - 1] if position > 0 else None
    following = outline.headings[position + 1] if position + 1 < len(outline.headings) else None
    if previous is None and following is None:
        return

    components.render_html(components.marker_html("pager"))
    back, forward = st.columns(2, gap="small")
    if previous is not None:
        back.button(
            components.plain_label(f"Mục trước: {previous.title}"),
            key="nb_prev",
            on_click=state.ask,
            args=(previous.title,),
            **stretch(st.button),
        )
    if following is not None:
        forward.button(
            components.plain_label(f"Mục tiếp: {following.title}"),
            key="nb_next",
            on_click=state.ask,
            args=(following.title,),
            **stretch(st.button),
        )


def _empty_state(
    state: NotebookState,
    service: NotebookService,
    storage: NotebookStorage,
    settings: Settings,
) -> None:
    """Màn hình đầu tiên: nói rõ ứng dụng làm gì, và đặt việc đầu tiên (tải tệp) ngay giữa trang."""
    escape = components.escape
    components.render_html(
        '<div class="nb-hero">'
        f'<div class="nb-title nb-title-large" role="heading" aria-level="1">{escape(settings.app_name)}</div>'
        f'<p class="nb-lead">{escape(settings.tagline)}</p>'
        "</div>"
    )
    uploads.render_uploader(state, storage, label="Tải tài liệu PDF của bạn lên")

    samples = [
        (path, label, key)
        for path, label, key in (
            (settings.handbook_pdf, "Sổ tay nhân viên (công ty hư cấu)", "nb_use_handbook"),
            (settings.sample_pdf, "Bài giảng tìm kiếm nhị phân", "nb_use_sample"),
        )
        if path.is_file()
    ]
    if samples:
        components.render_html(
            '<p class="nb-sample-note">Chưa có sẵn PDF? Thử với một tài liệu mẫu do dự án tự soạn:</p>'
        )
        components.render_html(components.marker_html("chips"))  # hai nút xếp như thẻ, rộng vừa chữ
        slots = st.columns(len(samples), gap="small")
        for index, (slot, (path, label, key)) in enumerate(zip(slots, samples, strict=True)):
            slot.button(
                label,
                key=key,
                type="primary" if index == 0 else "secondary",
                on_click=state.add_source,
                args=(Source(name=path.name, path=str(path)),),
            )

    limits = LIMITS_BY_MEANING if service.meaning_status().state is Meaning.ON else LIMITS_WORDS_ONLY
    facts = [*PURPOSE, ("Chưa làm được", limits)]
    components.render_html(components.section_label_html("Dùng để làm gì") + components.facts_html(facts))

    steps = "".join(
        '<li class="nb-step">'
        f'<div class="nb-step-number" aria-hidden="true">{number}</div>'
        f'<div class="nb-step-title">{escape(title)}</div>'
        f'<div class="nb-step-text">{escape(text)}</div>'
        "</li>"
        for number, (title, text) in enumerate(STEPS, start=1)
    )
    components.render_html(
        components.section_label_html("Cách dùng") + f'<ol class="nb-steps" aria-label="Cách dùng">{steps}</ol>'
    )
