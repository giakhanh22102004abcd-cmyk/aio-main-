"""Đo tìm kiếm trên XQuAD-vi: 1.190 câu hỏi tiếng Việt do người khác viết và gán đáp án.

Chạy::

    python scripts/evaluate_xquad.py                           # in kết quả
    python scripts/evaluate_xquad.py --output docs/BENCHMARK.md

XQuAD (Artetxe và cộng sự, 2020; CC BY-SA 4.0) gồm 240 đoạn văn từ 48 bài Wikipedia,
dịch bởi người dịch chuyên nghiệp. Tệp được tải từ GitHub về ``runtime/data/``, ghim
đúng một phiên bản và kiểm tra mã SHA-256; kho mã này không chứa dữ liệu đó.

Bộ câu hỏi được chia đôi theo bài:

* **nửa chẵn** (24 bài, 612 câu) dùng để chọn trọng số và ngưỡng;
* **nửa lẻ** (24 bài, 578 câu) chỉ để đo. Đây là nửa được báo cáo.

120 đoạn của nửa đang đo được coi là một tài liệu dài; câu hỏi tính là đúng khi tìm ra
đoạn chứa đáp án. Mỗi câu được hỏi ba lần: nguyên văn, gõ không dấu, và gõ sai một chữ.
Để đo việc nhận ra câu không có đáp án, câu hỏi được hỏi lại trên cùng tài liệu đã bỏ đi
đoạn chứa đáp án của nó: các đoạn cùng bài vẫn còn, nên câu hỏi vẫn "đúng chủ đề".
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import random
import sys
import time
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ai_notebook.config import get_settings  # noqa: E402
from ai_notebook.pdf.search import MAX_HITS, Findings, Passage, SearchIndex, make_excerpt  # noqa: E402
from ai_notebook.pdf.spelling import Speller  # noqa: E402
from ai_notebook.pdf.text import remove_accents  # noqa: E402
from ai_notebook.pdf.words import nfc, words  # noqa: E402
from ai_notebook.semantic import hybrid, shared_engine  # noqa: E402
from ai_notebook.semantic.vectors import VectorIndex  # noqa: E402

DATA_REVISION = "7d30520c717524000f0d9d2f9c10a069acd9d285"
DATA_URL = f"https://raw.githubusercontent.com/google-deepmind/xquad/{DATA_REVISION}/xquad.vi.json"
DATA_SHA256 = "f619a1eb11fb42d3ab0834259e488a65f585447ef6154437bfb7199d85161a04"

BLOCK_START = "<!-- xquad:start -->"
BLOCK_END = "<!-- xquad:end -->"
BASELINE_FILE = Path(__file__).with_name("evaluate_baseline.json")

FORMS = {"typed": "Nguyên văn", "plain": "Gõ không dấu", "slip": "Gõ sai một chữ"}
MODES = {"words": "Chỉ so chữ", "meaning": "Chữ + nghĩa"}


@dataclass(frozen=True)
class Question:
    text: str
    #: Vị trí đoạn chứa đáp án trong ``Half.passages``.
    answer: int


@dataclass(frozen=True)
class Half:
    passages: tuple[Passage, ...]
    questions: tuple[Question, ...]
    #: Đoạn thứ i thuộc bài nào.
    articles: tuple[int, ...]


def load_half(odd: bool) -> Half:
    """Nửa lẻ (``odd``) hoặc nửa chẵn của XQuAD-vi."""
    articles = json.loads(_data_file().read_text(encoding="utf-8"))["data"]
    passages: list[Passage] = []
    questions: list[Question] = []
    belongs: list[int] = []
    for number, article in enumerate(articles[int(odd) :: 2]):
        for paragraph in article["paragraphs"]:
            questions += [Question(nfc(item["question"]), len(passages)) for item in paragraph["qas"]]
            passages.append(Passage(nfc(paragraph["context"]), page=len(passages) + 1))
            belongs.append(number)
    return Half(tuple(passages), tuple(questions), tuple(belongs))


def _data_file() -> Path:
    path = get_settings().runtime_dir / "data" / "xquad.vi.json"
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(DATA_URL, timeout=60) as response:
            path.write_bytes(response.read())
    if hashlib.sha256(path.read_bytes()).hexdigest() != DATA_SHA256:
        path.unlink()
        raise SystemExit("Tệp XQuAD tải về không khớp mã kiểm tra nên đã bị xoá. Hãy chạy lại.")
    return path


def slip(text: str, chance: random.Random) -> str:
    """``text`` với một từ gõ sai: đảo hai chữ, thiếu một chữ hoặc lặp một chữ."""
    parts = text.split(" ")
    long = [index for index, part in enumerate(parts) if len(part) >= 4 and part.isalpha()]
    if not long:
        return text
    index = chance.choice(long)
    word, at = parts[index], chance.randrange(1, len(parts[index]) - 1)
    parts[index] = chance.choice(
        [
            word[:at] + word[at + 1] + word[at] + word[at + 2 :],
            word[:at] + word[at + 1 :],
            word[:at] + word[at] + word[at:],
        ]
    )
    return " ".join(parts)


class RememberingEncoder:
    """Nhớ vectơ theo câu: đo trên 120 biến thể của cùng một tài liệu mà không mã hoá lại."""

    def __init__(self, encoder) -> None:
        self._encoder, self._known = encoder, {}

    def encode_query(self, text: str):
        return self._encoder.encode_query(text)

    def encode_passages(self, texts, report=None):
        import numpy as np

        new = [text for text in dict.fromkeys(texts) if text not in self._known]
        if new:
            self._known.update(zip(new, self._encoder.encode_passages(new), strict=True))
        return np.stack([self._known[text] for text in texts])


class LiteralIndex(SearchIndex):
    """Chỉ mục không trả dấu, không sửa chữ gõ sai: để đo xem hai việc đó đáng bao nhiêu."""

    def correct(self, query: str) -> str:
        return nfc(query)


class Searcher:
    """Một cách tìm trên một tài liệu; ``spelling=False`` thì tìm đúng chữ đã gõ."""

    def __init__(self, passages: Sequence[Passage], encoder=None, *, spelling: bool = True) -> None:
        self.index = SearchIndex(passages) if spelling else LiteralIndex(passages)
        self.encoder = encoder
        self.vectors = VectorIndex(passages, encoder) if encoder is not None else None

    def find(self, query: str) -> Findings:
        if self.vectors is None:
            return self.index.find(query, strict=False)
        return hybrid.find(self.index, self.vectors, self.encoder, query)


def ranks(half: Half, searcher: Searcher, queries: Sequence[str]) -> list[int]:
    """Hạng (từ 1) của đoạn chứa đáp án; 0 nếu không nằm trong các kết quả đầu."""
    found = []
    for question, query in zip(half.questions, queries, strict=True):
        pages = [hit.page - 1 for hit in searcher.find(query).hits]
        found.append(pages.index(question.answer) + 1 if question.answer in pages else 0)
    return found


def ranks_by_meaning(half: Half, searcher: Searcher, queries: Sequence[str]) -> list[int]:
    """Như ``ranks`` nhưng chỉ xếp theo vectơ, không cộng điểm chữ."""
    found = []
    for question, query in zip(half.questions, queries, strict=True):
        similarities = searcher.vectors.match(searcher.encoder.encode_query(searcher.index.correct(query))).passages
        rank = 1 + int((similarities > similarities[question.answer]).sum())
        found.append(rank if rank <= MAX_HITS else 0)
    return found


def scores(found: Sequence[int]) -> tuple[float, float, float]:
    """(đứng đầu, trong 5 kết quả đầu, MRR)."""
    total = len(found)
    return (
        sum(rank == 1 for rank in found) / total,
        sum(rank > 0 for rank in found) / total,
        sum(1 / rank for rank in found if rank) / total,
    )


def sureness(half: Half, encoder) -> tuple[float, float]:
    """(phần câu có đáp án mà ứng dụng chắc, phần câu không có đáp án mà ứng dụng nhận ra)."""
    whole = Searcher(half.passages, encoder)
    kept = sum(whole.find(question.text).sure for question in half.questions)
    noticed = 0
    for removed in range(len(half.passages)):
        asked = [question for question in half.questions if question.answer == removed]
        rest = Searcher([*half.passages[:removed], *half.passages[removed + 1 :]], encoder)
        noticed += sum(not rest.find(question.text).sure for question in asked)
    return kept / len(half.questions), noticed / len(half.questions)


def restored(half: Half, *, by_article: bool) -> float:
    """Phần chữ được trả đúng dấu khi bỏ hết dấu của câu hỏi.

    ``by_article``: mỗi bài (5 đoạn) là một tài liệu riêng, thay vì gộp cả nửa làm một.
    """
    spellers: dict[int, Speller] = {}
    right = total = 0
    for question in half.questions:
        article = half.articles[question.answer] if by_article else -1
        if article not in spellers:
            texts = [
                p.text
                for p, number in zip(half.passages, half.articles, strict=True)
                if number == article or not by_article
            ]
            spellers[article] = Speller(texts)
        wanted = [word.surface for word in words(question.text)]
        got = [word.surface for word in words(spellers[article].correct(remove_accents(question.text)))]
        right += sum(a == b for a, b in zip(wanted, got, strict=False))
        total += len(wanted)
    return right / total


def _number(value: float) -> str:
    return f"{value:.3f}".replace(".", ",")


def _percent(value: float) -> str:
    return f"{100 * value:.1f} %".replace(".", ",")


def report(half: Half, encoders: dict[str, object | None], baseline: dict[str, list[float]]) -> str:
    """Chạy mọi phép đo và viết thành phần Markdown của ``docs/BENCHMARK.md``."""
    chance = random.Random(5)
    forms = {
        "typed": [question.text for question in half.questions],
        "plain": [remove_accents(question.text) for question in half.questions],
        "slip": [slip(question.text, chance) for question in half.questions],
    }
    lines = [
        BLOCK_START,
        "## Đối chiếu trên bộ câu hỏi công khai (XQuAD-vi)",
        "",
        f"Sinh bởi `python scripts/evaluate_xquad.py --output docs/BENCHMARK.md` ngày {date.today().isoformat()}.",
        "",
        f"{len(half.questions)} câu hỏi do người khác viết, trên {len(half.passages)} đoạn văn Wikipedia dài "
        f"(trung bình {sum(len(p.text.split()) for p in half.passages) // len(half.passages)} từ) gộp thành một tài "
        "liệu. Đây là nửa lẻ của bộ dữ liệu, không dùng để chọn trọng số hay ngưỡng.",
        "",
        f"| Câu hỏi | Cách tìm | Đoạn đúng đứng đầu | Trong {MAX_HITS} kết quả đầu | MRR |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for form, queries in forms.items():
        if form in baseline:
            lines.append(_row(FORMS[form], "Bản trước", baseline[form]))
        for mode, encoder in encoders.items():
            lines.append(_row(FORMS[form], MODES[mode], scores(ranks(half, Searcher(half.passages, encoder), queries))))
    if encoders.get("meaning") is not None:
        lines += without_parts(half, encoders["meaning"], forms)
    whole, short = restored(half, by_article=False), restored(half, by_article=True)
    lines += [
        "",
        f"Trả dấu cho câu hỏi đã bỏ hết dấu: đúng {_percent(whole)} số chữ khi cả {len(half.passages)} đoạn là một tài "
        f"liệu, {_percent(short)} khi mỗi bài chỉ có 5 đoạn là một tài liệu riêng.",
    ]
    lines += [
        "",
        "Nhận ra câu không có đáp án, khi bỏ đoạn chứa đáp án khỏi tài liệu nhưng giữ các đoạn cùng bài:",
        "",
        "| Cách tìm | Có đáp án: ứng dụng chắc | Không có đáp án: ứng dụng nói không chắc |",
        "| --- | ---: | ---: |",
    ]
    for mode, encoder in encoders.items():
        kept, noticed = sureness(half, encoder)
        lines.append(f"| {MODES[mode]} | {_percent(kept)} | {_percent(noticed)} |")
    return "\n".join(lines)


def without_parts(half: Half, encoder, forms: dict[str, list[str]]) -> list[str]:
    """Bảng "bỏ từng phần": phần nào đáng bao nhiêu, đo bằng tỉ lệ đoạn đúng đứng đầu."""
    whole, literal = Searcher(half.passages, encoder), Searcher(half.passages, encoder, spelling=False)
    rows = {
        "Đủ các phần": (ranks, whole),
        "Bỏ trả dấu và sửa chữ": (ranks, literal),
        "Bỏ điểm chữ, chỉ so nghĩa": (ranks_by_meaning, whole),
        "Bỏ cả hai": (ranks_by_meaning, literal),
    }
    lines = [
        "",
        "Bỏ từng phần khỏi cách “Chữ + nghĩa” để thấy phần đó đáng bao nhiêu (tỉ lệ đoạn đúng đứng đầu):",
        "",
        "| | " + " | ".join(FORMS[form] for form in forms) + " |",
        "| --- |" + " ---: |" * len(forms),
    ]
    for name, (rank, searcher) in rows.items():
        values = [_percent(scores(rank(half, searcher, queries))[0]) for queries in forms.values()]
        lines.append(f"| {name} | " + " | ".join(values) + " |")
    return lines


def _row(form: str, mode: str, values: Sequence[float]) -> str:
    first, among, mrr = values
    return f"| {form} | {mode} | {_percent(first)} | {_percent(among)} | {_number(mrr)} |"


def speed(half: Half, encoder) -> list[str]:
    """Tốc độ của phần tìm theo nghĩa trên máy đang chạy."""
    texts = [make_excerpt(passage.text, (), max_chars=200)[0] for passage in half.passages]
    encoder.encode_passages(texts[:16])  # làm nóng
    start = time.perf_counter()
    encoder.encode_passages(texts)
    per_passage = (time.perf_counter() - start) / len(texts)
    start = time.perf_counter()
    for question in half.questions[:200]:
        encoder.encode_query(question.text)
    per_question = (time.perf_counter() - start) / 200
    return [
        "",
        f"Tốc độ trên máy đo này ({platform.system()} {platform.machine()}, {os.cpu_count()} nhân, không có card đồ "
        f"hoạ): đọc một đoạn khoảng 200 ký tự mất {1000 * per_passage:.0f} ms, mỗi câu hỏi mất thêm "
        f"{1000 * per_question:.0f} ms.".replace(" 0 ms", " chưa tới 1 ms"),
    ]


def write_block(path: Path, block: str) -> None:
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    start, end = text.find(BLOCK_START), text.find(BLOCK_END)
    if start != -1 and end > start:
        text = text[:start] + block + text[end + len(BLOCK_END) :]
    else:
        text = (text.rstrip("\n") + "\n\n" if text.strip() else "") + block + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dev", action="store_true", help="đo trên nửa chẵn (nửa dùng để chọn trọng số)")
    parser.add_argument("--output", type=Path, help="ghi kết quả vào tệp Markdown này, giữa hai dấu mốc")
    arguments = parser.parse_args(argv)

    half = load_half(odd=not arguments.dev)
    engine = shared_engine(get_settings())
    encoders: dict[str, object | None] = {"words": None}
    if engine is not None and engine.ready:
        encoders["meaning"] = RememberingEncoder(engine.encoder())
    baseline = {}
    if not arguments.dev and BASELINE_FILE.is_file():
        baseline = json.loads(BASELINE_FILE.read_text(encoding="utf-8")).get("xquad", {})

    lines = [report(half, encoders, baseline)]
    if "meaning" in encoders:
        lines += speed(half, engine.encoder())
    lines += [
        "",
        "Dữ liệu: XQuAD (Artetxe, Ruder và Yogatama, 2020), giấy phép CC BY-SA 4.0. Mô hình: multilingual-e5-small "
        "(Wang và cộng sự, 2024), giấy phép MIT.",
        BLOCK_END,
    ]
    block = "\n".join(lines)
    if arguments.output:
        write_block(arguments.output, block)
    print(block)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
