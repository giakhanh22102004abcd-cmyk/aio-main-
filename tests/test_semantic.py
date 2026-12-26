"""Tìm theo nghĩa: tải mô hình, vectơ của tài liệu, trộn điểm, và phần chạy nền."""

from __future__ import annotations

import hashlib
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pytest
from semantic_fakes import ConceptEncoder

from ai_notebook.config import Settings
from ai_notebook.pdf.search import Passage, SearchIndex
from ai_notebook.semantic import __main__ as command
from ai_notebook.semantic import hybrid
from ai_notebook.semantic.engine import CACHED_DOCUMENTS, EngineState, SemanticEngine, shared_engine
from ai_notebook.semantic.model import MODEL_BYTES, MODEL_FILES, ModelError, ModelFile, download_model, is_installed
from ai_notebook.semantic.vectors import VectorIndex

PASSAGES = (
    Passage("Bản thân kết hôn: được vắng mặt 3 ngày. Con kết hôn: được vắng mặt 1 ngày.", 1, "4. Nghỉ việc riêng"),
    Passage("Thất lạc thiết bị: báo bộ phận Công nghệ thông tin trong vòng 1 giờ.", 2, "7. Bảo mật"),
    Passage("Mật khẩu dài ít nhất 12 ký tự.", 2, "7. Bảo mật"),
    Passage("Giờ làm việc từ 8:30 đến 17:30.", 1, "2. Giờ làm việc"),
)


def _find(query: str, passages=PASSAGES, **options):
    encoder = ConceptEncoder()
    return hybrid.find(SearchIndex(passages), VectorIndex(passages, encoder), encoder, query, **options)


# --------------------------------------------------------------------------- #
# Tệp mô hình
# --------------------------------------------------------------------------- #

CONTENT = {"onnx/model.onnx": bytes(range(256)) * 40, "tokenizer.json": b'{"version": "1.0"}' * 30}


def _file(remote: str, *, data: bytes | None = None) -> ModelFile:
    data = CONTENT[remote] if data is None else data
    return ModelFile(Path(remote).name, remote, len(data), hashlib.sha256(data).hexdigest())


FILES = tuple(_file(remote) for remote in CONTENT)


@pytest.fixture()
def repository():
    """Máy chủ tệp nhỏ có hỗ trợ tải tiếp. ``cut``: ngắt kết nối sau ngần này byte, một lần."""

    class Handler(BaseHTTPRequestHandler):
        requests: list[tuple[str, str | None]] = []
        cut = 0
        ranges = True

        def do_GET(self) -> None:  # noqa: N802 — tên do thư viện chuẩn quy định
            cls = type(self)
            wanted = self.headers.get("Range")
            cls.requests.append((self.path, wanted))
            data = CONTENT.get(self.path.lstrip("/"))
            if data is None:
                self.send_error(404)
                return
            start = int(wanted.removeprefix("bytes=").rstrip("-")) if wanted and cls.ranges else 0
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(data) - start))
            self.end_headers()
            body = data[start:]
            if cls.cut:
                body, cls.cut = body[: cls.cut], 0
            self.wfile.write(body)

        def log_message(self, *_args) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Handler.requests, Handler.cut, Handler.ranges = [], 0, True
    Handler.url = f"http://127.0.0.1:{server.server_port}/"
    yield Handler
    server.shutdown()
    server.server_close()


