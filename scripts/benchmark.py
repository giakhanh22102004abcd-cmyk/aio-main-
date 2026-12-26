"""Đo tốc độ các thao tác chính của Khánh AI Notebook.

Chạy::

    python scripts/benchmark.py                      # in bảng kết quả ra màn hình
    python scripts/benchmark.py --pages 300 --repeat 7
    python scripts/benchmark.py --output docs/BENCHMARK.md

Hai tài liệu được đo: tài liệu mẫu trong ``samples/`` (2 trang, tiếng Việt thật)
và một tài liệu dài dựng ngay lúc chạy (mặc định 200 trang; mỗi trang một mục,
bốn đoạn văn, cứ năm trang có một khung mã) để thấy chi phí tăng theo số trang.

Mỗi thao tác chạy ``--repeat`` lần; bảng ghi lần nhanh nhất, **trung vị** và lần chậm
nhất (lần nhanh nhất ít bị các chương trình khác trên máy làm nhiễu nhất). Câu
hỏi được đo qua ``NotebookService`` — đúng đường đi của một câu hỏi thật — ở hai
trạng thái:

* **lần đầu**: chưa có gì trong bộ nhớ đệm, phải mở tệp và phân tích mọi trang;
* **các lần sau**: kết quả phân tích, danh sách tiêu đề và chỉ mục tìm kiếm của
  tài liệu đã được nhớ từ câu hỏi trước.

Máy đã có mô hình tìm theo nghĩa thì đo thêm hai việc: đọc cả tài liệu theo nghĩa (một
lần, ở luồng nền), và một câu hỏi tính cả chữ lẫn nghĩa. Các dòng khác chỉ so theo chữ.

Với ``--output``, phần đo chất lượng mà ``scripts/evaluate.py`` đã ghi vào cùng tệp
được giữ nguyên.
"""

from __future__ import annotations

import argparse
import os
import platform
import random
import statistics
import sys
import tempfile
import time
from collections.abc import Callable
from datetime import date
from importlib import metadata
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ai_notebook.config import Settings, get_settings  # noqa: E402
from ai_notebook.pdf import PdfDocument, SearchIndex, clear_analysis_cache, collect_passages  # noqa: E402
from ai_notebook.pdf.backend import pymupdf  # noqa: E402
from ai_notebook.services import NotebookService  # noqa: E402

VOCABULARY = """
    thuat toan tim kiem nhi phan mang sap xep phan tu chi so vong lap de quy do phuc tap
    thoi gian khong gian cay do thi hang doi ngan xep bang bam con tro du lieu cau truc
    ham bien kieu lop doi tuong giao dien kiem thu trien khai toi uu bo nho dem song song
    luong tien trinh mang may chu yeu cau phan hoi co so truy van chi muc khoa giao dich
    vector nhung van ban doan trich mo hinh ngon ngu huan luyen suy luan danh gia sai so
""".split()  # noqa: SIM905 — chuỗi dễ đọc hơn một danh sách 100 phần tử
CODE_LINES = ("def step(items, target):", "    low, high = 0, len(items) - 1", "    return low + high")
QUERY_COUNT = 200
#: Câu hỏi dùng để đo cách tìm chữ + nghĩa.
QUESTION = "bộ nhớ đệm hoạt động như thế nào"
#: Dấu mốc mở đầu phần đo chất lượng do ``scripts/evaluate.py`` ghi vào cùng tệp ``--output``.
QUALITY_START = "<!-- evaluate:start -->"

Timing = tuple[float, float, float]  # nhanh nhất, trung vị, chậm nhất (ms)
Row = tuple[str, str, Timing, str]


# --------------------------------------------------------------------------- #
# Tài liệu thử
# --------------------------------------------------------------------------- #


def build_document(path: Path, pages: int, seed: int = 7) -> Path:
    """Dựng một PDF ``pages`` trang; cùng ``seed`` thì nội dung luôn giống nhau."""
    rng = random.Random(seed)
    doc = pymupdf.open()
    for number in range(1, pages + 1):
        page = doc.new_page(width=595, height=842)
        title = " ".join(rng.choices(VOCABULARY, k=3)).capitalize()
        page.insert_text((72, 90), f"{number}. {title}", fontname="hebo", fontsize=15)
        y = 112.0
        for _paragraph in range(4):
            text = " ".join(rng.choices(VOCABULARY, k=85)).capitalize() + "."
            page.insert_textbox(pymupdf.Rect(72, y, 523, y + 120), text, fontname="helv", fontsize=11)
            y += 132
        if number % 5 == 0:
            page.draw_rect(pymupdf.Rect(72, y, 523, y + 54), color=None, fill=(0.95, 0.95, 0.92))
            for index, line in enumerate(CODE_LINES):
                indent = len(line) - len(line.lstrip())
                position = (80 + 6 * indent, y + 16 + 14 * index)
                page.insert_text(position, line.lstrip(), fontname="cour", fontsize=10)
    doc.save(str(path))
    doc.close()
    return path


