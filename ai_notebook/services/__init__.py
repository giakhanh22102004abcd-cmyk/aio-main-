"""Tầng dịch vụ: nối giao diện với tầng xử lý PDF.

Giao diện chỉ cần hai lớp ở đây — ``NotebookService`` để hỏi, ``NotebookStorage``
để cất tệp — cùng các lỗi chúng báo ra (``PdfError``, ``UploadError``), và không
bao giờ gọi thẳng vào ``ai_notebook.pdf``.
"""

from ..pdf import PdfError
from .query import Meaning, MeaningStatus, NotebookService, parse_intent
from .storage import NotebookStorage, UploadError, safe_pdf_name

__all__ = [
    "Meaning",
    "MeaningStatus",
    "NotebookService",
    "NotebookStorage",
    "PdfError",
    "UploadError",
    "parse_intent",
    "safe_pdf_name",
]