class TestDownload:
    def test_downloads_every_file_and_reports_progress(self, repository, tmp_path):
        seen: list[tuple[int, int]] = []
        download_model(tmp_path / "m", lambda *step: seen.append(step), base_url=repository.url, files=FILES)
        assert is_installed(tmp_path / "m", FILES)
        assert (tmp_path / "m" / "tokenizer.json").read_bytes() == CONTENT["tokenizer.json"]
        total = sum(file.size for file in FILES)
        assert seen[-1] == (total, total) and seen == sorted(seen)
        assert not list((tmp_path / "m").glob("*.part"))

    def test_nothing_is_downloaded_twice(self, repository, tmp_path):
        download_model(tmp_path, base_url=repository.url, files=FILES)
        repository.requests.clear()
        download_model(tmp_path, base_url=repository.url, files=FILES)
        assert repository.requests == []

    def test_broken_connection_resumes_where_it_stopped(self, repository, tmp_path):
        repository.cut = 1000
        with pytest.raises(ModelError, match="Mất kết nối"):
            download_model(tmp_path, base_url=repository.url, files=FILES)
        assert not is_installed(tmp_path, FILES)
        assert (tmp_path / "model.onnx.part").stat().st_size == 1000

        download_model(tmp_path, base_url=repository.url, files=FILES)
        assert ("/onnx/model.onnx", "bytes=1000-") in repository.requests
        assert is_installed(tmp_path, FILES)

    def test_server_without_resume_support_starts_over(self, repository, tmp_path):
        repository.ranges = False
        (tmp_path / "model.onnx.part").write_bytes(b"x" * 500)
        download_model(tmp_path, base_url=repository.url, files=FILES)
        assert (tmp_path / "model.onnx").read_bytes() == CONTENT["onnx/model.onnx"]

    def test_tampered_file_is_refused_and_removed(self, repository, tmp_path):
        expected = _file("tokenizer.json", data=b"#" * len(CONTENT["tokenizer.json"]))  # cùng cỡ, khác nội dung
        with pytest.raises(ModelError, match="không khớp mã kiểm tra"):
            download_model(tmp_path, base_url=repository.url, files=(expected,))
        assert list(tmp_path.iterdir()) == []

    def test_oversized_leftover_is_discarded(self, repository, tmp_path):
        (tmp_path / "model.onnx.part").write_bytes(b"x" * (FILES[0].size + 5))
        download_model(tmp_path, base_url=repository.url, files=FILES)
        assert is_installed(tmp_path, FILES)

    def test_missing_file_on_the_server(self, repository, tmp_path):
        with pytest.raises(ModelError, match="lỗi 404"):
            download_model(tmp_path, base_url=repository.url, files=(ModelFile("a", "a", 3, "0" * 64),))

    def test_unwritable_folder(self, repository, tmp_path):
        (tmp_path / "file").write_text("")
        with pytest.raises(ModelError, match="Không ghi được"):
            download_model(tmp_path / "file", base_url=repository.url, files=FILES)

    def test_pinned_files_are_plausible(self):
        assert sum(file.size for file in MODEL_FILES) == MODEL_BYTES
        assert all(len(file.sha256) == 64 for file in MODEL_FILES)


# --------------------------------------------------------------------------- #
# Vectơ
# --------------------------------------------------------------------------- #


class TestVectorIndex:
    def test_passages_are_encoded_with_their_section(self):
        encoder = ConceptEncoder()
        VectorIndex([Passage("Ctrl + K tìm kiếm.", 1, "5. Chạy trên Windows", "Phím tắt")], encoder)
        assert encoder.encoded == ["Chạy trên Windows. Phím tắt. Ctrl + K tìm kiếm."]

    def test_a_long_passage_is_also_compared_sentence_by_sentence(self):
        index = VectorIndex(PASSAGES, ConceptEncoder())
        match = index.match(ConceptEncoder().encode_query("cưới"))
        assert int(np.argmax(match.passages)) == 0
        assert [text for text, _similarity in index.sentences(0, match)] == [
            "Bản thân kết hôn: được vắng mặt 3 ngày.",
            "Con kết hôn: được vắng mặt 1 ngày.",
        ]
        assert index.sentences(2, match) == []  # đoạn một câu: không có gì để chọn

    def test_document_of_single_sentences(self):
        index = VectorIndex(PASSAGES[1:], ConceptEncoder())
        match = index.match(ConceptEncoder().encode_query("laptop"))
        assert match.sentences.size == 0 and int(np.argmax(match.passages)) == 0


# --------------------------------------------------------------------------- #
# Trộn điểm
# --------------------------------------------------------------------------- #


