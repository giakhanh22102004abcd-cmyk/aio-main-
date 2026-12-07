"""Việt hoá phần chữ tiếng Anh còn sót lại của Streamlit (ô tải tệp, lời nhắc "Enter").

Streamlit 1.35 không có tuỳ chọn ngôn ngữ cho ô tải tệp. ``i18n.js`` thay chữ
ngay trong trang; tệp này đưa nó vào trang qua ``st.components.v1.html``. Iframe
của thành phần đó cùng nguồn với trang, nên mã trong iframe tạo được một thẻ
``<script>`` trong trang chính — đoạn mã chạy ở đó suốt phiên, kể cả khi
Streamlit vẽ lại.

Đây là phần phụ thuộc vào cấu trúc bên trong của Streamlit (``data-testid`` và
chữ tiếng Anh gốc). ``scripts/ui_check.mjs`` kiểm tra nó trên trình duyệt thật,
để một bản Streamlit mới đổi cấu trúc thì CI báo ngay.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from streamlit.components.v1 import html

from ..config import Settings

#: Có trong mã HTML của iframe; ``styles.css`` dựa vào nó để iframe không chiếm chỗ.
LOADER_MARKER = "nb-i18n-loader"
SCRIPT_ID = "nb-i18n"
_SCRIPT = Path(__file__).with_name("i18n.js")


def labels(max_upload_mb: int) -> dict[str, str]:
    """Chữ tiếng Việt thay cho chữ gốc của Streamlit."""
    return {
        "title": "Kéo thả tệp PDF vào đây",
        "limit": f"Tối đa {max_upload_mb} MB mỗi tệp",
        # Streamlit mới bỏ dòng giới hạn dung lượng: ghi giới hạn ngay trong dòng chính.
        "titleWithLimit": f"Kéo thả tệp PDF vào đây · tối đa {max_upload_mb} MB mỗi tệp",
        "browse": "Chọn tệp",
        "add": "Thêm tệp",
        "help": "Giải thích: {label}",
        "tooLarge": f"Tệp lớn hơn giới hạn {max_upload_mb} MB.",
        "wrongType": "Chỉ nhận tệp PDF.",
        "tooSmall": "Tệp rỗng.",
        "oneFile": "Mỗi lần chỉ chọn một tệp.",
        "failed": "Tải lên không thành công. Hãy thử lại.",
        "remove": "Bỏ tệp {name}",
        "page": "Trang {page}/{pages}",
        "enter": "Nhấn Enter để tìm",
    }


@lru_cache(maxsize=4)
def loader_html(max_upload_mb: int) -> str:
    """HTML của iframe: đặt nhãn vào trang chính và nạp ``i18n.js`` vào đó (một lần)."""
    payload = json.dumps(
        {"id": SCRIPT_ID, "labels": labels(max_upload_mb), "code": _SCRIPT.read_text(encoding="utf-8")},
        ensure_ascii=True,
    ).replace("</", "<\\/")  # không để chuỗi nào đóng thẻ <script> sớm
    return (
        f'<script data-nb="{LOADER_MARKER}">(function () {{\n'
        f"  const data = {payload};\n"
        "  let host;\n"
        "  try { host = window.parent; host.document.body; } catch (error) { return; }\n"
        "  host.__nbLabels = data.labels;\n"
        "  if (host.document.getElementById(data.id)) {\n"
        "    if (host.__nbTranslate) host.__nbTranslate();\n"
        "    return;\n"
        "  }\n"
        "  const script = host.document.createElement('script');\n"
        "  script.id = data.id;\n"
        "  script.textContent = data.code;\n"
        "  host.document.head.appendChild(script);\n"
        "})();</script>"
    )


def inject(settings: Settings) -> None:
    html(loader_html(settings.max_upload_mb), height=0)
