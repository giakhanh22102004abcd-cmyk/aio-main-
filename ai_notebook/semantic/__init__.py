"""Tìm theo nghĩa — phần tuỳ chọn, chạy ngay trên máy, không gửi tài liệu đi đâu.

BM25 (``pdf.search``) chỉ tìm được đoạn dùng đúng chữ của câu hỏi. Tầng này thêm
một mô hình nhỏ (multilingual-e5-small, 118 MB) đổi mỗi câu thành một vectơ, sao
cho hai câu gần nghĩa có vectơ gần nhau: "mất laptop thì làm gì" gặp được "nghi mất
thiết bị: báo bộ phận Công nghệ thông tin". Điểm của hai cách được trộn lại
(``hybrid``), vì mỗi cách đúng ở chỗ cách kia sai.

    model     tải và kiểm tra tệp mô hình
    encoder   câu → vectơ (onnxruntime + tokenizers)
    vectors   vectơ của mọi đoạn trong một tài liệu
    hybrid    trộn điểm chữ và điểm nghĩa, xếp hạng, đo độ chắc
    engine    nạp mô hình một lần cho cả tiến trình, dựng vectơ ở luồng nền

Thiếu thư viện hay chưa tải mô hình thì ứng dụng chạy y như trước, chỉ so theo chữ.
"""

from .engine import EngineState, SemanticEngine, shared_engine
from .model import MODEL_BYTES, ModelError, download_model

__all__ = [
    "MODEL_BYTES",
    "EngineState",
    "ModelError",
    "SemanticEngine",
    "download_model",
    "shared_engine",
]
