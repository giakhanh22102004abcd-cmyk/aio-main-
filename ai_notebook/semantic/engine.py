"""Phần chạy lâu của tìm theo nghĩa: tải mô hình, nạp mô hình, dựng vectơ cho tài liệu.

Streamlit chạy lại toàn bộ trang sau mỗi thao tác, còn những việc này mất từ vài
giây tới vài phút. Vì vậy chúng nằm trong **một** đối tượng dùng chung cho cả tiến
trình (``shared_engine``) và chạy ở luồng nền: trang chỉ hỏi "xong chưa". Trong lúc
chờ, người dùng vẫn hỏi được, câu trả lời khi đó so theo chữ.

Vectơ chỉ nằm trong bộ nhớ, không ghi ra đĩa: từ vectơ có thể đoán lại một phần nội
dung, mà ứng dụng đã hứa tự xoá tài liệu sau một thời gian.
"""

from __future__ import annotations

import hashlib
import logging
import threading
from collections import OrderedDict
from collections.abc import Callable, Sequence
from enum import Enum
from functools import lru_cache
from pathlib import Path

from ..config import Settings
from ..pdf.search import Passage
from .encoder import E5Encoder, Encoder, packages_installed
from .model import MODEL_BYTES, MODEL_NAME, MODEL_URL, ModelError, download_model, is_installed
from .vectors import VectorIndex

#: Số tài liệu gần nhất được giữ vectơ (bằng số bản phân tích PDF được nhớ).
CACHED_DOCUMENTS = 8

_log = logging.getLogger(__name__)


class EngineState(str, Enum):
    NO_PACKAGES = "no-packages"  # chưa cài onnxruntime, tokenizers
    NO_MODEL = "no-model"  # đã cài thư viện, chưa tải mô hình
    DOWNLOADING = "downloading"
    READY = "ready"
    BROKEN = "broken"  # có tệp mô hình nhưng không chạy được trên máy này


class _Build:
    """Một lượt dựng vectơ cho một tài liệu."""

    def __init__(self) -> None:
        self.finished = threading.Event()
        self.result: VectorIndex | None = None
        self.share = 0.0

    def report(self, done: int, total: int) -> None:
        self.share = done / total if total else 1.0


