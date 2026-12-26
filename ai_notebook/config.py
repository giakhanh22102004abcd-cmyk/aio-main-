"""Cấu hình trung tâm của ứng dụng.

Mọi hằng số có thể tinh chỉnh nằm ở đây, không rải rác trong mã. Một số giá trị
có thể ghi đè bằng biến môi trường (tiền tố ``AI_NOTEBOOK_``) để chạy thử hoặc
triển khai mà không phải sửa mã.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

_TRUE_VALUES = {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Toàn bộ thiết lập của ứng dụng (bất biến trong một lần chạy)."""

    app_name: str = "Khánh AI Notebook"
    tagline: str = "Hỏi bằng lời của bạn, nhận lại đúng nguyên văn kèm số trang."

    #: Thư mục dữ liệu tạm: PDF đã tải lên và ảnh đã cắt. Có thể xoá bất cứ lúc nào.
    runtime_dir: Path = PROJECT_ROOT / "runtime"
    #: Tài liệu mẫu: bài giảng (nút "Bài giảng tìm kiếm nhị phân", dùng cả trong kiểm thử)…
    sample_pdf: Path = PROJECT_ROOT / "samples" / "binary-search-algorithm.pdf"
    #: …và sổ tay nhân viên của một công ty hư cấu — tình huống dùng trong doanh nghiệp.
    handbook_pdf: Path = PROJECT_ROOT / "samples" / "so-tay-nhan-vien-mau.pdf"

    #: Hệ số phóng khi cắt ảnh từ PDF (2.0 = 144 dpi, nét trên màn hình HiDPI).
    pdf_zoom: float = 2.0
    #: Số pixel CSS hiển thị cho mỗi point PDF, để chữ trong ảnh cùng cỡ với chữ thường.
    image_display_scale: float = 1.4
    #: Nối các dòng bị ngắt mềm thành đoạn văn hoàn chỉnh.
    reflow_paragraphs: bool = True
    #: Hiện khung "văn bản trích xuất" bên dưới câu trả lời để sao chép.
    show_copy_text: bool = False
    #: Cho bật khung dữ liệu thô của câu trả lời (dành cho người phát triển). Tắt thì
    #: người dùng không thấy nút này: trang chỉ chứa những gì cần để dùng.
    developer_mode: bool = False
    #: Cho dùng tìm theo nghĩa (vẫn cần cài requirements-semantic.txt và tải mô hình một lần).
    semantic: bool = True
    #: Nơi đặt mô hình tìm theo nghĩa. Xoá được bất cứ lúc nào; muốn dùng lại thì tải lại.
    model_dir: Path = PROJECT_ROOT / "runtime" / "models"
    #: Tải mô hình từ địa chỉ khác (máy chủ nội bộ chứa đúng các tệp đó); để trống thì tải từ Hugging Face.
    model_url: str = ""
    #: Hỏi khi tài liệu chưa được đọc xong theo nghĩa: chờ tối đa ngần này giây rồi so theo chữ.
    semantic_wait_seconds: float = 6.0
    #: Số gợi ý câu hỏi hiển thị bên dưới ô nhập.
    max_suggestions: int = 4
    #: Số câu hỏi gần đây được giữ trong lịch sử của một phiên.
    max_history: int = 8

    #: Kích thước tối đa của một tệp tải lên (MB). Giữ khớp với
    #: ``server.maxUploadSize`` trong ``.streamlit/config.toml``.
    max_upload_mb: int = 50
    #: Dữ liệu của phiên không còn hoạt động quá số giờ này sẽ bị dọn.
    session_ttl_hours: float = 24.0

    @property
    def sample_pdfs(self) -> tuple[Path, ...]:
        """Các tài liệu mẫu có thật trên đĩa (ứng dụng vẫn chạy khi thiếu tệp nào đó)."""
        return tuple(path for path in (self.handbook_pdf, self.sample_pdf) if path.is_file())

    @property
    def sessions_dir(self) -> Path:
        """Mỗi phiên trình duyệt có một thư mục riêng, không lẫn tệp của nhau."""
        return self.runtime_dir / "sessions"


def _env_flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    return default if raw is None else raw.strip().lower() in _TRUE_VALUES


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ[name])
    except (KeyError, ValueError):
        return default


def _env_path(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    return Path(raw).expanduser().resolve() if raw else default


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Trả về thiết lập hiện hành (đọc biến môi trường đúng một lần)."""
    defaults = Settings()
    runtime_dir = _env_path("AI_NOTEBOOK_RUNTIME_DIR", defaults.runtime_dir)
    return Settings(
        runtime_dir=runtime_dir,
        model_dir=_env_path("AI_NOTEBOOK_MODEL_DIR", runtime_dir / "models"),
        model_url=os.environ.get("AI_NOTEBOOK_MODEL_URL", defaults.model_url),
        semantic=_env_flag("AI_NOTEBOOK_SEMANTIC", defaults.semantic),
        pdf_zoom=_env_float("AI_NOTEBOOK_PDF_ZOOM", defaults.pdf_zoom),
        reflow_paragraphs=_env_flag("AI_NOTEBOOK_REFLOW", defaults.reflow_paragraphs),
        show_copy_text=_env_flag("AI_NOTEBOOK_SHOW_COPY_TEXT", defaults.show_copy_text),
        developer_mode=_env_flag("AI_NOTEBOOK_DEV", defaults.developer_mode),
    )
