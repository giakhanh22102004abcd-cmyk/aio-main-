"""Kho vector trên ChromaDB — nền cho bước tìm kiếm ngữ nghĩa (RAG).

Mô-đun này độc lập với phần đọc PDF và **không bắt buộc**: ``chromadb`` chỉ được
nạp khi thật sự tạo kho, nên ứng dụng vẫn chạy khi chưa cài thư viện này.

Cài đặt::

    pip install -r requirements-rag.txt

Ví dụ::

    store = ChromaVectorStore("bai-giang", persist_dir="runtime/chroma")
    store.add(["đoạn 1", "đoạn 2"], [[0.1, 0.2], [0.3, 0.4]])
    hits = store.similarity_search([0.1, 0.2], k=1)
"""

from __future__ import annotations

import contextlib
from collections.abc import Sequence
from typing import Any

INSTALL_HINT = (
    "Chưa dùng được ChromaDB. Hãy cài bằng: pip install -r requirements-rag.txt "
    "(cần chromadb >= 0.5 nếu môi trường đang dùng NumPy 2)."
)


class VectorStoreUnavailable(RuntimeError):
    """``chromadb`` chưa được cài, hoặc không tương thích với môi trường hiện tại."""


class ChromaVectorStore:
    """Một collection của ChromaDB chứa các đoạn văn bản và vector của chúng.

    * ``persist_dir`` có giá trị → lưu xuống đĩa, còn nguyên sau khi tắt ứng dụng;
    * ``persist_dir`` là ``None`` → chỉ nằm trong bộ nhớ.

    ``client`` cho phép truyền sẵn một client (dùng trong kiểm thử).
    """

    def __init__(
        self,
        collection_name: str = "default_collection",
        persist_dir: str | None = None,
        *,
        client: Any = None,
    ) -> None:
        self.collection_name = collection_name
        self.persist_dir = persist_dir
        self.client = client if client is not None else self._init_client()
        self.collection = self.client.get_or_create_collection(name=collection_name)

    def _init_client(self) -> Any:
        try:
            import chromadb
            from chromadb.config import Settings
        except Exception as error:  # ImportError, hoặc lỗi tương thích khi nạp thư viện
            raise VectorStoreUnavailable(INSTALL_HINT) from error

        settings = Settings(anonymized_telemetry=False)  # không gửi số liệu sử dụng ra ngoài
        if self.persist_dir:
            return chromadb.PersistentClient(path=str(self.persist_dir), settings=settings)
        return chromadb.Client(settings)

    @property
    def mode(self) -> str:
        return "persistent" if self.persist_dir else "in-memory"

    def add(self, chunks: Sequence[str], embeddings: Sequence[Sequence[float]]) -> bool:
        """Thêm các đoạn văn bản cùng vector tương ứng.

        Trả về ``True`` nếu có dữ liệu được thêm, ``False`` nếu danh sách rỗng.
        """
        if len(chunks) != len(embeddings):
            raise ValueError("chunks và embeddings phải có cùng số phần tử")
        if not chunks:
            return False

        offset = self.collection.count()
        self.collection.add(
            ids=[f"chunk_{offset + index}" for index in range(len(chunks))],
            documents=list(chunks),
            embeddings=[list(vector) for vector in embeddings],
        )
        return True

    def similarity_search(self, query_embedding: Sequence[float], k: int = 5) -> list[dict[str, Any]]:
        """``k`` đoạn gần nhất với vector truy vấn, gần nhất đứng trước.

        Mỗi kết quả là ``{"id", "document", "distance"}``.
        """
        limit = min(int(k), self.collection.count())
        if limit <= 0:
            return []

        result = self.collection.query(query_embeddings=[list(query_embedding)], n_results=limit)
        ids = (result.get("ids") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        return [
            {"id": doc_id, "document": document, "distance": distance}
            for doc_id, document, distance in zip(ids, documents, distances, strict=False)
        ]

    def get_collection_stats(self) -> dict[str, Any]:
        return {
            "collection_name": self.collection_name,
            "document_count": self.collection.count(),
            "persist_dir": self.persist_dir,
            "mode": self.mode,
        }

    def delete_collection(self) -> bool:
        """Xoá hẳn collection. Sau lệnh này đối tượng không còn dùng được."""
        self.client.delete_collection(name=self.collection_name)
        return True

    def reset_collection(self) -> bool:
        """Xoá toàn bộ dữ liệu và tạo lại collection rỗng cùng tên."""
        with contextlib.suppress(Exception):  # collection chưa tồn tại: không có gì để xoá
            self.client.delete_collection(name=self.collection_name)
        self.collection = self.client.get_or_create_collection(name=self.collection_name)
        return True
