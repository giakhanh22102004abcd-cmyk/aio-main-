"""scripts/evaluate.py: bộ câu hỏi có nhãn hợp lệ, phép đo đúng, script chạy được từ đầu đến cuối."""

from __future__ import annotations

import importlib.util
import sys
from types import ModuleType

import pytest

from ai_notebook.config import PROJECT_ROOT


def _load_script(name: str) -> ModuleType:
    """Nạp ``scripts/<name>.py`` theo đường dẫn: thư mục ``scripts`` không phải gói Python."""
    module_name = f"_script_{name}"
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, PROJECT_ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module  # dataclass cần tìm được mô-đun của nó
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def evaluate() -> ModuleType:
    return _load_script("evaluate")


def test_question_file_covers_both_kinds_with_and_without_answers(evaluate):
    questions = evaluate.load_questions().questions
    kinds = {(question.kind, question.answerable) for question in questions}
    assert kinds == {(kind, answerable) for kind in ("section", "search") for answerable in (True, False)}
    asked = [question for question in questions if question.plain]  # hỏi như khi nói chuyện, không có "tìm:"
    assert asked and {question.kind for question in asked} == {"search"}
    assert {question.answerable for question in asked} == {True, False}


def test_plain_questions_must_be_content_questions(evaluate, tmp_path):
    broken = tmp_path / "questions.json"
    broken.write_text(
        '{"variants": {"x": "X"}, "questions": [{"id": "q2", "document": "sample", "kind": "section",'
        ' "variant": "x", "query": "4", "section": null, "plain": true}]}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="q2.*plain"):
        evaluate.load_questions(broken)


def test_question_file_errors_name_the_question(evaluate, tmp_path):
    broken = tmp_path / "questions.json"
    broken.write_text(
        '{"variants": {"x": "X"}, "questions": [{"id": "q1", "document": "sample", "kind": "section",'
        ' "variant": "x", "query": "4"}]}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="q1.*section"):
        evaluate.load_questions(broken)


def test_recall_and_reciprocal_rank_on_a_worked_example(evaluate):
    question = evaluate.Question(id="q", document="sample", kind="search", variant="x", query="q", relevant=("a",))
    result = evaluate.SearchResult(question, ranked=(3, 1, 7), relevant=frozenset({1, 2}))
    assert result.recall() == 0.5
    assert result.reciprocal_rank == 0.5
    assert not result.correct

    nothing = evaluate.SearchResult(question, ranked=(), relevant=frozenset({1}))
    assert (nothing.recall(), nothing.reciprocal_rank) == (0.0, 0.0)

    absent = evaluate.SearchResult(question, ranked=(), relevant=frozenset())
    assert absent.correct


def test_runs_end_to_end_and_rewrites_only_its_own_part(evaluate, tmp_path, capsys):
    output = tmp_path / "BENCHMARK.md"
    output.write_text(
        "# Kết quả đo\n\nBảng tốc độ.\n\n" + evaluate.BLOCK_START + "\nsố liệu cũ\n" + evaluate.BLOCK_END + "\n",
        encoding="utf-8",
    )

    evaluate.main(["--output", str(output)])  # nhãn sai (mục/đoạn không có thật) sẽ ném lỗi ở đây

    text = output.read_text(encoding="utf-8")
    assert text.startswith("# Kết quả đo\n\nBảng tốc độ.\n\n" + evaluate.BLOCK_START)
    assert "số liệu cũ" not in text
    assert text.count(evaluate.BLOCK_START) == text.count(evaluate.BLOCK_END) == 1
    assert "Mở đúng mục (top-1)" in text
    assert f"Recall@{evaluate.K}" in text
    assert "MRR" in text
    assert evaluate.BLOCK_START in capsys.readouterr().out


def test_block_is_appended_when_the_file_has_none(evaluate, tmp_path):
    output = tmp_path / "BENCHMARK.md"
    output.write_text("# Kết quả đo\n", encoding="utf-8")
    block = evaluate.BLOCK_START + "\nmới\n" + evaluate.BLOCK_END
    evaluate.write_block(output, block)
    evaluate.write_block(output, block)  # chạy lại không nhân đôi
    assert output.read_text(encoding="utf-8") == "# Kết quả đo\n\n" + block + "\n"


def test_benchmark_keeps_the_quality_part(evaluate):
    benchmark = _load_script("benchmark")
    assert benchmark.QUALITY_START == evaluate.BLOCK_START
    previous = "# Kết quả đo\n\nbảng cũ\n\n" + benchmark.QUALITY_START + "\nchất lượng\n<!-- evaluate:end -->\n"
    assert benchmark.quality_part(previous) == "\n" + benchmark.QUALITY_START + "\nchất lượng\n<!-- evaluate:end -->\n"
    assert benchmark.quality_part("# Kết quả đo\n") == ""
