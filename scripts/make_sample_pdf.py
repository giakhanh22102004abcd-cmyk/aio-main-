"""Dựng lại tài liệu mẫu ``samples/binary-search-algorithm.pdf``.

Nội dung (lời giải thích, giả mã, mã nguồn, bài tập) do dự án tự soạn. Tài liệu
phục vụ nút "Bài giảng tìm kiếm nhị phân" ở màn hình chào và bộ kiểm thử, nên bố cục cố ý mô phỏng
một bài giảng dàn trang bằng LaTeX — loại tài liệu ứng dụng phải đọc đúng:

- header/footer lặp lại ở lề trên/dưới của mọi trang, có đường kẻ;
- thân bài cỡ 12 pt canh đều hai bên; tiêu đề mục đánh số, in đậm, lớn hơn;
- khung mã chữ đơn cách trên nền tô màu, số dòng nhỏ màu xám nằm ngoài khung;
  khoảng trắng trong khung là khoảng hở chứ không phải ký tự (như gói listings),
  và khung mã của mục 5 vắt sang trang 2;
- giống pdfTeX với phông tiếng Việt, không có ký tự dấu cách sau những âm tiết
  tận cùng bằng chữ mang dấu chồng (ị, ể, ệ, ả…), nên lớp chữ thô có những chỗ
  dính như "nhịphân" — đúng lỗi mà ứng dụng phải sửa;
- ký hiệu toán (``O``, ``n``, ``≥``) lấy từ phông khác với chữ xung quanh.

Phông: họ DejaVu (giấy phép tự do, đủ dấu tiếng Việt), năm tệp ``DejaVuSerif.ttf``,
``DejaVuSerif-Bold.ttf``, ``DejaVuSerif-Italic.ttf``, ``DejaVuSans.ttf`` và
``DejaVuSansMono.ttf``. Mỗi tệp được tìm riêng, ở thư mục đầu tiên có nó: thư mục
``--font-dir``, matplotlib nếu đã cài (kèm đủ cả năm tệp), rồi các thư mục phông
thường gặp của Linux/macOS — có bản Linux đặt mỗi kiểu DejaVu ở một thư mục riêng.

Chạy:  python scripts/make_sample_pdf.py [--output ĐƯỜNG_DẪN] [--font-dir THƯ_MỤC]

Với cùng một phiên bản PyMuPDF, hai lần chạy cho ra đúng cùng một tệp (từng
byte). Phiên bản khác có thể nén khác đi nhưng nội dung và bố cục không đổi;
tệp trong kho được dựng bằng PyMuPDF 1.24.0.

Đổi nội dung ở đây thì phải chạy lại bộ kiểm thử: nhiều ca kiểm thử dựa vào văn
bản và bố cục của tài liệu mẫu.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    import pymupdf
except ImportError:  # PyMuPDF cũ chỉ có tên "fitz"
    import fitz as pymupdf  # type: ignore[no-redef]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = PROJECT_ROOT / "samples" / "binary-search-algorithm.pdf"

FONT_FILES = {
    "serif": "DejaVuSerif.ttf",
    "bold": "DejaVuSerif-Bold.ttf",
    "italic": "DejaVuSerif-Italic.ttf",
    "mono": "DejaVuSansMono.ttf",
    "sans": "DejaVuSans.ttf",  # phông dự phòng cho chữ tiếng Việt mà DejaVu Sans Mono không có
}
FONT_DIRS = (
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/TTF",
    "/usr/share/fonts/dejavu",
    "/usr/share/fonts/dejavu-sans-fonts",
    "/usr/share/fonts/dejavu-serif-fonts",
    "/usr/share/fonts/dejavu-sans-mono-fonts",
    "/usr/local/share/fonts",
    "/Library/Fonts",
)

# Khổ US Letter, lề 1 inch hai bên.
PAGE_WIDTH, PAGE_HEIGHT = 612.0, 792.0
LEFT, RIGHT = 72.0, 540.0
BODY_TOP, BODY_BOTTOM = 76.0, 722.0

BLACK = (0.0, 0.0, 0.0)
GRAY = (0.5, 0.5, 0.5)
CODE_FILL = (0.95, 0.95, 0.92)

BODY_SIZE = 12.0
BODY_LEADING = 14.5
HEADING_SIZE = 16.0
SUBHEADING_SIZE = 13.0
RUNNING_SIZE = 10.0
CODE_SIZE = 10.0
CODE_LEADING = 12.0
CODE_X = 78.0  # chữ trong khung mã; nền tô màu bắt đầu ở LEFT
LINE_NUMBER_SIZE = 6.0
LINE_NUMBER_RIGHT = 67.0  # số dòng canh phải, nằm ngoài khung
BULLET_X, ITEM_X = 84.0, 96.0
MATH_GAP_EM = 0.28  # khoảng hở quanh dấu quan hệ trong công thức, không có ký tự dấu cách

HEADER = ("Khánh AI Notebook · tài liệu mẫu", "Tìm kiếm nhị phân")
FOOTER = ("Tài liệu do dự án tự soạn để thử ứng dụng", "Trang {page}/{pages}")
TITLE = "Tìm kiếm nhị phân (Binary Search)"
SUBTITLE = "Bài đọc ngắn kèm bài tập, soạn cho Khánh AI Notebook"

# Mỗi phần tử: (loại, nội dung). Cú pháp trong chuỗi:
#   `x` chữ đơn cách · _x_ chữ nghiêng · {x} chữ thường giữa dòng in đậm
#   a~b  hai từ cách nhau một khoảng hở kiểu công thức, không có ký tự dấu cách
CONTENT: tuple[tuple[str, object], ...] = (
    ("heading", "1. Khái niệm"),
    (
        "paragraph",
        "Tìm kiếm nhị phân là cách tìm một giá trị _x_ trong mảng đã sắp xếp bằng cách liên tục thu hẹp vùng "
        "cần xét. Ở mỗi bước, ta so sánh _x_ với phần tử nằm giữa vùng: nếu bằng nhau thì dừng, nếu _x_ lớn "
        "hơn thì bỏ nửa bên trái, ngược lại thì bỏ nửa bên phải. Vì mỗi lần so sánh loại được khoảng một nửa "
        "số phần tử còn lại, số bước cần thiết tăng rất chậm khi mảng lớn dần.",
    ),
    ("heading", "2. Điều kiện áp dụng"),
    (
        "bullets",
        (
            "Mảng phải được sắp xếp theo một thứ tự nhất định, thường là tăng dần.",
            "Truy cập được phần tử bất kỳ theo chỉ số trong thời gian hằng số, như với `list` của Python.",
            "Có thể cài đặt bằng vòng lặp hoặc bằng đệ quy.",
        ),
    ),
    ("heading", "3. Độ phức tạp"),
    (
        "bullets",
        (
            "Thời gian tốt nhất: _O_(1), khi _x_ nằm đúng ở giữa mảng ngay từ đầu.",
            "Thời gian trung bình và xấu nhất: _O_(log _n_), với _n_ là số phần tử.",
            "Bộ nhớ phụ: _O_(1) khi dùng vòng lặp, _O_(log _n_) khi dùng đệ quy vì mỗi lời gọi chiếm một "
            "khung trên ngăn xếp.",
        ),
    ),
    ("heading", "4. Giả mã"),
    (
        "code",
        (
            "1. Gán left = 0, right = n - 1",
            "2. Lặp lại khi left <= right:",
            "   a. mid = (left + right) // 2",
            "   b. Nếu arr[mid] == x: trả về mid",
            "   c. Nếu arr[mid] < x: left = mid + 1",
            "   d. Ngược lại: right = mid - 1",
            "3. Trả về -1 (x không có trong mảng)",
        ),
    ),
    ("heading", "5. Cài đặt Python (vòng lặp)"),
    (
        "code",
        (
            "def binary_search(arr, x):",
            "    left, right = 0, len(arr) - 1",
            "    while left <= right:",
            "        mid = (left + right) // 2",
            "        if arr[mid] == x:",
            "            return mid",
            "        if arr[mid] < x:",
            "            left = mid + 1",
            "        else:",
            "            right = mid - 1",
            "    return -1",
        ),
    ),
    ("heading", "6. Bài tập thực hành"),
    ("subheading", "Bài 1: Đếm số bước"),
    (
        "paragraph",
        "Sửa hàm `binary_search` ở mục 5 để trả về cặp (chỉ số, số bước), trong đó số bước là số lần thân "
        "vòng `while` được thực hiện.",
    ),
    ("label", "Ví dụ:"),
    (
        "bullets",
        (
            "`arr` = [2, 4, 6, 8, 10], `x` = 8 → Kết quả: (3, 2)",
            "`arr` = [2, 4, 6, 8, 10], `x` = 5 → Kết quả: (-1, 3)",
        ),
    ),
    ("subheading", "Bài 2: Lần xuất hiện cuối cùng"),
    (
        "paragraph",
        "Mảng có thể chứa các giá trị trùng nhau. Viết hàm trả về chỉ số lớn nhất của _x_, hoặc -1 nếu _x_ "
        "không xuất hiện, và vẫn chỉ dùng tìm kiếm nhị phân.",
    ),
    ("label-line", ("Ví dụ:", "`arr` = [1, 3, 3, 3, 7], `x` = 3 → Kết quả: 3")),
    ("subheading", "Bài 3: Căn bậc hai nguyên của n~{≥}~0"),
    (
        "paragraph",
        "Không dùng hàm có sẵn, tìm số nguyên _r_ lớn nhất sao cho `r` `*` `r` `<=` `n` bằng cách tìm kiếm "
        "nhị phân trên đoạn từ 0 đến _n_.",
    ),
    ("label", "Ví dụ:"),
    ("bullets", ("`n` = 17 → Kết quả: 4", "`n` = 1 → Kết quả: 1")),
    ("subheading", "Bài 4: Viết lại bằng đệ quy"),
    (
        "paragraph",
        "Viết lại hàm ở mục 5 dưới dạng đệ quy, rồi so sánh số lần gọi hàm với số vòng lặp của bản ở mục 5 "
        "khi tìm cùng một giá trị.",
    ),
)


@dataclass(frozen=True)
class Spec:
    """Một tài liệu mẫu: chữ ở header/footer, tiêu đề, nội dung và siêu dữ liệu."""

    header: tuple[str, str]
    footer: tuple[str, str]
    title: str
    subtitle: str
    content: tuple[tuple[str, object], ...]
    meta_title: str
    meta_subject: str = "Tài liệu mẫu để thử ứng dụng"
    creator: str = "scripts/make_sample_pdf.py"


BINARY_SEARCH = Spec(
    header=HEADER,
    footer=FOOTER,
    title=TITLE,
    subtitle=SUBTITLE,
    content=CONTENT,
    meta_title="Tìm kiếm nhị phân — tài liệu mẫu",
)

_MARKUP = re.compile(r"(`[^`]+`|_[^_\s]+_|\{[^}]+\})")
_TOKEN = re.compile(r"\S+")


def _glues(text: str) -> bool:
    """pdfTeX + phông tiếng Việt bỏ mất ký tự dấu cách sau chữ mang dấu chồng (U+1EA0–U+1EF9)."""
    return bool(text) and "Ạ" <= text[-1] <= "ỹ"


# --------------------------------------------------------------------------- #
# Phông
# --------------------------------------------------------------------------- #


def find_fonts(explicit: Path | None) -> dict[str, Path]:
    """Đường dẫn của từng tệp trong ``FONT_FILES``, lấy ở thư mục đầu tiên có tệp đó."""
    candidates: list[Path] = []
    if explicit is not None:
        candidates.append(explicit)
    spec = importlib.util.find_spec("matplotlib")
    if spec is not None and spec.origin:
        candidates.append(Path(spec.origin).parent / "mpl-data" / "fonts" / "ttf")
    candidates.extend(Path(directory) for directory in FONT_DIRS)
    candidates.append(Path.home() / ".fonts")

    found: dict[str, Path] = {}
    for key, name in FONT_FILES.items():
        path = next((directory / name for directory in candidates if (directory / name).is_file()), None)
        if path is not None:
            found[key] = path
    missing = [name for key, name in FONT_FILES.items() if key not in found]
    if missing:
        raise SystemExit(
            f"Không tìm thấy phông {', '.join(missing)}. Hãy cài matplotlib (kèm đủ năm tệp phông "
            "DejaVu cần dùng) hoặc chỉ thư mục chứa chúng bằng --font-dir."
        )
    return found


class Fonts:
    def __init__(self, paths: dict[str, Path]) -> None:
        self.paths = paths
        self._metrics = {key: pymupdf.Font(fontfile=str(path)) for key, path in self.paths.items()}

    def width(self, text: str, font: str, size: float) -> float:
        return self._metrics[font].text_length(text, fontsize=size)

    def covers(self, char: str, font: str) -> bool:
        return char.isspace() or bool(self._metrics[font].has_glyph(ord(char)))

    def register(self, page) -> None:
        for key, path in self.paths.items():
            page.insert_font(fontname=f"dv{key}", fontfile=str(path))

    def draw(self, page, x: float, y: float, text: str, font: str, size: float, color=BLACK) -> None:
        missing = sorted({char for char in text if not self.covers(char, font)})
        if missing:  # phông thiếu chữ thì trang sẽ có ô trống: dừng lại thay vì in sai
            raise ValueError(f"{FONT_FILES[font]} không có ký tự {''.join(missing)!r} (trong {text!r})")
        page.insert_text((x, y), text, fontname=f"dv{font}", fontsize=size, color=color)

    def draw_code(self, page, x: float, y: float, text: str, cell: float, size: float) -> None:
        """Một cụm chữ của khung mã, mỗi ký tự nằm đúng ô của nó.

        DejaVu Sans Mono thiếu một số chữ tiếng Việt (ả, ế, ề…). Những chữ đó lấy
        từ DejaVu Sans — cùng họ thiết kế — và vẫn đặt vào đúng ô, giống cách các
        trình dàn trang dùng phông dự phòng.
        """
        start = 0
        while start < len(text):
            end, font = start + 1, "sans"
            if self.covers(text[start], "mono"):
                font = "mono"
                while end < len(text) and self.covers(text[end], "mono"):
                    end += 1
            self.draw(page, x + start * cell, y, text[start:end], font, size)
            start = end


# --------------------------------------------------------------------------- #
# Chữ: lượt (run) → từ → dòng
# --------------------------------------------------------------------------- #


@dataclass
class Run:
    text: str
    font: str
    size: float
    color: tuple[float, float, float] = BLACK


@dataclass
class Word:
    runs: list[Run]
    space_after: bool = True  # có ký tự dấu cách thật sau từ (trừ khi ở cuối dòng)
    gap_after: float | None = None  # khoảng hở cố định; None = khoảng cách giữa từ thông thường

    def width(self, fonts: Fonts) -> float:
        return sum(fonts.width(run.text, run.font, run.size) for run in self.runs)


def parse_words(text: str, font: str, size: float, color=BLACK) -> list[Word]:
    words: list[Word] = []
    for chunk in text.split(" "):
        pieces = chunk.split("~")
        for index, piece in enumerate(pieces):
            word = Word(_parse_runs(piece, font, size, color))
            if index < len(pieces) - 1:
                word.space_after = False
                word.gap_after = MATH_GAP_EM * size
            elif _glues(word.runs[-1].text):
                word.space_after = False
            words.append(word)
    return words


def _parse_runs(piece: str, font: str, size: float, color) -> list[Run]:
    runs: list[Run] = []
    for part in _MARKUP.split(piece):
        if not part:
            continue
        if part.startswith("`"):
            runs.append(Run(part[1:-1], "mono", size, color))
        elif part.startswith("_") and part.endswith("_") and len(part) > 2:
            runs.append(Run(part[1:-1], "italic", size, color))
        elif part.startswith("{"):
            runs.append(Run(part[1:-1], "serif", size, color))
        else:
            runs.append(Run(part, font, size, color))
    return runs


def break_lines(words: list[Word], width: float, fonts: Fonts, gap: float) -> list[list[Word]]:
    lines: list[list[Word]] = []
    current: list[Word] = []
    used = 0.0
    for word in words:
        word_width = word.width(fonts)
        spacing = 0.0
        if current:
            spacing = current[-1].gap_after if current[-1].gap_after is not None else gap
        if current and used + spacing + word_width > width + 0.01:
            lines.append(current)
            current, used = [word], word_width
        else:
            current.append(word)
            used += spacing + word_width
    if current:
        lines.append(current)
    return lines


def draw_words(page, fonts: Fonts, line: list[Word], x0: float, x1: float, baseline: float, justify: bool) -> None:
    space = fonts.width(" ", "serif", line[0].runs[0].size)
    widths = [word.width(fonts) for word in line]
    flexible = [word for word in line[:-1] if word.gap_after is None]
    fixed = sum(word.gap_after for word in line[:-1] if word.gap_after is not None)
    gap = space
    if justify and flexible:
        gap = (x1 - x0 - sum(widths) - fixed) / len(flexible)
    x = x0
    for index, word in enumerate(line):
        last = index == len(line) - 1
        for run in word.runs:
            fonts.draw(page, x, baseline, run.text, run.font, run.size, run.color)
            x += fonts.width(run.text, run.font, run.size)
        if not last:
            if word.space_after:
                fonts.draw(page, x, baseline, " ", "serif", word.runs[-1].size)
            x += word.gap_after if word.gap_after is not None else gap


# --------------------------------------------------------------------------- #
# Trang
# --------------------------------------------------------------------------- #


class Layout:
    def __init__(self, doc, fonts: Fonts) -> None:
        self.doc = doc
        self.fonts = fonts
        self.page = None
        self.y = BODY_TOP

    def new_page(self) -> None:
        self.page = self.doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        self.fonts.register(self.page)
        self.y = BODY_TOP

    def ensure(self, height: float) -> None:
        if self.page is None or self.y + height > BODY_BOTTOM:
            self.new_page()

    # -- khối --------------------------------------------------------------

    def centered(self, text: str, font: str, size: float, baseline: float) -> None:
        words = parse_words(text, font, size)
        gap = self.fonts.width(" ", "serif", size)
        width = sum(word.width(self.fonts) for word in words) + gap * (len(words) - 1)
        x0 = (PAGE_WIDTH - width) / 2
        draw_words(self.page, self.fonts, words, x0, x0 + width, baseline, justify=False)

    def heading(self, text: str, size: float, before: float, after: float, keep: float) -> None:
        self.y += before
        self.ensure(size * 1.3 + keep)
        baseline = self.y + size
        draw_words(self.page, self.fonts, parse_words(text, "bold", size), LEFT, RIGHT, baseline, justify=False)
        self.y = baseline + size * 0.3 + after

    def paragraph(self, text: str, x0: float = LEFT, font: str = "serif") -> None:
        words = parse_words(text, font, BODY_SIZE)
        lines = break_lines(words, RIGHT - x0, self.fonts, self.fonts.width(" ", "serif", BODY_SIZE))
        for index, line in enumerate(lines):
            self.ensure(BODY_LEADING)
            baseline = self.y + BODY_SIZE
            draw_words(self.page, self.fonts, line, x0, RIGHT, baseline, justify=index < len(lines) - 1)
            self.y += BODY_LEADING
        self.y += 4

    def bullet(self, text: str) -> None:
        self.ensure(BODY_LEADING)
        self.fonts.draw(self.page, BULLET_X, self.y + BODY_SIZE, "•", "serif", BODY_SIZE)
        self.paragraph(text, x0=ITEM_X)
        self.y += 2

    def label(self, text: str, rest: str = "") -> None:
        self.ensure(BODY_LEADING)
        words = parse_words(text, "bold", BODY_SIZE) + (parse_words(rest, "serif", BODY_SIZE) if rest else [])
        draw_words(self.page, self.fonts, words, BULLET_X, RIGHT, self.y + BODY_SIZE, justify=False)
        self.y += BODY_LEADING + 4

    def code(self, lines: tuple[str, ...]) -> None:
        self.y += 2
        cell = self.fonts.width("m", "mono", CODE_SIZE)
        for number, line in enumerate(lines, start=1):
            self.ensure(CODE_LEADING)
            page, top = self.page, self.y
            page.draw_rect(pymupdf.Rect(LEFT, top, RIGHT, top + CODE_LEADING), color=None, fill=CODE_FILL, width=0)
            baseline = top + 9.0
            label = str(number)
            x = LINE_NUMBER_RIGHT - self.fonts.width(label, "serif", LINE_NUMBER_SIZE)
            self.fonts.draw(page, x, baseline, label, "serif", LINE_NUMBER_SIZE, GRAY)
            # Như gói listings: mỗi cụm chữ đặt đúng cột, khoảng trắng chỉ là khoảng hở.
            for match in _TOKEN.finditer(line):
                self.fonts.draw_code(page, CODE_X + match.start() * cell, baseline, match.group(), cell, CODE_SIZE)
            self.y += CODE_LEADING
        self.y += 8

    # -- header/footer -------------------------------------------------------

    def running_parts(self, header: tuple[str, str], footer: tuple[str, str]) -> None:
        pages = self.doc.page_count
        for index, page in enumerate(self.doc):
            for (left, right), baseline, rule in ((header, 46.0, 51.5), (footer, 750.0, 736.0)):
                right = right.format(page=index + 1, pages=pages)
                self.fonts.draw(page, LEFT, baseline, left, "serif", RUNNING_SIZE)
                x = RIGHT - self.fonts.width(right, "serif", RUNNING_SIZE)
                self.fonts.draw(page, x, baseline, right, "serif", RUNNING_SIZE)
                page.draw_line((LEFT, rule), (RIGHT, rule), color=BLACK, width=0.4)


def build(output: Path, font_paths: dict[str, Path], spec: Spec = BINARY_SEARCH) -> Path:
    fonts = Fonts(font_paths)
    doc = pymupdf.open()
    layout = Layout(doc, fonts)
    layout.new_page()
    layout.centered(spec.title, "serif", 20.0, baseline=100.0)
    layout.centered(spec.subtitle, "italic", 13.0, baseline=124.0)
    layout.y = 136.0

    for kind, value in spec.content:
        if kind == "heading":
            layout.heading(value, HEADING_SIZE, before=12, after=6, keep=3 * CODE_LEADING)
        elif kind == "subheading":
            layout.heading(value, SUBHEADING_SIZE, before=8, after=4, keep=2 * BODY_LEADING)
        elif kind == "paragraph":
            layout.paragraph(value)
        elif kind == "bullets":
            for item in value:
                layout.bullet(item)
        elif kind == "label":
            layout.label(value)
        elif kind == "label-line":
            layout.label(*value)
        elif kind == "code":
            layout.code(value)
        else:  # pragma: no cover - lỗi khi soạn CONTENT
            raise ValueError(kind)
    layout.running_parts(spec.header, spec.footer)

    doc.set_metadata(
        {
            "title": spec.meta_title,
            "author": "Khánh AI Notebook",
            "subject": spec.meta_subject,
            "creator": spec.creator,
            "producer": "PyMuPDF",
            "creationDate": "",
            "modDate": "",
        }
    )
    for page in doc:
        page.clean_contents()  # mỗi lần chèn chữ tạo một luồng nội dung riêng: gộp lại
    doc.subset_fonts()
    _stable_subset_tags(doc)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output), garbage=4, deflate=True, no_new_id=True)
    doc.close()
    return output


_SUBSET_TAG = re.compile(r"/[A-Z]{6}\+")


def _stable_subset_tags(doc) -> None:
    """Thay tiền tố ngẫu nhiên của phông đã cắt gọn ("BJUAHT+…") bằng tiền tố cố định.

    Tiền tố suy ra từ tên phông, nên hai lần dựng cho ra đúng cùng một tệp và
    git chỉ thấy thay đổi khi nội dung thật sự đổi.
    """
    for xref in range(1, doc.xref_length()):
        for key in ("BaseFont", "FontName"):
            kind, value = doc.xref_get_key(xref, key)
            if kind != "name" or not _SUBSET_TAG.match(value):
                continue
            name = value[8:]  # PyMuPDF trả tên đã giải mã ("DejaVu Serif Book")
            digest = hashlib.sha256(name.encode("utf-8")).digest()
            tag = "".join(chr(ord("A") + byte % 26) for byte in digest[:6])
            escaped = "".join(char if char.isalnum() or char in "-_.+" else f"#{ord(char):02X}" for char in name)
            doc.xref_set_key(xref, key, f"/{tag}+{escaped}")


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Dựng lại tài liệu mẫu samples/binary-search-algorithm.pdf.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="nơi ghi tệp PDF")
    parser.add_argument("--font-dir", type=Path, help="thư mục chứa phông DejaVu, được tìm trước tiên")
    arguments = parser.parse_args(argv)
    output = build(arguments.output, find_fonts(arguments.font_dir))
    print(f"Đã ghi {output} ({output.stat().st_size:,} byte)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