# --------------------------------------------------------------------------- #
# Đo
# --------------------------------------------------------------------------- #


def measure(
    action: Callable[[], object],
    repeat: int,
    before_each: Callable[[], object] | None = None,
) -> Timing:
    """Chạy ``action`` ``repeat`` lần; trả về (nhanh nhất, trung vị, chậm nhất) tính bằng mili giây.

    ``before_each`` chạy trước mỗi lần đo và không được tính giờ.
    """
    samples = []
    for _run in range(repeat):
        if before_each is not None:
            before_each()
        started = time.perf_counter()
        action()
        samples.append((time.perf_counter() - started) * 1000)
    return min(samples), statistics.median(samples), max(samples)


def benchmark_document(label: str, pdf: Path, repeat: int, work_dir: Path) -> list[Row]:
    """Các dòng kết quả ``(tài liệu, thao tác, thời gian, ghi chú)`` cho một tài liệu."""
    service = NotebookService(Settings(runtime_dir=work_dir / "runtime", semantic=False))
    outline = service.outline(pdf)
    pages = outline.page_count
    section = outline.headings[len(outline.headings) // 2].title
    rng = random.Random(11)
    queries = [" ".join(rng.sample(VOCABULARY, 2)) for _query in range(QUERY_COUNT)]
    rows: list[Row] = []

    def record(action_label: str, action: Callable[[], object], note: str = "", *, cold: bool = False) -> None:
        timing = measure(action, repeat, clear_analysis_cache if cold else None)
        rows.append((label, action_label, timing, note))

    def parse() -> None:
        with PdfDocument(pdf) as doc:
            doc.blocks(0)  # phân tích toàn bộ tài liệu

    def answer_section() -> None:
        assert service.answer(pdf, section, work_dir / "images").found

    def answer_search() -> None:
        service.answer(pdf, "tìm: " + queries[0], work_dir / "images")

    record("Mở và phân tích tài liệu", parse, f"{format_number(pages)} trang", cold=True)
    rows.append((label, "— tính trên mỗi trang", _scaled(rows[-1][2], pages), ""))
    headings = f"{format_number(len(outline.headings))} tiêu đề"
    record("Lập dàn ý — lần đầu", lambda: service.outline(pdf), headings, cold=True)
    record("Xem một mục — lần đầu", answer_section, "phân tích + cắt ảnh nếu mục có khung mã", cold=True)
    record("Xem một mục — các lần sau", answer_section, "dùng kết quả phân tích đã nhớ")
    record("Tìm theo nội dung — lần đầu", answer_search, "phân tích + lập chỉ mục + truy vấn", cold=True)
    record("Tìm theo nội dung — các lần sau", answer_search, "dùng chỉ mục đã nhớ")

    with PdfDocument(pdf) as doc:
        passages = collect_passages(doc)
        note = f"{format_number(len(passages))} đoạn văn"
        record("Lập chỉ mục BM25", lambda: SearchIndex(collect_passages(doc)), note)
        index = SearchIndex(passages)

        def run_queries() -> None:
            for query in queries:
                index.search(query)

        timing = measure(run_queries, repeat)
        note = f"trung bình của {QUERY_COUNT} truy vấn hai từ"
        rows.append((label, "Một truy vấn BM25", _scaled(timing, QUERY_COUNT), note))
    return rows + benchmark_meaning(label, pdf, repeat, work_dir)


def benchmark_meaning(label: str, pdf: Path, repeat: int, work_dir: Path) -> list[Row]:
    """Hai dòng của tìm theo nghĩa; rỗng nếu máy chưa có mô hình."""
    service = NotebookService(
        Settings(runtime_dir=work_dir / "runtime", model_dir=get_settings().model_dir, semantic_wait_seconds=600)
    )
    if service.engine is None or not service.engine.ready:
        return []
    from ai_notebook.semantic.vectors import VectorIndex

    encoder = service.engine.encoder()
    with PdfDocument(pdf) as doc:
        passages = collect_passages(doc)
    encoder.encode_passages([passages[0].text])  # nạp xong mô hình rồi mới tính giờ
    reading = measure(lambda: VectorIndex(passages, encoder), repeat)

    def ask() -> None:
        assert service.answer(pdf, QUESTION, work_dir / "images").by_meaning

    ask()
    return [
        (label, "Đọc tài liệu theo nghĩa", reading, "một lần cho mỗi tài liệu, ở luồng nền"),
        (label, "Một câu hỏi, chữ + nghĩa — các lần sau", measure(ask, repeat), "dùng chỉ mục và vectơ đã nhớ"),
    ]


def _scaled(timing: Timing, divisor: int) -> Timing:
    fastest, median, slowest = timing
    return fastest / divisor, median / divisor, slowest / divisor


def format_number(value: float, decimals: int = 0) -> str:
    """Số viết kiểu Việt Nam như phần còn lại của tài liệu: "1 140", "4,63"."""
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def format_ms(value: float) -> str:
    """Làm tròn theo độ lớn: "1 140" (từ 100 ms), "21,6" (từ 10 ms), "4,63" (dưới 10 ms)."""
    if value >= 100:
        return format_number(value)
    return format_number(value, 1 if value >= 10 else 2)


def system_name() -> str:
    """Tên hệ điều hành, ví dụ ``Windows 11``.

    Python trước 3.12 báo Windows 11 là "10" (cả hai cùng mang số phiên bản 10.0);
    chỉ số bản dựng mới phân biệt được: Windows 11 bắt đầu từ bản 22000.
    """
    system, release = platform.system(), platform.release()
    if system == "Windows" and release == "10" and "Server" not in (platform.win32_edition() or ""):
        try:
            build = int(platform.version().rsplit(".", 1)[-1])
        except ValueError:
            build = 0
        if build >= 22000:
            release = "11"
    return f"{system} {release}"


def processor_name() -> str:
    """Tên bộ xử lý kèm số nhân; Linux không báo tên qua ``platform`` nên đọc từ ``/proc/cpuinfo``."""
    name = platform.processor()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        lines = cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines()
        name = next((line.partition(":")[2].strip() for line in lines if line.startswith("model name")), name)
    return f"{name or 'CPU không rõ'}, {os.cpu_count()} nhân"


def package_version(name: str) -> str:
    """Phiên bản của một thư viện đã cài, không cần nạp thư viện đó."""
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "chưa cài"


def render(rows: list[Row], pages: int, repeat: int) -> str:
    """Bảng Markdown kèm thông tin máy đo."""
    machine = f"{system_name()}, {platform.machine()}"
    versions = (
        f"Python {platform.python_version()} · PyMuPDF {pymupdf.__version__} · Streamlit {package_version('streamlit')}"
    )
    lines = [
        "# Kết quả đo",
        "",
        "## Tốc độ",
        "",
        f"Sinh bởi `python scripts/benchmark.py --pages {pages} --repeat {repeat}` ngày {date.today().isoformat()}.",
        "",
        f"- Máy đo: {machine}, {processor_name()}",
        f"- {versions}",
        f"- Mỗi thao tác chạy {repeat} lần; thời gian tính bằng mili giây (ms).",
        "- “Lần đầu”: bộ nhớ đệm trống. “Các lần sau”: tài liệu đã được phân tích ở câu hỏi trước.",
        "",
        "| Tài liệu | Thao tác | Nhanh nhất | Trung vị | Chậm nhất | Ghi chú |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ]
    lines += [
        f"| {label} | {action} | {' | '.join(format_ms(value) for value in timing)} | {note} |"
        for label, action, timing, note in rows
    ]
    lines += [
        "",
        "Số liệu phụ thuộc máy và những gì máy đang chạy cùng lúc; cột “Nhanh nhất” ít bị nhiễu nhất.",
        "Hãy chạy lại lệnh trên để có con số của máy bạn.",
        "",
    ]
    return "\n".join(lines)


def quality_part(previous: str) -> str:
    """Phần đo chất lượng mà ``scripts/evaluate.py`` đã ghi vào cùng tệp ("" nếu chưa có).

    Phần đó bắt đầu ở dấu mốc ``QUALITY_START`` và kéo tới hết tệp; ghi lại bảng tốc
    độ không được xoá nó.
    """
    start = previous.find(QUALITY_START)
    return "" if start == -1 else "\n" + previous[start:]


def main() -> None:
    # Có chữ tiếng Việt cả trong --help: luôn in bằng UTF-8, kể cả khi đầu ra bị
    # chuyển hướng trên Windows (khi đó Python mặc định dùng bảng mã của hệ thống).
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pages", type=int, default=200, help="số trang của tài liệu dài (mặc định 200)")
    parser.add_argument(
        "--repeat",
        type=int,
        default=7,
        help="số lần chạy mỗi thao tác (mặc định 7, như số liệu trong docs/BENCHMARK.md)",
    )
    parser.add_argument("--output", type=Path, help="ghi bảng Markdown vào tệp này")
    arguments = parser.parse_args()

    with tempfile.TemporaryDirectory() as temporary:
        work_dir = Path(temporary)
        rows: list[Row] = []
        sample = Settings().sample_pdf
        if sample.is_file():
            with pymupdf.open(str(sample)) as handle:
                sample_pages = handle.page_count
            rows += benchmark_document(f"Mẫu ({sample_pages} trang)", sample, arguments.repeat, work_dir)
        long_pdf = build_document(work_dir / "long.pdf", arguments.pages)
        rows += benchmark_document(f"Dài ({arguments.pages} trang)", long_pdf, arguments.repeat, work_dir)

    report = render(rows, arguments.pages, arguments.repeat)
    if arguments.output:
        previous = arguments.output.read_text(encoding="utf-8") if arguments.output.is_file() else ""
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(report + quality_part(previous), encoding="utf-8", newline="\n")
    print(report)


if __name__ == "__main__":
    main()
