"""``Answer.to_debug_dict``: khung thông tin kỹ thuật không để lộ đường dẫn trên máy chủ."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from pathlib import Path

from ai_notebook.models import (
    Answer,
    AnswerKind,
    Figure,
    ImageBlock,
    SectionContent,
    SectionRange,
    TextBlock,
)


def _strings(value: object) -> Iterator[str]:
    """Mọi chuỗi nằm trong một cấu trúc dict/list/tuple lồng nhau."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def _assert_no_server_path(data: dict, root: Path) -> None:
    json.dumps(data)  # vẫn phải chuyển được sang JSON
    for text in _strings(data):
        assert str(root) not in text and root.name not in text
        assert not Path(text).is_absolute()
        assert "/" not in text and "\\" not in text and os.sep not in text


def test_section_images_are_listed_by_file_name(tmp_path):
    image = tmp_path / "runtime" / "session" / "images" / "code_01_p1.png"
    section = SectionContent(
        title="4. Giả mã",
        range=SectionRange(title="4. Giả mã", section_id="4", start_page=0, start_y=120.0, end_page=0, end_y=400.0),
        blocks=(
            TextBlock("Thân bài của mục.", 1),
            ImageBlock(image_path=str(image), page=1, role="code", width_pt=451.0, alt_text="left = 0"),
        ),
        copy_text="Thân bài của mục.",
    )
    answer = Answer(kind=AnswerKind.SECTION, query="4. Giả mã", section=section)

    data = answer.to_debug_dict()

    text_block, image_block = data["section"]["blocks"]
    assert "image_path" not in text_block
    assert image_block["image_path"] == "code_01_p1.png"
    _assert_no_server_path(data, tmp_path)
    # Chỉ bản để xem bị rút gọn: giao diện vẫn cần đường dẫn thật để hiện ảnh.
    assert answer.section.blocks[1].image_path == str(image)


def test_figure_is_listed_by_file_name(tmp_path):
    image = tmp_path / "runtime" / "session" / "images" / "figure_2_p3.png"
    figure = Figure(number=2, page=3, caption="Hình 2: Sơ đồ khối", image_path=str(image), width_pt=320.0)
    answer = Answer(kind=AnswerKind.FIGURE, query="Hình 2", figure=figure)

    data = answer.to_debug_dict()

    assert data["figure"]["image_path"] == "figure_2_p3.png"
    _assert_no_server_path(data, tmp_path)
    assert answer.figure.image_path == str(image)


def test_answer_without_images_keeps_only_the_filled_fields():
    answer = Answer(kind=AnswerKind.MESSAGE, query="Hình 9", message="Tài liệu không có hình nào.")
    assert answer.to_debug_dict() == {"kind": "message", "query": "Hình 9", "message": "Tài liệu không có hình nào."}