class TestHybrid:
    def test_finds_the_passage_that_shares_no_word_with_the_question(self):
        question = "mất laptop thì làm gì"
        assert SearchIndex(PASSAGES).find(question, strict=True).hits == ()
        findings = _find(question)
        assert findings.hits[0].text.startswith("Thất lạc thiết bị")

    def test_exact_words_still_count(self):
        findings = _find("mật khẩu bao nhiêu ký tự")
        assert findings.hits[0].text == "Mật khẩu dài ít nhất 12 ký tự."
        assert findings.sure and findings.query == "mật khẩu bao nhiêu ký tự"

    def test_question_is_corrected_before_both_searches(self):
        assert _find("mat khau dai bao nhieu").query == "mật khẩu dài bao nhiêu"

    def test_unrelated_question_is_not_sure(self):
        assert not _find("quán cà phê nào ngon", PASSAGES[:3]).sure

    def test_empty_question_and_empty_document(self):
        assert _find(" ?! ").hits == ()
        encoder = ConceptEncoder()
        assert hybrid.find(SearchIndex([]), VectorIndex([], encoder), encoder, "mật khẩu").hits == ()

    def test_single_passage_document_has_nothing_to_compare_with(self):
        assert [hit.text for hit in _find("mật khẩu", PASSAGES[2:3]).hits] == [PASSAGES[2].text]

    def test_blend_ignores_the_scale_of_either_score(self):
        lexical, similar = [0.0, 3.0, 9.0], [0.90, 0.80, 0.82]
        mixed = hybrid.blend(lexical, similar)
        assert np.allclose(mixed, hybrid.blend([value * 100 for value in lexical], similar))
        assert hybrid.blend(lexical, similar, weight=0.0).argmax() == 2
        assert hybrid.blend(lexical, similar, weight=1.0).argmax() == 0

    def test_blend_keeps_everything_when_nothing_stands_out(self):
        assert (hybrid.blend([0.0, 0.0], [0.8, 0.8]) > 0).all()

    @pytest.mark.parametrize(
        ("similarity", "coverage", "sure"),
        [(0.90, 0.0, True), (0.86, 1.0, True), (0.86, 0.1, False), (0.80, 0.5, False)],
    )
    def test_sureness_weighs_meaning_and_mentions(self, similarity, coverage, sure):
        assert hybrid.is_sure(similarity, coverage) is sure

    def test_a_sentence_is_marked_only_when_it_clearly_wins(self):
        assert hybrid.standout([(0.95, "a"), (0.86, "b")]) == "a"
        assert hybrid.standout([(0.90, "a"), (0.89, "b")]) == ""
        assert hybrid.standout([(0.90, "a")]) == "" and hybrid.standout([]) == ""

    def test_the_marked_sentence_is_located_in_the_excerpt(self):
        passage = Passage("Mật khẩu dài ít nhất 12 ký tự. Khoá màn hình mỗi khi rời chỗ ngồi.", 2, "7. Bảo mật")
        hit = _find("mật khẩu dài bao nhiêu", (passage, *PASSAGES[3:])).hits[0]
        assert hit.focus is not None
        assert hit.text[slice(*hit.focus)] == "Mật khẩu dài ít nhất 12 ký tự."


# --------------------------------------------------------------------------- #
# Phần chạy nền
# --------------------------------------------------------------------------- #


def _engine(tmp_path: Path, **options) -> SemanticEngine:
    defaults = {"load": lambda _directory: ConceptEncoder(), "has_packages": lambda: True, "installed": lambda _d: True}
    return SemanticEngine(tmp_path, **{**defaults, **options})


