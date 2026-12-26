"""Tải mô hình tìm theo nghĩa từ dòng lệnh, thay cho nút trong ứng dụng.

    python -m ai_notebook.semantic

Dùng khi chuẩn bị sẵn máy chủ hay ảnh Docker. Tệp được đặt đúng chỗ ứng dụng sẽ tìm
(``AI_NOTEBOOK_MODEL_DIR``); đã có đủ thì lệnh kết thúc ngay.
"""

from __future__ import annotations

import sys

from ..config import get_settings
from .encoder import packages_installed
from .engine import shared_engine
from .model import ModelError, download_model


def main() -> int:
    engine = shared_engine(get_settings())
    if engine is None:
        print("Tìm theo nghĩa đang bị tắt (AI_NOTEBOOK_SEMANTIC).")
        return 1

    shown = -1

    def report(done: int, total: int) -> None:
        nonlocal shown
        percent = 100 * done // total
        if percent // 5 != shown:
            shown = percent // 5
            print(f"  {done / 1e6:6.1f} / {total / 1e6:.1f} MB")

    print(f"Tải mô hình vào {engine.directory}")
    try:
        download_model(engine.directory, report, base_url=engine.base_url)
    except ModelError as error:
        print(error)
        return 1
    print("Đã có đủ mô hình, đúng mã kiểm tra.")
    if not packages_installed():
        print("Còn thiếu thư viện: pip install -r requirements-semantic.txt")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
