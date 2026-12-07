"""Đo chất lượng tìm kiếm của Khánh AI Notebook trên một bộ câu hỏi có nhãn.

Chạy::

    python scripts/evaluate.py                           # in kết quả ra màn hình
    python scripts/evaluate.py --details                 # kèm kết quả của từng câu hỏi
    python scripts/evaluate.py --output docs/BENCHMARK.md

Bộ câu hỏi nằm trong ``scripts/evaluate_questions.json``; mỗi câu ghi sẵn đáp án
đúng. Câu hỏi đi qua ``NotebookService.answer`` — đúng đường đi của một câu hỏi
thật — trên ba tài liệu: tài liệu mẫu trong ``samples/`` và hai tài liệu dựng
bằng mã của bộ kiểm thử (``tests/conftest.py``, cần pytest trong
``requirements-dev.txt``), cùng sổ tay nhân viên mẫu cho các câu hỏi như khi nói
chuyện.

Hai loại câu hỏi, hai cách chấm:

* **Theo tên mục** ("4. Giả mã", "gia ma", "mục 3"): đúng khi ứng dụng mở đúng
  mục ghi trong nhãn. Ứng dụng chỉ mở một mục, nên phép đo là độ chính xác top-1.
* **Theo nội dung** ("tìm: đệ quy"): nhãn là các đoạn văn liên quan. Phép đo là
  Recall@5 (tỉ lệ đoạn liên quan nằm trong 5 kết quả đầu) và MRR (trung bình của
  1/hạng của kết quả liên quan đầu tiên; 0 nếu không có).
* **Hỏi như khi nói chuyện** ("được nghỉ phép bao nhiêu ngày"): chấm như tìm theo
  nội dung, nhưng câu hỏi được gửi nguyên văn, không có "tìm:". Nếu ứng dụng mở
  một mục thay vì đưa ra đoạn văn, câu đó tính là không có kết quả.

Câu hỏi mà tài liệu không có đáp án được chấm riêng: đúng khi ứng dụng không mở
mục nào (theo tên mục) hoặc không trả về đoạn nào (theo nội dung).

Với ``--output``, kết quả được ghi vào giữa hai dấu mốc ``<!-- evaluate:start -->``
và ``<!-- evaluate:end -->`` của tệp; phần còn lại của tệp (bảng tốc độ của
``scripts/benchmark.py``) giữ nguyên.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from types import ModuleType

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ai_notebook.config import Settings  # noqa: E402
from ai_notebook.models import AnswerKind, SearchHit  # noqa: E402
from ai_notebook.pdf import PdfDocument, collect_passages, detect_headings, primary_headings  # noqa: E402
from ai_notebook.pdf.search import ELLIPSIS, MAX_HITS, Passage, make_excerpt  # noqa: E402
from ai_notebook.services import NotebookService  # noqa: E402

QUESTIONS_FILE = Path(__file__).with_name("evaluate_questions.json")
#: Ranh giới phần kết quả trong tệp Markdown; ``scripts/benchmark.py`` giữ nguyên phần này.
BLOCK_START = "<!-- evaluate:start -->"
BLOCK_END = "<!-- evaluate:end -->"
#: Recall@k tính trên k kết quả đầu: bằng số kết quả tối đa ứng dụng trả về.
K = MAX_HITS
#: Câu hỏi theo nội dung được gửi kèm tiền tố này, như người dùng gõ trong ô hỏi.
SEARCH_PREFIX = "tìm: "

SECTION = "section"
SEARCH = "search"

#: Tên hiển thị của các tài liệu, theo khoá dùng trong tệp câu hỏi.
DOCUMENT_NAMES = {
    "sample": "Tài liệu mẫu `samples/binary-search-algorithm.pdf` (tiếng Việt)",
    "synthetic": "`build_synthetic_pdf` trong `tests/conftest.py` (tiếng Anh, mục cấp I/I.1, hình, khung mã, ghi chú)",
    "toc": "`build_toc_pdf` trong `tests/conftest.py` (có trang mục lục)",
    "handbook": "Tài liệu mẫu `samples/so-tay-nhan-vien-mau.pdf` (sổ tay nhân viên của một công ty hư cấu, tiếng Việt)",
}


# --------------------------------------------------------------------------- #
# Bộ câu hỏi
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Question:
    id: str
    #: Khoá của tài liệu trong ``DOCUMENT_NAMES``.
    document: str
    #: ``"section"`` (theo tên mục) hoặc ``"search"`` (theo nội dung).
    kind: str
    #: Kiểu câu hỏi (không dấu, gõ sai…), khoá trong mục ``variants`` của tệp câu hỏi.
    variant: str
    query: str
    #: Theo tên mục: tiêu đề phải mở; ``None`` nếu tài liệu không có mục như vậy.
    section: str | None = None
    #: Theo nội dung: mỗi phần tử là một trích đoạn chỉ có trong đúng một đoạn liên quan.
    relevant: tuple[str, ...] = ()
    #: Theo nội dung: gửi nguyên văn như khi nói chuyện, không thêm tiền tố "tìm:".
    plain: bool = False

    @property
    def answerable(self) -> bool:
        """Tài liệu có đáp án cho câu hỏi này."""
        return self.section is not None if self.kind == SECTION else bool(self.relevant)


@dataclass(frozen=True)
class QuestionSet:
    #: Kiểu câu hỏi → tên hiển thị.
    variants: dict[str, str]
    questions: tuple[Question, ...]


def load_questions(path: Path = QUESTIONS_FILE) -> QuestionSet:
    """Đọc và kiểm tra tệp câu hỏi; sai cấu trúc thì ném ``ValueError`` nêu rõ câu nào."""
    data = json.loads(path.read_text(encoding="utf-8"))
    variants = dict(data["variants"])
    questions: list[Question] = []
    seen: set[str] = set()
    for item in data["questions"]:
        question = Question(
            id=item["id"],
            document=item["document"],
            kind=item["kind"],
            variant=item["variant"],
            query=item["query"],
            section=item.get("section"),
            relevant=tuple(item.get("relevant", ())),
            plain=bool(item.get("plain", False)),
        )
        problem = ""
        if question.id in seen:
            problem = "trùng mã câu hỏi"
        elif question.document not in DOCUMENT_NAMES:
            problem = f"không có tài liệu “{question.document}”"
        elif question.variant not in variants:
            problem = f"kiểu “{question.variant}” chưa khai báo trong 'variants'"
        elif question.kind == SECTION and "section" not in item:
            problem = "thiếu 'section' (ghi null nếu tài liệu không có mục này)"
        elif question.kind == SEARCH and "relevant" not in item:
            problem = "thiếu 'relevant' (ghi [] nếu tài liệu không có đoạn nào)"
        elif question.kind not in (SECTION, SEARCH):
            problem = f"loại “{question.kind}” không hợp lệ"
        elif question.plain and question.kind != SEARCH:
            problem = "'plain' chỉ dùng cho câu hỏi theo nội dung"
        if problem:
            raise ValueError(f"{path.name}, câu {question.id}: {problem}")
        seen.add(question.id)
        questions.append(question)
    return QuestionSet(variants=variants, questions=tuple(questions))


# --------------------------------------------------------------------------- #
# Tài liệu và nhãn
# --------------------------------------------------------------------------- #


def build_documents(directory: Path) -> dict[str, Path]:
    """Dựng (hoặc tìm) các tài liệu của bộ câu hỏi, theo khoá trong ``DOCUMENT_NAMES``."""
    builders = _test_builders()
    return {
        "sample": Settings().sample_pdf,
        "synthetic": builders.build_synthetic_pdf(directory / "synthetic.pdf"),
        "toc": builders.build_toc_pdf(directory / "with-toc.pdf"),
        "handbook": Settings().handbook_pdf,
    }


def _test_builders() -> ModuleType:
    """``tests/conftest.py``, nạp theo đường dẫn tệp.

    Không ``import tests.conftest``: có môi trường Python cài sẵn một gói tên
    ``tests`` (do thư viện khác đóng gói nhầm), và gói đó sẽ được nạp thay.
    """
    path = PROJECT_ROOT / "tests" / "conftest.py"
    spec = importlib.util.spec_from_file_location("_evaluate_conftest", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True)
class Corpus:
    """Những gì cần để chấm trên một tài liệu: tên các mục và các đoạn mà chỉ mục tìm kiếm dùng."""

    page_count: int
    titles: tuple[str, ...]
    passages: tuple[Passage, ...]
    #: Văn bản từng đoạn ở dạng trích đoạn hiển thị: gộp khoảng trắng, bỏ dấu đầu dòng.
    flat: tuple[str, ...]

    @classmethod
    def load(cls, pdf: Path, settings: Settings) -> Corpus:
        with PdfDocument(pdf, reflow=settings.reflow_paragraphs) as doc:
            headings = detect_headings(doc)
            passages = tuple(collect_passages(doc, headings))
            page_count = doc.page_count
        return cls(
            page_count=page_count,
            titles=tuple(heading.title for heading in primary_headings(headings)),
            passages=passages,
            flat=tuple(make_excerpt(passage.text, (), max_chars=sys.maxsize)[0] for passage in passages),
        )

    def check_section(self, question: Question) -> None:
        """Nhãn phải là tên một mục có thật, để lỗi trong nhãn không bị tính thành lỗi của ứng dụng."""
        if question.section is not None and question.section not in self.titles:
            raise ValueError(f"câu {question.id}: tài liệu không có mục “{question.section}”")

    def resolve(self, question: Question) -> frozenset[int]:
        """Vị trí các đoạn liên quan; mỗi trích đoạn của nhãn phải khớp đúng một đoạn."""
        positions: set[int] = set()
        for needle in question.relevant:
            wanted = _flatten(needle)
            found = [position for position, text in enumerate(self.flat) if wanted in text]
            if len(found) != 1:
                raise ValueError(f"câu {question.id}: trích đoạn “{needle}” khớp {len(found)} đoạn, cần đúng 1")
            positions.add(found[0])
        return frozenset(positions)

    def locate(self, hits: Sequence[SearchHit]) -> tuple[int, ...]:
        """Vị trí đoạn của từng kết quả tìm kiếm, theo thứ tự trả về.

        Trích đoạn của đoạn ngắn chính là cả đoạn; đoạn dài bị cắt bớt và có dấu
        "…" ở đầu cắt. Hai đoạn giống hệt nhau ("Ví dụ:") được gán lần lượt.
        """
        positions: list[int] = []
        for hit in hits:
            core = hit.text.removeprefix(ELLIPSIS + " ").removesuffix(" " + ELLIPSIS)
            cut = core != hit.text
            position = next(
                (
                    index
                    for index, passage in enumerate(self.passages)
                    if index not in positions
                    and passage.page == hit.page
                    and passage.section == hit.section
                    and (core in self.flat[index] if cut else core == self.flat[index])
                ),
                None,
            )
            if position is None:
                raise ValueError(f"không xác định được đoạn của kết quả “{hit.text[:60]}” (trang {hit.page})")
            positions.append(position)
        return tuple(positions)


def _flatten(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


# --------------------------------------------------------------------------- #
# Chấm
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class SectionResult:
    question: Question
    #: Tiêu đề của mục ứng dụng đã mở; ``None`` nếu không mở mục nào.
    opened: str | None
    #: Loại câu trả lời của ứng dụng, để giải thích khi sai.
    answer_kind: AnswerKind
    #: Số đoạn trả về khi ứng dụng chuyển sang tìm theo nội dung.
    hit_count: int = 0

    @property
    def correct(self) -> bool:
        return self.opened == self.question.section


@dataclass(frozen=True)
class SearchResult:
    question: Question
    #: Vị trí đoạn của các kết quả, theo thứ tự ứng dụng trả về.
    ranked: tuple[int, ...]
    #: Vị trí các đoạn liên quan theo nhãn.
    relevant: frozenset[int]
    #: Tiêu đề của mục ứng dụng đã mở thay vì đưa ra đoạn văn (chỉ với câu hỏi gửi nguyên văn).
    opened: str | None = None

    def recall(self, k: int = K) -> float:
        """Tỉ lệ đoạn liên quan có trong ``k`` kết quả đầu (0 nếu câu hỏi không có đoạn liên quan)."""
        if not self.relevant:
            return 0.0
        return len(self.relevant.intersection(self.ranked[:k])) / len(self.relevant)

    @property
    def first_relevant_rank(self) -> int | None:
        """Hạng (từ 1) của kết quả liên quan đầu tiên, hoặc ``None``."""
        return next((rank for rank, index in enumerate(self.ranked, start=1) if index in self.relevant), None)

    @property
    def reciprocal_rank(self) -> float:
        rank = self.first_relevant_rank
        return 1 / rank if rank else 0.0

    @property
    def correct(self) -> bool:
        """Mọi đoạn liên quan nằm trong ``K`` kết quả đầu và kết quả đầu tiên là đoạn liên quan."""
        if not self.relevant:  # tài liệu không có đáp án: đúng khi không trả về đoạn nào
            return not self.ranked
        return self.recall() == 1.0 and self.first_relevant_rank == 1


Result = SectionResult | SearchResult


def evaluate(questions: Sequence[Question], documents: Mapping[str, Path], work_dir: Path) -> list[Result]:
    """Hỏi từng câu qua ``NotebookService.answer`` và chấm theo nhãn."""
    settings = Settings(runtime_dir=work_dir / "runtime")
    service = NotebookService(settings)
    image_dir = work_dir / "images"
    corpora: dict[str, Corpus] = {}
    results: list[Result] = []
    for question in questions:
        pdf = documents[question.document]
        if question.document not in corpora:
            corpora[question.document] = Corpus.load(pdf, settings)
        corpus = corpora[question.document]

        if question.kind == SECTION:
            corpus.check_section(question)
            answer = service.answer(pdf, question.query, image_dir)
            opened = answer.section.title if answer.kind is AnswerKind.SECTION and answer.section else None
            results.append(SectionResult(question, opened, answer.kind, len(answer.hits)))
        else:
            relevant = corpus.resolve(question)
            query = question.query if question.plain else SEARCH_PREFIX + question.query
            answer = service.answer(pdf, query, image_dir)
            opened = answer.section.title if answer.kind is AnswerKind.SECTION and answer.section else None
            results.append(SearchResult(question, corpus.locate(answer.hits), relevant, opened))
    return results


def describe_corpora(documents: Mapping[str, Path]) -> list[str]:
    """Một dòng mô tả cho mỗi tài liệu: số trang, số mục, số đoạn văn."""
    settings = Settings()
    lines = []
    for key, pdf in documents.items():
        corpus = Corpus.load(pdf, settings)
        lines.append(
            f"{DOCUMENT_NAMES[key]}: {corpus.page_count} trang, {len(corpus.titles)} mục, "
            f"{len(corpus.passages)} đoạn văn."
        )
    return lines


# --------------------------------------------------------------------------- #
# Báo cáo
# --------------------------------------------------------------------------- #


def _decimal(value: float, places: int = 3) -> str:
    """Số thập phân viết kiểu Việt Nam như phần còn lại của tài liệu: "0,812"."""
    return f"{value:.{places}f}".replace(".", ",")


def _ratio(correct: int, total: int) -> str:
    if not total:
        return "—"
    return f"{correct}/{total} = {_decimal(100 * correct / total, 1)} %"


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _split(results: Sequence[Result]) -> tuple[list[SectionResult], list[SearchResult]]:
    sections = [result for result in results if isinstance(result, SectionResult)]
    searches = [result for result in results if isinstance(result, SearchResult)]
    return sections, searches


def _quote(text: str) -> str:
    """Câu hỏi đặt trong ô bảng Markdown: dấu ``|`` phải được thoát."""
    return "`" + text.replace("|", "\\|") + "`"


def _explain(result: Result) -> str:
    """Kết quả của một câu hỏi, viết thành câu ngắn."""
    question = result.question
    if isinstance(result, SectionResult):
        if result.opened is not None:
            got = f"mở “{result.opened}”"
        elif result.answer_kind is AnswerKind.SEARCH:
            got = f"không mở mục nào, chuyển sang tìm theo nội dung ({result.hit_count} đoạn)"
        else:
            got = "không mở mục nào"
        wanted = f"“{question.section}”" if question.section else "không mở mục nào"
        return f"cần {wanted}; ứng dụng {got}"
    if result.opened is not None:
        wanted = "không có kết quả" if not result.relevant else f"{len(result.relevant)} đoạn liên quan"
        return f"cần: {wanted}; ứng dụng mở mục “{result.opened}” thay vì đưa ra đoạn văn"
    if not result.relevant:
        return "cần: không có kết quả; ứng dụng " + (
            f"trả về {len(result.ranked)} đoạn" if result.ranked else "không trả về đoạn nào"
        )
    found = len(result.relevant.intersection(result.ranked[:K]))
    rank = result.first_relevant_rank
    position = f"kết quả liên quan đầu tiên ở hạng {rank}" if rank else "không có kết quả liên quan"
    return f"{found}/{len(result.relevant)} đoạn liên quan trong {len(result.ranked)} kết quả; {position}"


def render(question_set: QuestionSet, results: Sequence[Result], corpora: Sequence[str], today: date) -> str:
    """Phần Markdown ghi vào ``docs/BENCHMARK.md``, kể cả hai dấu mốc."""
    sections, searches = _split(results)
    named_sections = [result for result in sections if result.question.answerable]
    named_searches = [result for result in searches if result.question.answerable]
    typed = [result for result in named_searches if not result.question.plain]
    asked = [result for result in named_searches if result.question.plain]
    absent_sections = [result for result in sections if not result.question.answerable]
    absent_typed = [result for result in searches if not result.question.answerable and not result.question.plain]
    absent_asked = [result for result in searches if not result.question.answerable and result.question.plain]
    section_correct = sum(result.correct for result in named_sections)
    variants = question_set.variants

    lines = [
        BLOCK_START,
        "## Chất lượng tìm kiếm",
        "",
        f"Sinh bởi `python scripts/evaluate.py --output docs/BENCHMARK.md` ngày {today.isoformat()}, trên "
        f"{len(results)} câu hỏi có nhãn trong `scripts/evaluate_questions.json`.",
        "",
        "| Phép đo | Số câu | Kết quả |",
        "| --- | ---: | ---: |",
        f"| Mở đúng mục (top-1), câu hỏi theo tên mục | {len(named_sections)} | "
        f"{_ratio(section_correct, len(named_sections))} |",
        f"| Recall@{K}, tìm theo nội dung (gõ “{SEARCH_PREFIX.strip()}”) | {len(typed)} | "
        f"{_decimal(_mean([result.recall() for result in typed]))} |",
        f"| MRR, tìm theo nội dung (gõ “{SEARCH_PREFIX.strip()}”) | {len(typed)} | "
        f"{_decimal(_mean([result.reciprocal_rank for result in typed]))} |",
    ]
    if asked:
        lines += [
            f"| Recall@{K}, hỏi như khi nói chuyện | {len(asked)} | "
            f"{_decimal(_mean([result.recall() for result in asked]))} |",
            f"| MRR, hỏi như khi nói chuyện | {len(asked)} | "
            f"{_decimal(_mean([result.reciprocal_rank for result in asked]))} |",
            f"| Hỏi như khi nói chuyện: có kết quả liên quan trong {K} kết quả đầu | {len(asked)} | "
            f"{_ratio(sum(result.first_relevant_rank is not None for result in asked), len(asked))} |",
        ]
    lines += [
        f"| Tên mục không có trong tài liệu: không mở nhầm mục | {len(absent_sections)} | "
        f"{_ratio(sum(result.correct for result in absent_sections), len(absent_sections))} |",
        f"| Nội dung không có trong tài liệu: không trả về đoạn nào | {len(absent_typed)} | "
        f"{_ratio(sum(result.correct for result in absent_typed), len(absent_typed))} |",
    ]
    if absent_asked:
        lines.append(
            f"| Hỏi như khi nói chuyện, tài liệu không có đáp án: không trả về đoạn nào | {len(absent_asked)} | "
            f"{_ratio(sum(result.correct for result in absent_asked), len(absent_asked))} |"
        )
    lines += [
        "",
        "### Theo kiểu câu hỏi",
        "",
        "| Câu hỏi theo tên mục | Số câu | Mở đúng mục |",
        "| --- | ---: | ---: |",
    ]
    for variant, group in _by_variant(named_sections):
        lines.append(
            f"| {variants[variant]} | {len(group)} | {_ratio(sum(result.correct for result in group), len(group))} |"
        )
    lines += [
        "",
        f"| Tìm theo nội dung | Số câu | Recall@{K} | MRR | Không có kết quả |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for variant, group in _by_variant(named_searches):
        recall = _decimal(_mean([result.recall() for result in group]))
        mrr = _decimal(_mean([result.reciprocal_rank for result in group]))
        empty = sum(not result.ranked for result in group)
        lines.append(f"| {variants[variant]} | {len(group)} | {recall} | {mrr} | {empty} |")

    misses = [result for result in results if not result.correct]
    search_misses = [result for result in named_searches if not result.correct]
    empty = sum(not result.ranked for result in search_misses)
    partial = sum(result.first_relevant_rank == 1 for result in search_misses)
    lines += [
        "",
        "### Các câu chưa đạt",
        "",
        "Câu theo tên mục: mở sai mục. Câu theo nội dung: thiếu đoạn liên quan trong "
        f"{K} kết quả đầu, hoặc kết quả đầu tiên không liên quan. Trong {len(search_misses)} câu theo nội dung "
        f"chưa đạt, {empty} câu không nhận được kết quả nào, {partial} câu có kết quả đầu tiên đúng nhưng thiếu "
        f"đoạn liên quan khác, {len(search_misses) - empty - partial} câu có kết quả đầu tiên không liên quan.",
        "",
        "| Mã | Kiểu | Câu hỏi | Kết quả |",
        "| --- | --- | --- | --- |",
    ]
    lines += [
        f"| {result.question.id} | {variants[result.question.variant]} | {_quote(result.question.query)} "
        f"| {_explain(result)} |"
        for result in misses
    ]
    if not misses:
        lines.append("| — | — | — | Mọi câu đều đạt. |")

    lines += [
        "",
        "### Cách đo",
        "",
        "- Mỗi câu hỏi đi qua `NotebookService.answer`, như khi người dùng gõ trong ô hỏi. "
        f"Câu theo nội dung được gửi kèm tiền tố “{SEARCH_PREFIX.strip()}”; câu hỏi như khi nói chuyện được gửi "
        "nguyên văn, và nếu ứng dụng mở một mục thay vì đưa ra đoạn văn thì câu đó tính là không có kết quả.",
        "- Theo tên mục: đúng khi ứng dụng mở đúng mục ghi trong nhãn (ứng dụng chỉ mở một mục, nên đây là top-1).",
        f"- Theo nội dung: nhãn là các đoạn văn liên quan. Recall@{K} là tỉ lệ đoạn liên quan nằm trong {K} kết quả "
        "đầu (ứng dụng trả về tối đa "
        f"{MAX_HITS}); MRR là trung bình của 1/hạng của kết quả liên quan đầu tiên, 0 nếu không có. "
        "Cả hai lấy trung bình trên các câu có đáp án.",
        "- Đoạn liên quan là đoạn nêu trực tiếp điều câu hỏi cần, kể cả khi không lặp lại từ khoá; với bài tập và "
        "khung ghi chú, tính cả dòng tên bài/tên khung lẫn đoạn đề bài, không tính ví dụ.",
        "- Tài liệu:",
    ]
    lines += [f"  - {line}" for line in corpora]
    lines += [
        "",
        "### Giới hạn",
        "",
        f"- Bộ câu hỏi nhỏ ({len(results)} câu): với {len(named_sections)} câu theo tên mục, mỗi câu sai làm độ chính "
        f"xác giảm {_decimal(100 / len(named_sections), 1)} điểm phần trăm. Con số chỉ cho thấy xu hướng, "
        "chưa đủ để so sánh hai phiên bản chênh nhau ít.",
        "- Các PDF đều do dự án tự dựng, ngắn và bố cục sạch; chưa đo trên tài liệu thật đa dạng "
        "(giáo trình dài, bản quét, nhiều cột, bảng biểu).",
        "- Nhãn do chính phía phát triển ứng dụng soạn, một lượt, không có người chấm độc lập. Câu hỏi được viết khi "
        "đã biết nội dung tài liệu nên phần lớn dùng đúng từ ngữ của văn bản. Các kiểu “gõ sai một chữ cái” và "
        "“diễn đạt khác văn bản” được đưa vào dù biết trước là điểm yếu của so khớp theo từ.",
        "- Nhóm “hỏi như khi nói chuyện” (trên sổ tay nhân viên mẫu) được thêm ngày 2026-12-07, sau khi dùng thử "
        "thấy câu hỏi dài không ra kết quả. Câu hỏi và nhãn được viết một lượt trước khi sửa phần tìm kiếm và "
        "giữ nguyên sau đó; người viết đã biết nội dung sổ tay.",
        "",
        "Chạy lại: `python scripts/evaluate.py --details` để xem kết quả từng câu; "
        "thêm `--output docs/BENCHMARK.md` để ghi lại phần này.",
        BLOCK_END,
    ]
    return "\n".join(lines)


def _by_variant(results: Sequence[Result]) -> list[tuple[str, list[Result]]]:
    """Gom kết quả theo kiểu câu hỏi, giữ thứ tự xuất hiện đầu tiên của mỗi kiểu."""
    groups: dict[str, list[Result]] = {}
    for result in results:
        groups.setdefault(result.question.variant, []).append(result)
    return list(groups.items())


def render_details(question_set: QuestionSet, results: Sequence[Result]) -> str:
    """Bảng kết quả của từng câu hỏi (chỉ in ra màn hình)."""
    lines = ["| Mã | Đạt | Tài liệu | Kiểu | Câu hỏi | Kết quả |", "| --- | --- | --- | --- | --- | --- |"]
    for result in results:
        question = result.question
        mark = "✓" if result.correct else "✗"
        lines.append(
            f"| {question.id} | {mark} | {question.document} | {question_set.variants[question.variant]} "
            f"| {_quote(question.query)} | {_explain(result)} |"
        )
    return "\n".join(lines)


def write_block(path: Path, block: str) -> None:
    """Ghi ``block`` vào ``path``: thay phần giữa hai dấu mốc nếu đã có, nếu chưa thì thêm vào cuối tệp."""
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    start, end = text.find(BLOCK_START), text.find(BLOCK_END)
    if start != -1 and end > start:
        text = text[:start] + block + text[end + len(BLOCK_END) :]
    else:
        text = (text.rstrip("\n") + "\n\n" if text.strip() else "") + block + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--questions", type=Path, default=QUESTIONS_FILE, help="tệp câu hỏi có nhãn (JSON)")
    parser.add_argument("--details", action="store_true", help="in thêm kết quả của từng câu hỏi")
    parser.add_argument("--output", type=Path, help="ghi kết quả vào tệp Markdown này, giữa hai dấu mốc")
    arguments = parser.parse_args(argv)

    question_set = load_questions(arguments.questions)
    with tempfile.TemporaryDirectory() as temporary:
        work_dir = Path(temporary)
        documents = build_documents(work_dir)
        results = evaluate(question_set.questions, documents, work_dir)
        corpora = describe_corpora(documents)

    block = render(question_set, results, corpora, date.today())
    if arguments.output:
        write_block(arguments.output, block)
    print(block)
    if arguments.details:
        print()
        print(render_details(question_set, results))


if __name__ == "__main__":
    # Có chữ tiếng Việt cả trong --help: luôn in bằng UTF-8, kể cả khi đầu ra bị
    # chuyển hướng trên Windows (khi đó Python mặc định dùng bảng mã của hệ thống).
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
