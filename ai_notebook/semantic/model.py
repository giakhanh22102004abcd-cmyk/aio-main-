"""Tệp của mô hình: nằm ở đâu, tải về thế nào, có đúng là tệp mong đợi không.

Mô hình là multilingual-e5-small của Microsoft (giấy phép MIT), bản ONNX đã lượng
tử hoá 8 bit do dự án Transformers.js đóng gói. Địa chỉ tải ghim đúng một phiên
bản của kho và mỗi tệp phải khớp mã SHA-256 ghi ở đây: tệp hỏng, tải dở hay bị ai
đó thay đều bị từ chối trước khi nạp.
"""

from __future__ import annotations

import hashlib
import os
import ssl
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

MODEL_NAME = "multilingual-e5-small"
MODEL_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
MODEL_URL = f"https://huggingface.co/Xenova/{MODEL_NAME}/resolve/{MODEL_REVISION}/"

_CHUNK = 1 << 20
_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class ModelFile:
    #: Tên tệp trên máy.
    name: str
    #: Đường dẫn trong kho mô hình.
    remote: str
    size: int
    sha256: str


MODEL_FILES = (
    ModelFile(
        name="model_quantized.onnx",
        remote="onnx/model_quantized.onnx",
        size=118_308_185,
        sha256="f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    ),
    ModelFile(
        name="tokenizer.json",
        remote="tokenizer.json",
        size=17_082_730,
        sha256="0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
)
#: Tổng dung lượng phải tải.
MODEL_BYTES = sum(file.size for file in MODEL_FILES)

#: Hàm nhận ``(số byte đã có, tổng số byte)`` để báo tiến độ.
Report = Callable[[int, int], None]


class ModelError(Exception):
    """Không tải được mô hình, hoặc tệp tải về không đúng."""


def is_installed(directory: Path, files: tuple[ModelFile, ...] = MODEL_FILES) -> bool:
    """Đủ tệp, đúng kích thước. Mã SHA-256 đã được kiểm tra lúc tải (``download_model``)."""
    return all(_size(directory / file.name) == file.size for file in files)


def download_model(
    directory: Path,
    report: Report | None = None,
    *,
    base_url: str = MODEL_URL,
    files: tuple[ModelFile, ...] = MODEL_FILES,
) -> None:
    """Tải các tệp còn thiếu vào ``directory``. Đứt giữa chừng thì lần sau tải tiếp phần còn lại.

    Tệp chỉ mang tên thật sau khi đã đủ và đúng mã, nên không bao giờ có nửa mô hình
    bị nạp nhầm.
    """
    total = sum(file.size for file in files)
    done = 0
    try:
        directory.mkdir(parents=True, exist_ok=True)
        for file in files:
            target = directory / file.name
            if _size(target) != file.size:
                _download(base_url + file.remote, target, file, done, total, report)
            done += file.size
            if report:
                report(done, total)
    except urllib.error.HTTPError as error:
        raise ModelError(f"Máy chủ chứa mô hình trả lời lỗi {error.code}. Hãy thử lại sau.") from error
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise ModelError("Mất kết nối khi tải mô hình. Phần đã tải được giữ lại, hãy thử lại.") from error
    except OSError as error:
        raise ModelError(f"Không ghi được mô hình vào “{directory}”: {error.strerror or error}.") from error


def _download(url: str, target: Path, file: ModelFile, done: int, total: int, report: Report | None) -> None:
    part = target.with_name(target.name + ".part")
    have = _size(part)
    if have >= file.size:  # phần tải dở lớn hơn mức có thể: bỏ, tải lại từ đầu
        part.unlink()
        have = 0
    request = urllib.request.Request(url, headers={"User-Agent": "khanh-ai-notebook"})
    if have:
        request.add_header("Range", f"bytes={have}-")
    with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS, context=_tls()) as response:
        resumed = have > 0 and response.status == 206
        if not resumed:  # máy chủ gửi lại từ đầu
            have = 0
        with part.open("ab" if resumed else "wb") as stream:
            while chunk := response.read(_CHUNK):
                stream.write(chunk)
                have += len(chunk)
                if have > file.size:
                    break
                if report:
                    report(done + have, total)
    if have < file.size:
        raise ConnectionError(f"{file.name}: nhận {have}/{file.size} byte")
    if have > file.size or _sha256(part) != file.sha256:
        part.unlink()
        raise ModelError(f"Tệp “{file.name}” tải về không khớp mã kiểm tra nên đã bị xoá. Hãy thử lại.")
    os.replace(part, target)


def _tls() -> ssl.SSLContext:
    """Chứng chỉ của hệ thống, thêm bộ của ``certifi`` nếu có (Python trên macOS thường thiếu)."""
    context = ssl.create_default_context()
    try:
        import certifi
    except ImportError:
        return context
    context.load_verify_locations(certifi.where())
    return context


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()
