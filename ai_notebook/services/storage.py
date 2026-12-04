"""Lưu trữ tệp của một phiên làm việc: PDF tải lên và ảnh đã cắt.

Mỗi phiên trình duyệt có thư mục riêng trong ``runtime/sessions/<id>/`` nên
người dùng này không thấy, không ghi đè và không xoá được tệp của người khác.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import re
import shutil
import time
import unicodedata
from pathlib import Path

from ..config import Settings
from ..pdf.text import normalize

PDF_MAGIC = b"%PDF-"
#: Chữ ký ``%PDF-`` phải nằm trong 1024 byte đầu (theo cách các trình đọc PDF kiểm tra).
MAGIC_WINDOW = 1024
MAX_STEM_LENGTH = 80
MAX_SLUG_LENGTH = 40

_SESSION_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
_UNSAFE_CHARS = re.compile(r"[^\w.\- ()]+")


class UploadError(ValueError):
    """Tệp tải lên không hợp lệ; thông điệp hiển thị được cho người dùng."""


class NotebookStorage:
    """Thư mục dữ liệu của một phiên."""

    def __init__(self, settings: Settings, session_id: str) -> None:
        if not _SESSION_ID.fullmatch(session_id):
            raise ValueError("Mã phiên không hợp lệ.")
        self._settings = settings
        self.root = settings.sessions_dir / session_id

    @property
    def uploads_dir(self) -> Path:
        return self.root / "uploads"

    @property
    def rendered_dir(self) -> Path:
        return self.root / "rendered"

    # ------------------------------------------------------------ tải lên --

    def save_upload(self, filename: str, data: bytes) -> Path:
        """Kiểm tra và lưu một tệp PDF; trả về đường dẫn đã lưu.

        Tải lại tệp cùng tên sẽ thay thế bản cũ — đó là bản cập nhật của cùng
        một tài liệu.
        """
        display_name = Path(str(filename).replace("\\", "/")).name or "tệp"
        if not data:
            raise UploadError(f"“{display_name}” là tệp rỗng.")
        limit = self._settings.max_upload_mb * 1024 * 1024
        if len(data) > limit:
            raise UploadError(f"“{display_name}” lớn hơn giới hạn {self._settings.max_upload_mb} MB.")
        if PDF_MAGIC not in data[:MAGIC_WINDOW]:
            raise UploadError(f"“{display_name}” không phải là tệp PDF hợp lệ.")

        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        target = self.uploads_dir / safe_pdf_name(filename)
        target.write_bytes(data)
        self.touch()
        return target

    # ----------------------------------------------------------- ảnh cắt --

    def render_dir(self, pdf_path: str | Path, query: str) -> Path:
        """Thư mục ảnh của một câu hỏi trên một tài liệu.

        Cùng tài liệu và cùng câu hỏi luôn cho cùng thư mục, nên hỏi lại chỉ ghi
        đè ảnh cũ chứ không làm đầy ổ đĩa.
        """
        pdf_path = Path(pdf_path)
        document = _slug(pdf_path.stem) + "-" + _digest(str(pdf_path.resolve()))
        question = _slug(query) + "-" + _digest(" ".join(str(query).split()).casefold())
        return self.rendered_dir / document / question

    # ----------------------------------------------------------- dọn dẹp --

    def touch(self) -> None:
        """Đánh dấu phiên còn hoạt động (để không bị dọn nhầm)."""
        self.root.mkdir(parents=True, exist_ok=True)
        with contextlib.suppress(OSError):  # một số hệ tệp không cho đổi thời gian của thư mục
            os.utime(self.root, None)

    def clear(self) -> None:
        """Xoá mọi tệp của phiên này."""
        shutil.rmtree(self.root, ignore_errors=True)

    @staticmethod
    def purge_stale(settings: Settings) -> int:
        """Xoá thư mục của các phiên đã hết hạn; trả về số thư mục đã xoá."""
        sessions = settings.sessions_dir
        if not sessions.is_dir():
            return 0
        deadline = time.time() - settings.session_ttl_hours * 3600
        removed = 0
        for entry in sessions.iterdir():
            try:
                expired = entry.is_dir() and entry.stat().st_mtime < deadline
            except OSError:
                continue
            if expired:
                shutil.rmtree(entry, ignore_errors=True)
                removed += 1
        return removed


def safe_pdf_name(filename: str) -> str:
    """Tên tệp an toàn để ghi xuống đĩa: bỏ đường dẫn, ký tự lạ; luôn có đuôi ``.pdf``.

    >>> safe_pdf_name("../../etc/passwd")
    'passwd.pdf'
    >>> safe_pdf_name("Bài giảng RAG (v2).PDF")
    'Bài giảng RAG (v2).pdf'
    """
    name = Path(str(filename or "").replace("\\", "/")).name
    name = unicodedata.normalize("NFC", name)
    stem = name[:-4] if name.lower().endswith(".pdf") else name
    stem = _UNSAFE_CHARS.sub("_", stem)
    stem = " ".join(stem.split()).strip(". ")[:MAX_STEM_LENGTH].strip(". ")
    return f"{stem or 'tai-lieu'}.pdf"


def _slug(text: str) -> str:
    return normalize(text).replace(" ", "-")[:MAX_SLUG_LENGTH].strip("-") or "x"


def _digest(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
