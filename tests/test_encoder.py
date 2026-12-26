"""Bộ mã hoá E5: gọi đúng mô hình, lấy đúng trung bình, giữ đúng thứ tự.

Hai thư viện được thay bằng bản giả nhỏ, nên các kiểm thử đầu chạy ở mọi máy. Kiểm
thử cuối chạy mô hình thật và tự bỏ qua khi máy chưa cài hoặc chưa tải nó.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from ai_notebook.config import PROJECT_ROOT
from ai_notebook.semantic import encoder as module
from ai_notebook.semantic.encoder import BATCH_SIZE, E5Encoder, packages_installed
from ai_notebook.semantic.model import MODEL_NAME, is_installed


class FakeTokenizer:
    """Mỗi từ là một mảnh, mã là độ dài của từ; câu ngắn được đệm bằng 1 như E5."""

    seen: list[list[str]] = []

    @classmethod
    def from_file(cls, _path: str) -> FakeTokenizer:
        cls.seen = []
        return cls()

    def enable_truncation(self, limit: int) -> None:
        self.limit = limit

    def enable_padding(self, *, pad_id: int, pad_token: str) -> None:
        self.pad = pad_id

    def encode_batch(self, texts: list[str]) -> list[SimpleNamespace]:
        self.seen.append(list(texts))
        rows = [[len(word) for word in text.split()][: self.limit] for text in texts]
        width = max(map(len, rows))
        return [
            SimpleNamespace(
                ids=row + [self.pad] * (width - len(row)),
                attention_mask=[1] * len(row) + [0] * (width - len(row)),
            )
            for row in rows
        ]


class FakeSession:
    """Vectơ của mỗi mảnh là (mã, 1); ô đệm cho giá trị rất lớn để lộ ra nếu bị tính nhầm."""

    def __init__(self, path: str, _options, providers: list[str]) -> None:
        assert Path(path).name == "model_quantized.onnx" and providers == ["CPUExecutionProvider"]

    def get_inputs(self) -> list[SimpleNamespace]:
        return [SimpleNamespace(name=name) for name in ("input_ids", "attention_mask", "token_type_ids")]

    def run(self, _outputs, feed: dict[str, np.ndarray]) -> list[np.ndarray]:
        assert set(feed) == {"input_ids", "attention_mask", "token_type_ids"}
        assert not feed["token_type_ids"].any()
        ids = np.where(feed["attention_mask"] == 1, feed["input_ids"], 1_000_000).astype(np.float32)
        return [np.stack([ids, np.ones_like(ids)], axis=-1)]


@pytest.fixture()
def encoder(monkeypatch, tmp_path) -> E5Encoder:
    onnxruntime = SimpleNamespace(SessionOptions=SimpleNamespace, InferenceSession=FakeSession)
    monkeypatch.setitem(sys.modules, "onnxruntime", onnxruntime)
    monkeypatch.setitem(sys.modules, "tokenizers", SimpleNamespace(Tokenizer=FakeTokenizer))
    return E5Encoder(tmp_path)


def _expected(text: str) -> np.ndarray:
    lengths = [len(word) for word in text.split()]
    vector = np.array([sum(lengths) / len(lengths), 1.0])
    return vector / np.linalg.norm(vector)


def test_query_is_the_mean_of_its_pieces_with_unit_length(encoder):
    vector = encoder.encode_query("nghỉ phép năm")
    assert np.allclose(vector, _expected("query: nghỉ phép năm"))
    assert np.linalg.norm(vector) == pytest.approx(1.0)


def test_passages_keep_their_order_and_ignore_padding(encoder):
    texts = [("dài " * (number % 7 + 1)).strip() for number in range(BATCH_SIZE * 2 + 3)]
    steps: list[tuple[int, int]] = []
    vectors = encoder.encode_passages(texts, lambda *step: steps.append(step))
    assert vectors.shape == (len(texts), 2) and vectors.dtype == np.float32
    for text, vector in zip(texts, vectors, strict=True):
        assert np.allclose(vector, _expected(f"passage: {text}"))
    assert steps == [(BATCH_SIZE, len(texts)), (BATCH_SIZE * 2, len(texts)), (len(texts), len(texts))]


def test_passages_of_similar_length_travel_together(encoder):
    encoder.encode_passages(["a " * 40, "b"] * BATCH_SIZE)
    widths = [{len(text.split()) for text in batch} for batch in FakeTokenizer.seen]
    assert widths == [{2}, {41}]  # một lượt toàn câu ngắn, một lượt toàn câu dài


def test_nothing_to_encode(encoder):
    assert encoder.encode_passages([]).size == 0


def test_packages_are_looked_up_not_imported(monkeypatch):
    monkeypatch.setattr(module.importlib.util, "find_spec", lambda name: None if name == "tokenizers" else object())
    assert not packages_installed()


def test_real_model_brings_paraphrases_together():
    directory = PROJECT_ROOT / "runtime" / "models" / MODEL_NAME
    if not packages_installed() or not is_installed(directory):
        pytest.skip("chưa cài requirements-semantic.txt hoặc chưa tải mô hình")
    encoder = E5Encoder(directory)
    query = encoder.encode_query("cưới vợ được nghỉ mấy ngày")
    wedding, password = encoder.encode_passages(
        ["Bản thân kết hôn: nghỉ 3 ngày hưởng lương.", "Mật khẩu dài ít nhất 12 ký tự."]
    )
    assert query @ wedding > query @ password + 0.03
