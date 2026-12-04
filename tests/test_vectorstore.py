"""Kho vector ChromaDB.

Phần lớn kiểm thử dùng một client giả nên chạy được cả khi chưa cài ``chromadb``.
Kiểm thử tích hợp ở cuối tệp chỉ chạy khi ``chromadb`` nạp được trong môi trường.
"""

from __future__ import annotations

import math

import pytest

from ai_notebook.vectorstore import ChromaVectorStore, VectorStoreUnavailable


class FakeCollection:
    """Bản tối giản của một collection: lưu trong danh sách, xếp hạng theo khoảng cách Euclid."""

    def __init__(self) -> None:
        self.rows: list[tuple[str, str, list[float]]] = []

    def count(self) -> int:
        return len(self.rows)

    def add(self, ids, documents, embeddings) -> None:
        self.rows.extend(zip(ids, documents, embeddings, strict=True))

    def query(self, query_embeddings, n_results):
        target = query_embeddings[0]
        ranked = sorted(self.rows, key=lambda row: math.dist(row[2], target))[:n_results]
        return {
            "ids": [[row[0] for row in ranked]],
            "documents": [[row[1] for row in ranked]],
            "distances": [[math.dist(row[2], target) for row in ranked]],
        }


class FakeClient:
    def __init__(self) -> None:
        self.collections: dict[str, FakeCollection] = {}

    def get_or_create_collection(self, name: str) -> FakeCollection:
        return self.collections.setdefault(name, FakeCollection())

    def delete_collection(self, name: str) -> None:
        del self.collections[name]


@pytest.fixture()
def store() -> ChromaVectorStore:
    return ChromaVectorStore("notes", client=FakeClient())


def test_add_assigns_sequential_ids(store):
    assert store.add(["a", "b"], [[0.0, 0.0], [1.0, 1.0]]) is True
    assert store.add(["c"], [[2.0, 2.0]]) is True
    assert [row[0] for row in store.collection.rows] == ["chunk_0", "chunk_1", "chunk_2"]


def test_add_rejects_mismatched_lengths(store):
    with pytest.raises(ValueError):
        store.add(["a", "b"], [[0.0, 0.0]])


def test_add_nothing_is_a_no_op(store):
    assert store.add([], []) is False
    assert store.get_collection_stats()["document_count"] == 0


def test_similarity_search_returns_nearest_first(store):
    store.add(["gần", "xa", "vừa"], [[0.1, 0.0], [9.0, 9.0], [2.0, 2.0]])
    hits = store.similarity_search([0.0, 0.0], k=2)
    assert [hit["document"] for hit in hits] == ["gần", "vừa"]
    assert set(hits[0]) == {"id", "document", "distance"}
    assert hits[0]["distance"] <= hits[1]["distance"]


def test_similarity_search_on_empty_store(store):
    assert store.similarity_search([0.0, 0.0]) == []


def test_k_larger_than_the_collection_is_clamped(store):
    store.add(["a"], [[0.0, 0.0]])
    assert len(store.similarity_search([0.0, 0.0], k=10)) == 1


def test_stats_report_mode(store):
    assert store.get_collection_stats() == {
        "collection_name": "notes",
        "document_count": 0,
        "persist_dir": None,
        "mode": "in-memory",
    }
    persistent = ChromaVectorStore("notes", persist_dir="somewhere", client=FakeClient())
    assert persistent.get_collection_stats()["mode"] == "persistent"


def test_reset_empties_the_collection_and_keeps_it_usable(store):
    store.add(["a"], [[0.0, 0.0]])
    assert store.reset_collection() is True
    assert store.get_collection_stats()["document_count"] == 0
    assert store.add(["b"], [[1.0, 1.0]]) is True


def test_delete_removes_the_collection(store):
    assert store.delete_collection() is True
    assert "notes" not in store.client.collections


def _chromadb_works() -> bool:
    try:
        import chromadb  # noqa: F401
    except Exception:  # bản 0.4.x lỗi ngay khi nạp nếu môi trường dùng NumPy 2
        return False
    return True


@pytest.mark.skipif(not _chromadb_works(), reason="chromadb chưa cài hoặc không tương thích với NumPy hiện tại")
def test_real_chromadb_round_trip():
    store = ChromaVectorStore("ai_notebook_test")
    store.reset_collection()
    store.add(["một", "hai"], [[1.0, 0.0], [0.0, 1.0]])
    assert store.similarity_search([0.9, 0.1], k=1)[0]["document"] == "một"
    store.delete_collection()


@pytest.mark.skipif(_chromadb_works(), reason="chỉ kiểm tra thông báo lỗi khi chromadb không dùng được")
def test_missing_chromadb_gives_an_actionable_error():
    with pytest.raises(VectorStoreUnavailable, match="requirements-rag.txt"):
        ChromaVectorStore("x")