class SemanticEngine:
    """Mô hình và vectơ của các tài liệu gần đây. An toàn khi nhiều phiên cùng gọi."""

    def __init__(
        self,
        directory: Path,
        *,
        base_url: str = MODEL_URL,
        load: Callable[[Path], Encoder] = E5Encoder,
        has_packages: Callable[[], bool] = packages_installed,
        installed: Callable[[Path], bool] = is_installed,
        fetch: Callable[..., None] = download_model,
    ) -> None:
        self.directory, self.base_url = directory, base_url
        self._load, self._has_packages, self._installed, self._fetch = load, has_packages, installed, fetch
        self._lock = threading.Lock()  # bảo vệ các trường bên dưới
        self._work = threading.Lock()  # mỗi lúc chỉ dựng một tài liệu, để máy còn chỗ cho việc khác
        self._encoder: Encoder | None = None
        self._broken = False
        self._downloading = False
        self._builds: OrderedDict[str, _Build] = OrderedDict()
        #: Tiến độ tải mô hình: (số byte đã có, tổng số byte).
        self.download_progress = (0, MODEL_BYTES)
        #: Lỗi của lần tải gần nhất, viết cho người dùng đọc; "" nếu không có.
        self.download_error = ""

    @property
    def state(self) -> EngineState:
        if self._broken:
            return EngineState.BROKEN
        if self._downloading:
            return EngineState.DOWNLOADING
        if not self._has_packages():
            return EngineState.NO_PACKAGES
        return EngineState.READY if self._installed(self.directory) else EngineState.NO_MODEL

    @property
    def ready(self) -> bool:
        return self.state is EngineState.READY

    # --------------------------------------------------------- tải mô hình --

    def start_download(self) -> None:
        """Tải mô hình ở luồng nền; đang tải rồi thì không làm gì."""
        with self._lock:
            if self._downloading:
                return
            self._downloading, self.download_error = True, ""
        threading.Thread(target=self._download, name="tai-mo-hinh", daemon=True).start()

    def _download(self) -> None:
        def report(done: int, total: int) -> None:
            self.download_progress = (done, total)

        try:
            self._fetch(self.directory, report, base_url=self.base_url)
        except ModelError as error:
            self.download_error = str(error)
        except Exception:  # lỗi ngoài dự tính cũng không được làm trang đứng ở "đang tải"
            _log.exception("Tải mô hình thất bại")
            self.download_error = "Không tải được mô hình. Hãy thử lại."
        finally:
            self._downloading = False

    # ----------------------------------------------------------- tài liệu --

    def prepare(self, passages: Sequence[Passage]) -> None:
        """Bắt đầu dựng vectơ cho tài liệu ở luồng nền, nếu chưa có."""
        if passages and self.ready:
            self._build_for(passages)

    def vectors(self, passages: Sequence[Passage], wait: float) -> VectorIndex | None:
        """Vectơ của tài liệu; ``None`` nếu mô hình chưa sẵn sàng hoặc quá ``wait`` giây vẫn chưa dựng xong."""
        if not passages or not self.ready:
            return None
        build = self._build_for(passages)
        build.finished.wait(wait)
        return build.result

    def share_done(self, passages: Sequence[Passage]) -> float | None:
        """Đã dựng được bao nhiêu phần (0–1); ``None`` nếu tài liệu chưa được dựng."""
        with self._lock:
            build = self._builds.get(_key(passages))
        return None if build is None else (1.0 if build.finished.is_set() else min(build.share, 0.99))

    def encoder(self) -> Encoder:
        """Bộ mã hoá, nạp ở lần dùng đầu tiên rồi giữ lại."""
        with self._lock:
            if self._encoder is None:
                self._encoder = self._load(self.directory)
            return self._encoder

    def _build_for(self, passages: Sequence[Passage]) -> _Build:
        key = _key(passages)
        with self._lock:
            build = self._builds.get(key)
            if build is not None:
                self._builds.move_to_end(key)
                return build
            build = self._builds[key] = _Build()
            while len(self._builds) > CACHED_DOCUMENTS:
                self._builds.popitem(last=False)
        threading.Thread(target=self._run, args=(build, tuple(passages)), name="dung-vecto", daemon=True).start()
        return build

    def _run(self, build: _Build, passages: tuple[Passage, ...]) -> None:
        try:
            with self._work:
                build.result = VectorIndex(passages, self.encoder(), build.report)
        except Exception:  # thư viện lệch bản, máy không hỗ trợ…: quay về so theo chữ, không làm hỏng trang
            _log.exception("Không chạy được mô hình tìm theo nghĩa")
            self._broken = True
        finally:
            build.finished.set()


def shared_engine(settings: Settings) -> SemanticEngine | None:
    """Đối tượng dùng chung cho cả tiến trình; ``None`` nếu tính năng bị tắt trong cấu hình."""
    if not settings.semantic:
        return None
    base_url = settings.model_url.rstrip("/") + "/" if settings.model_url else MODEL_URL
    return _engine_in(settings.model_dir / MODEL_NAME, base_url)


@lru_cache(maxsize=4)
def _engine_in(directory: Path, base_url: str) -> SemanticEngine:
    return SemanticEngine(directory, base_url=base_url)


def _key(passages: Sequence[Passage]) -> str:
    """Khoá theo nội dung: hai người mở cùng một tài liệu dùng chung vectơ."""
    digest = hashlib.sha256()
    for passage in passages:
        digest.update(f"{passage.context}\x1f{passage.text}\x1e".encode())
    return digest.hexdigest()
