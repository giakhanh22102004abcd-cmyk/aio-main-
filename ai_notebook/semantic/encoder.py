"""Đổi câu thành vectơ bằng mô hình E5 chạy trên bộ xử lý của máy.

Hai thư viện ``onnxruntime`` và ``tokenizers`` chỉ được nạp khi thật sự tạo bộ mã
hoá, nên phần còn lại của ứng dụng không cần chúng.
"""

from __future__ import annotations

import importlib.util
import os
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

import numpy as np

#: Mô hình đọc tối đa ngần này mảnh từ; phần sau bị bỏ (đoạn dài còn được so từng câu).
MAX_TOKENS = 512
#: Số câu mã hoá cùng lúc.
BATCH_SIZE = 16
#: Không chiếm hết máy khi dựng vectơ ở luồng nền.
MAX_THREADS = 4

#: E5 được huấn luyện với hai tiền tố này; thiếu chúng kết quả kém đi rõ rệt.
QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "

REQUIRED_PACKAGES = ("onnxruntime", "tokenizers")

#: Hàm nhận ``(số câu đã xong, tổng số câu)``.
Report = Callable[[int, int], None]


class Encoder(Protocol):
    """Thứ mà phần còn lại của tầng này cần: câu vào, vectơ dài 1 ra."""

    def encode_query(self, text: str) -> np.ndarray: ...

    def encode_passages(self, texts: Sequence[str], report: Report | None = None) -> np.ndarray: ...


def packages_installed() -> bool:
    return all(importlib.util.find_spec(name) is not None for name in REQUIRED_PACKAGES)


class E5Encoder:
    """multilingual-e5-small, bản ONNX 8 bit."""

    def __init__(self, directory: Path) -> None:
        import onnxruntime
        from tokenizers import Tokenizer

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = min(max((os.cpu_count() or 1) - 1, 1), MAX_THREADS)
        options.log_severity_level = 3
        self._session = onnxruntime.InferenceSession(
            str(directory / "model_quantized.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self._inputs = {node.name for node in self._session.get_inputs()}
        self._tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self._tokenizer.enable_truncation(MAX_TOKENS)
        self._tokenizer.enable_padding(pad_id=1, pad_token="<pad>")

    def encode_query(self, text: str) -> np.ndarray:
        return self._encode([QUERY_PREFIX + text])[0]

    def encode_passages(self, texts: Sequence[str], report: Report | None = None) -> np.ndarray:
        """Mỗi hàng là vectơ của một câu, theo đúng thứ tự của ``texts``."""
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        # Câu dài ngắn gần nhau đi chung một lượt: ít ô đệm thừa, nhanh hơn hẳn.
        order = sorted(range(len(texts)), key=lambda index: len(texts[index]))
        rows: list[np.ndarray | None] = [None] * len(texts)
        for start in range(0, len(order), BATCH_SIZE):
            batch = order[start : start + BATCH_SIZE]
            for index, vector in zip(batch, self._encode([PASSAGE_PREFIX + texts[i] for i in batch]), strict=True):
                rows[index] = vector
            if report:
                report(start + len(batch), len(order))
        return np.stack(rows)  # type: ignore[arg-type]

    def _encode(self, texts: list[str]) -> np.ndarray:
        encoded = self._tokenizer.encode_batch(texts)
        mask = np.array([item.attention_mask for item in encoded], dtype=np.int64)
        feed = {"input_ids": np.array([item.ids for item in encoded], dtype=np.int64), "attention_mask": mask}
        if "token_type_ids" in self._inputs:
            feed["token_type_ids"] = np.zeros_like(mask)
        hidden = self._session.run(None, feed)[0]
        # Vectơ của câu = trung bình vectơ các mảnh từ (không tính ô đệm), đưa về độ dài 1.
        mean = (hidden * mask[..., None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
        return (mean / np.linalg.norm(mean, axis=1, keepdims=True)).astype(np.float32)