class TestEngine:
    def test_states_before_it_can_run(self, tmp_path):
        assert _engine(tmp_path, has_packages=lambda: False).state is EngineState.NO_PACKAGES
        assert _engine(tmp_path, installed=lambda _d: False).state is EngineState.NO_MODEL
        assert _engine(tmp_path).state is EngineState.READY

    def test_nothing_is_built_before_the_model_is_there(self, tmp_path):
        engine = _engine(tmp_path, installed=lambda _d: False)
        engine.prepare(PASSAGES)
        assert engine.vectors(PASSAGES, wait=0) is None and engine.share_done(PASSAGES) is None

    def test_vectors_are_built_once_per_document(self, tmp_path):
        engine = _engine(tmp_path)
        engine.prepare(PASSAGES)
        first = engine.vectors(PASSAGES, wait=10)
        assert first is not None and engine.vectors(list(PASSAGES), wait=10) is first
        assert engine.share_done(PASSAGES) == 1.0
        assert engine.encoder() is engine.encoder()

    def test_a_slow_document_does_not_hold_up_the_answer(self, tmp_path):
        release = threading.Event()

        class Slow(ConceptEncoder):
            def encode_passages(self, texts, report=None):
                report(1, 4)
                release.wait(10)
                return super().encode_passages(texts, report)

        engine = _engine(tmp_path, load=lambda _directory: Slow())
        assert engine.vectors(PASSAGES, wait=0.2) is None
        assert engine.share_done(PASSAGES) == 0.25
        release.set()
        assert engine.vectors(PASSAGES, wait=10) is not None

    def test_only_recent_documents_are_kept(self, tmp_path):
        engine = _engine(tmp_path)
        documents = [[Passage(f"tài liệu số {number}", 1)] for number in range(CACHED_DOCUMENTS + 1)]
        for document in documents:
            assert engine.vectors(document, wait=10) is not None
        assert engine.share_done(documents[0]) is None and engine.share_done(documents[-1]) == 1.0

    def test_a_model_that_cannot_run_switches_itself_off(self, tmp_path):
        def load(_directory):
            raise RuntimeError("thiếu lệnh AVX")

        engine = _engine(tmp_path, load=load)
        assert engine.vectors(PASSAGES, wait=10) is None
        assert engine.state is EngineState.BROKEN and not engine.ready

    def test_download_runs_in_the_background(self, tmp_path):
        started, release, done = threading.Event(), threading.Event(), threading.Event()

        def fetch(_directory, report, *, base_url):
            report(30, 100)
            started.set()
            release.wait(10)
            done.set()

        engine = _engine(tmp_path, installed=lambda _d: done.is_set(), fetch=fetch)
        engine.start_download()
        engine.start_download()  # bấm hai lần không tải hai lần
        assert started.wait(10)
        assert engine.state is EngineState.DOWNLOADING and engine.download_progress == (30, 100)
        release.set()
        assert _eventually(lambda: engine.state is EngineState.READY)

    @pytest.mark.parametrize(
        ("error", "shown"),
        [(ModelError("Mất kết nối."), "Mất kết nối."), (RuntimeError("?"), "Không tải được mô hình. Hãy thử lại.")],
    )
    def test_failed_download_says_why_and_can_be_retried(self, tmp_path, error, shown):
        def fetch(_directory, _report, *, base_url):
            raise error

        engine = _engine(tmp_path, installed=lambda _d: False, fetch=fetch)
        engine.start_download()
        assert _eventually(lambda: engine.state is EngineState.NO_MODEL)
        assert engine.download_error == shown

    def test_shared_engine_follows_the_settings(self, tmp_path):
        settings = Settings(runtime_dir=tmp_path, model_dir=tmp_path / "models")
        engine = shared_engine(settings)
        assert engine is shared_engine(settings)
        assert engine.directory == tmp_path / "models" / "multilingual-e5-small"
        assert engine.base_url.startswith("https://huggingface.co/")
        assert shared_engine(Settings(semantic=False)) is None
        mirror = Settings(model_dir=tmp_path / "models", model_url="http://noi-bo/mo-hinh")
        assert shared_engine(mirror).base_url == "http://noi-bo/mo-hinh/"


def _eventually(condition, seconds: float = 10.0) -> bool:
    pause = threading.Event()
    for _attempt in range(int(seconds / 0.02)):
        if condition():
            return True
        pause.wait(0.02)
    return condition()


class TestCommand:
    @staticmethod
    def _use(monkeypatch, settings: Settings, **replaced) -> None:
        monkeypatch.setattr(command, "get_settings", lambda: settings)
        for name, value in replaced.items():
            monkeypatch.setattr(command, name, value)

    def test_downloads_and_reports(self, monkeypatch, tmp_path, capsys):
        def fetch(_directory, report, *, base_url):
            for done in (0, 50_000_000, 100_000_000):
                report(done, 100_000_000)

        self._use(monkeypatch, Settings(model_dir=tmp_path), download_model=fetch, packages_installed=lambda: False)
        assert command.main() == 0
        printed = capsys.readouterr().out
        assert "100.0 / 100.0 MB" in printed and "requirements-semantic.txt" in printed

    def test_failure_is_a_nonzero_exit(self, monkeypatch, tmp_path, capsys):
        def fetch(*_args, **_options):
            raise ModelError("Mất kết nối.")

        self._use(monkeypatch, Settings(model_dir=tmp_path), download_model=fetch)
        assert command.main() == 1 and "Mất kết nối." in capsys.readouterr().out

    def test_switched_off(self, monkeypatch, capsys):
        self._use(monkeypatch, Settings(semantic=False))
        assert command.main() == 1 and "đang bị tắt" in capsys.readouterr().out
