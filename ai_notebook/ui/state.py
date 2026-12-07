"""Trạng thái của một phiên làm việc.

``NotebookState`` là lớp bọc mỏng quanh ``st.session_state``: mọi khoá được khai
báo ở một nơi, và phần còn lại của giao diện làm việc với thuộc tính có tên thay
vì chuỗi khoá rải rác. Lớp chỉ cần một ``MutableMapping`` nên kiểm thử được mà
không cần Streamlit.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, MutableMapping
from dataclasses import dataclass

from ..models import Answer

DEFAULT_NOTEBOOK_NAME = "Notebook của tôi"

# Khoá của widget — Streamlit tự ghi giá trị vào session_state dưới các khoá này.
QUERY_INPUT_KEY = "nb_query_input"
ACTIVE_SOURCE_KEY = "nb_active_source"
NOTEBOOK_NAME_KEY = "nb_notebook_name"
DEBUG_TOGGLE_KEY = "nb_show_debug"

#: Tham số trên đường dẫn giữ mã phiên, để tải lại trang vẫn mở đúng notebook.
SESSION_PARAM = "phien"
SNAPSHOT_VERSION = 1
#: Giới hạn khi đọc lại sổ ghi, phòng tệp bị sửa tay hoặc hỏng.
MAX_RESTORED_SOURCES = 50
MAX_RESTORED_HISTORY = 50
MAX_NAME_LENGTH = 60


@dataclass(frozen=True)
class Source:
    """Một tài liệu trong notebook."""

    name: str
    path: str


@dataclass(frozen=True)
class Exchange:
    """Một câu hỏi và câu trả lời của nó."""

    query: str
    answer: Answer
    source: Source


@dataclass(frozen=True)
class Flash:
    """Thông báo hiển thị một lần ở lượt vẽ kế tiếp. ``level``: success | error | info."""

    level: str
    text: str


class NotebookState:
    def __init__(self, store: MutableMapping) -> None:
        self._store = store
        self.is_new = "nb_session_id" not in store
        store.setdefault("nb_session_id", uuid.uuid4().hex)
        store.setdefault("nb_sources", [])
        store.setdefault("nb_current", None)
        store.setdefault("nb_history", [])
        store.setdefault("nb_pending_query", None)
        store.setdefault("nb_flashes", [])
        store.setdefault("nb_uploader_nonce", 0)
        store.setdefault("nb_confirm_reset", False)
        store.setdefault(NOTEBOOK_NAME_KEY, DEFAULT_NOTEBOOK_NAME)

    # --------------------------------------------------------------- phiên --

    @property
    def session_id(self) -> str:
        return self._store["nb_session_id"]

    def adopt_session(self, session_id: str) -> None:
        """Dùng lại mã phiên cũ (lấy từ đường dẫn) thay cho mã vừa sinh."""
        self._store["nb_session_id"] = session_id

    @property
    def notebook_name(self) -> str:
        return str(self._store.get(NOTEBOOK_NAME_KEY) or "").strip() or DEFAULT_NOTEBOOK_NAME

    @property
    def show_debug(self) -> bool:
        return bool(self._store.get(DEBUG_TOGGLE_KEY, False))

    # ------------------------------------------------------------ tài liệu --

    @property
    def sources(self) -> list[Source]:
        return list(self._store["nb_sources"])

    @property
    def active_source(self) -> Source | None:
        sources = self.sources
        if not sources:
            return None
        active_path = self._store.get(ACTIVE_SOURCE_KEY)
        return next((source for source in sources if source.path == active_path), sources[0])

    def add_source(self, source: Source) -> None:
        """Thêm tài liệu (hoặc thay bản cùng đường dẫn) và chuyển sang đọc nó."""
        others = [existing for existing in self.sources if existing.path != source.path]
        self._store["nb_sources"] = [*others, source]
        self._store[ACTIVE_SOURCE_KEY] = source.path
        self._store["nb_current"] = None

    # ------------------------------------------------------------- câu hỏi --

    def ask(self, query: str) -> None:
        """Đặt câu hỏi sẽ được trả lời ở lượt vẽ kế tiếp (dùng làm callback của nút)."""
        self._store["nb_pending_query"] = query
        self._store[QUERY_INPUT_KEY] = query

    def take_pending(self) -> str | None:
        query = self._store.get("nb_pending_query")
        self._store["nb_pending_query"] = None
        return query

    @property
    def current(self) -> Exchange | None:
        return self._store.get("nb_current")

    @property
    def history(self) -> list[str]:
        """Các câu hỏi đã có kết quả, mới nhất đứng trước."""
        return list(self._store["nb_history"])

    def record(self, exchange: Exchange, max_history: int) -> None:
        self._store["nb_current"] = exchange
        if exchange.answer.found:
            wanted = exchange.query.casefold()
            rest = [query for query in self.history if query.casefold() != wanted]
            self._store["nb_history"] = [exchange.query, *rest][:max_history]

    # ------------------------------------------------------------ thông báo --

    def flash(self, level: str, text: str) -> None:
        self._store["nb_flashes"] = [*self._store["nb_flashes"], Flash(level, text)]

    def take_flashes(self) -> list[Flash]:
        flashes = list(self._store["nb_flashes"])
        self._store["nb_flashes"] = []
        return flashes

    # ------------------------------------------------------------- tải lên --

    @property
    def uploader_key(self) -> str:
        """Khoá của ô tải tệp; đổi khoá là cách duy nhất để làm trống ô này."""
        return f"nb_uploader_{self._store['nb_uploader_nonce']}"

    def reset_uploader(self) -> None:
        self._store["nb_uploader_nonce"] += 1

    # ------------------------------------------------- lưu và mở lại notebook --

    def snapshot(self) -> dict:
        """Những gì cần để dựng lại notebook sau khi tải lại trang (chỉ dữ liệu JSON)."""
        active = self.active_source
        current = self.current
        name = str(self._store.get(NOTEBOOK_NAME_KEY) or "").strip()
        return {
            "version": SNAPSHOT_VERSION,
            "name": name if name != DEFAULT_NOTEBOOK_NAME else "",
            "sources": [{"name": source.name, "path": source.path} for source in self.sources],
            "active": active.path if active else None,
            "history": self.history,
            "current": current.query if current and active and current.source.path == active.path else None,
        }

    def restore(self, data: dict, allowed: Callable[[str], bool]) -> None:
        """Dựng lại notebook từ ``snapshot()``.

        Chỉ nhận tài liệu mà ``allowed(đường_dẫn)`` chấp nhận (tệp của chính
        phiên này, hoặc tài liệu mẫu); mọi trường khác được kiểm tra kiểu và cắt
        theo giới hạn. Câu hỏi đang xem được hỏi lại ở lượt vẽ này.
        """
        if data.get("version") != SNAPSHOT_VERSION:
            return
        sources = []
        for item in data.get("sources") or []:
            if not isinstance(item, dict):
                continue
            name, path = item.get("name"), item.get("path")
            if isinstance(name, str) and isinstance(path, str) and allowed(path):
                sources.append(Source(name=name, path=path))
        sources = sources[:MAX_RESTORED_SOURCES]
        if not sources:
            return
        self._store["nb_sources"] = sources
        paths = [source.path for source in sources]
        active = data.get("active")
        self._store[ACTIVE_SOURCE_KEY] = active if active in paths else paths[-1]

        name = data.get("name")
        if isinstance(name, str) and name.strip():
            self._store[NOTEBOOK_NAME_KEY] = name.strip()[:MAX_NAME_LENGTH]
        history = [query for query in data.get("history") or [] if isinstance(query, str) and query.strip()]
        self._store["nb_history"] = history[:MAX_RESTORED_HISTORY]
        current = data.get("current")
        if isinstance(current, str) and current.strip():
            self.ask(current)

    def is_saved(self, snapshot: dict) -> bool:
        return self._store.get("nb_saved_snapshot") == snapshot

    def mark_saved(self, snapshot: dict | None) -> None:
        self._store["nb_saved_snapshot"] = snapshot

    # --------------------------------------------------------------- xoá ---

    @property
    def confirming_reset(self) -> bool:
        return bool(self._store["nb_confirm_reset"])

    def request_reset(self) -> None:
        self._store["nb_confirm_reset"] = True

    def cancel_reset(self) -> None:
        self._store["nb_confirm_reset"] = False

    def reset(self) -> None:
        """Đưa notebook về trạng thái trống (giữ mã phiên và tên notebook)."""
        self._store["nb_sources"] = []
        self._store["nb_current"] = None
        self._store["nb_history"] = []
        self._store["nb_pending_query"] = None
        self._store["nb_confirm_reset"] = False
        self._store.pop(ACTIVE_SOURCE_KEY, None)
        self._store[QUERY_INPUT_KEY] = ""
        self.reset_uploader()
