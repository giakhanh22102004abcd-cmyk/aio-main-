"""Đọc PDF bằng PyMuPDF và dựng lại nội dung theo hình học của trang.

Đây là mô-đun duy nhất mở và đọc tệp PDF (``figures`` và ``interleave`` chỉ dùng
kiểu ``pymupdf.Rect``). Nhiệm vụ của nó:

* mở tệp **một lần** cho mỗi truy vấn (``PdfDocument`` là context manager);
* ghép ký tự thành dòng và **chèn khoảng trắng theo khoảng hở thực tế giữa các
  ký tự** — sửa tận gốc lỗi dính chữ tiếng Việt ("nhịphân" → "nhị phân");
* gộp các mảnh nằm trên cùng một hàng (số dòng của khung mã, header trái/phải);
* nối các dòng bị ngắt mềm thành đoạn văn hoàn chỉnh và **tự tách đoạn** — mỗi
  ``PageBlock`` văn xuôi là đúng một đoạn, không phụ thuộc vào cách từng phiên
  bản PyMuPDF chia khối;
* loại header/footer lặp lại giữa các trang, cùng các dòng đã biết của
  ``boilerplate`` (mảnh của dòng liên hệ chỉ bị loại khi nằm ở dải lề);
* cắt một vùng của trang thành ảnh PNG;
* **nhớ kết quả phân tích** của các tài liệu vừa đọc (``_Analysis``): câu hỏi thứ
  hai trên cùng một tệp không phải phân tích lại từng trang.

Các mô-đun khác chỉ nhìn thấy ``PageBlock`` và ``Row`` — dữ liệu đã sạch.
"""

from __future__ import annotations

import math
import re
import statistics
import threading
from collections import Counter, OrderedDict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TypeVar

from ..models import SectionRange
from . import boilerplate
from .backend import pymupdf
from .text import clean_display_text
from .toc import looks_like_toc_text

# --------------------------------------------------------------------------- #
# Ngưỡng hình học (đơn vị: point PDF, trừ khi ghi khác)
# --------------------------------------------------------------------------- #

#: Khoảng hở giữa hai ký tự lớn hơn 0,2 em được coi là một khoảng trắng bị mất.
#: Đo trên tài liệu mẫu: chữ liền nhau ≤ 0,175 em; khoảng trắng bị mất ≥ 0,30 em.
SPACE_GAP_EM = 0.2
#: Trong chữ đơn cách, dấu cách thật rộng bằng một ô ký tự (≥ 0,5 em). Dấu cách
#: hẹp hơn 0,3 em chỉ là khoảng đệm mà trình dàn trang chèn vào để căn cột.
MONO_FILLER_SPACE_EM = 0.3
#: Hai mảnh chồng nhau theo chiều dọc từ 50 % trở lên thì nằm trên cùng một hàng.
ROW_OVERLAP_RATIO = 0.5
#: Tỉ lệ ký tự tối thiểu để coi cả hàng/khối là in đậm hoặc đơn cách (monospace).
STYLE_RATIO = 0.85
#: Dải lề trên/dưới (8 % chiều cao trang) — nơi tìm header/footer.
MARGIN_BAND_RATIO = 0.08
#: Khối ở dải lề lặp lại trên ít nhất 50 % số trang là header/footer.
RUNNING_PAGE_SHARE = 0.5
#: Hàng sau thụt vào quá 0,8 em so với hàng trước là mở đầu một đoạn mới…
PARAGRAPH_INDENT_EM = 0.8
#: …trừ khi hàng trước mở đầu một mục danh sách: phần nối tiếp của mục thường
#: thụt treo, thẳng với chữ đứng sau dấu đầu dòng (tới khoảng 3 em).
HANGING_INDENT_EM = 3.0
#: Hai khối của PyMuPDF chỉ được nối thành một đoạn khi hàng đầu khối sau cách hàng
#: cuối khối trước (đỉnh tới đỉnh) không quá 1,6 em — tức là cách dòng bình thường.
WRAP_MAX_PITCH_EM = 1.6
#: Khoảng trắng giữa hai từ, ước lượng rộng hơn khoảng trắng thật của các phông
#: thường gặp (Times 0,25 em, Arial 0,28 em, DejaVu 0,32 em, Computer Modern của
#: LaTeX 0,33 em). Ước lượng rộng thì nghiêng về nối dòng: ngắt mềm có ở mọi hàng
#: trừ hàng cuối đoạn, còn một đoạn kết thúc sát lề phải thì hiếm.
WORD_SPACE_EM = 0.4
#: Chỉ các hàng kéo quá 55 % bề rộng trang mới dùng để ước lượng lề phải.
LONG_ROW_RATIO = 0.55
#: Bỏ qua ảnh nhỏ hơn 4 pt (điểm ảnh trang trí, đường kẻ).
MIN_IMAGE_SIDE = 4.0
#: Ảnh chiếm từ 85 % diện tích trang trở lên là ảnh nền.
BACKGROUND_PAGE_SHARE = 0.85
#: Lề thêm quanh vùng cắt ảnh.
CROP_PADDING = 6.0

# Nền tô màu của khung mã / khung ghi chú.
SHADE_MIN_HEIGHT = 6.0
SHADE_MIN_WIDTH = 40.0
SHADE_MAX_PAGE_SHARE = 0.7
SHADE_MERGE_GAP = 3.0
WHITE_LEVEL = 0.985

#: Số tài liệu gần nhất được giữ kết quả phân tích trong bộ nhớ.
ANALYSIS_CACHE_SIZE = 8

T = TypeVar("T")

_TEXT_FLAGS = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_LIGATURES & ~pymupdf.TEXT_PRESERVE_IMAGES
_FLAG_MONO = 8
_FLAG_BOLD = 16
_MONO_FONT = re.compile(r"mono|courier|consol|menlo|typewriter|cmtt|vntt", re.I)
_BOLD_FONT = re.compile(r"bold|black|heavy|semibold|demi|bx\d", re.I)

_LIST_START = re.compile(r"^(?:[•▪◦‣●○■□–—*+-]\s|\(?\d{1,3}[.)]\s|\(?[A-Za-z][.)]\s)")
_DOT_LEADER_END = re.compile(r"(?:\.\s?){4,}\s*\d+\s*$")


class PdfError(Exception):
    """Không đọc được tệp PDF (hỏng, bị khoá bằng mật khẩu, không phải PDF)."""


# --------------------------------------------------------------------------- #
# Dữ liệu trả ra cho các mô-đun khác
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Row:
    """Một hàng chữ như mắt người thấy trên trang."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    size: float
    mono: bool = False
    bold: bool = False
    #: Số dòng in ở lề trái của khung mã ("12"), nếu hàng có.
    line_number: str = ""
    #: Toạ độ x nơi nội dung bắt đầu, sau số dòng — dùng để tính thụt lề của mã.
    body_x0: float = 0.0
    #: Bề rộng một ô ký tự của hàng chữ đơn cách (0 nếu không đo được).
    advance: float = 0.0
    #: Bề rộng thật của từ đầu tiên trên hàng, đo từ toạ độ các ký tự (0 nếu không đo được).
    lead_width: float = 0.0

    @property
    def body(self) -> str:
        """Nội dung của hàng, không kèm số dòng."""
        if self.line_number and self.text.startswith(self.line_number):
            return self.text[len(self.line_number) :].lstrip()
        return self.text


@dataclass(frozen=True)
class PageBlock:
    """Một khối trên trang: đoạn văn bản hoặc ảnh."""

    kind: str  # "text" | "image"
    page_index: int
    rect: pymupdf.Rect
    rows: tuple[Row, ...] = ()
    #: Văn bản đã làm sạch; các dòng ngắt mềm đã được nối lại.
    text: str = ""
    size: float = 0.0
    mono: bool = False
    bold: bool = False

    @property
    def is_text(self) -> bool:
        return self.kind == "text"

    @property
    def is_image(self) -> bool:
        return self.kind == "image"

    @property
    def page(self) -> int:
        return self.page_index + 1

    @property
    def raw_text(self) -> str:
        return " ".join(row.text for row in self.rows)


# --------------------------------------------------------------------------- #
# Bộ nhớ đệm kết quả phân tích
# --------------------------------------------------------------------------- #


@dataclass
class _Analysis:
    """Mọi thứ đã rút ra từ nội dung của một tệp PDF.

    Chỉ gồm dữ liệu thuần (không giữ tệp mở), nên dùng chung được giữa các lần
    mở cùng một tệp. Các trường được điền dần khi có nơi cần tới.
    """

    pages: list[list[PageBlock]] | None = None
    body_size: float = 0.0
    plain: dict[int, str] = field(default_factory=dict)
    toc_pages: dict[int, bool] = field(default_factory=dict)
    shaded: dict[int, list[pymupdf.Rect]] = field(default_factory=dict)
    #: Kết quả dẫn xuất do các mô-đun khác gửi nhờ: danh sách tiêu đề, chỉ mục tìm kiếm…
    derived: dict[str, object] = field(default_factory=dict)


_analyses: OrderedDict[tuple, _Analysis] = OrderedDict()
_analyses_lock = threading.Lock()


def _analysis_for(path: Path, reflow: bool) -> _Analysis:
    """Bản phân tích dùng chung cho đúng *phiên bản* này của tệp.

    Khoá gồm đường dẫn, thời điểm sửa và kích thước: tải lên một bản khác cùng
    tên sẽ nhận bản phân tích mới. Bộ nhớ đệm giữ ``ANALYSIS_CACHE_SIZE`` tài
    liệu dùng gần nhất (LRU) và an toàn khi nhiều phiên cùng truy cập.
    """
    try:
        stat = path.stat()
        key = (str(path.resolve()), stat.st_mtime_ns, stat.st_size, reflow)
    except OSError:
        return _Analysis()
    with _analyses_lock:
        analysis = _analyses.get(key)
        if analysis is None:
            analysis = _analyses[key] = _Analysis()
        _analyses.move_to_end(key)
        while len(_analyses) > ANALYSIS_CACHE_SIZE:
            _analyses.popitem(last=False)
        return analysis


def clear_analysis_cache() -> None:
    """Quên mọi kết quả phân tích đã nhớ (dùng trong kiểm thử và khi đo tốc độ)."""
    with _analyses_lock:
        _analyses.clear()


# --------------------------------------------------------------------------- #
# Tài liệu
# --------------------------------------------------------------------------- #


class PdfDocument:
    """Một tệp PDF đang mở. Dùng với ``with`` để tệp luôn được đóng.

    Việc phân tích trang chỉ diễn ra khi cần, và kết quả được nhớ theo tệp —
    đường dẫn, thời điểm sửa và kích thước (xem ``_analysis_for``): mở lại cùng
    một tệp cho câu hỏi kế tiếp sẽ dùng lại kết quả cũ thay vì đọc lại từng trang.
    """

    def __init__(self, path: str | Path, *, reflow: bool = True) -> None:
        self.path = Path(path)
        try:
            self._doc = pymupdf.open(str(self.path))
        except Exception as error:  # PyMuPDF ném nhiều loại lỗi khác nhau
            raise PdfError(f"Không mở được tệp PDF “{self.path.name}”.") from error
        if self._doc.needs_pass:
            self._doc.close()
            raise PdfError(f"Tệp “{self.path.name}” được bảo vệ bằng mật khẩu.")

        #: Lưu sẵn số trang để không bao giờ phải hỏi một tài liệu đã đóng.
        self.page_count: int = self._doc.page_count
        self._reflow = reflow
        self._analysis = _analysis_for(self.path, reflow)

    def __enter__(self) -> PdfDocument:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def close(self) -> None:
        if not self._doc.is_closed:
            self._doc.close()

    # ------------------------------------------------------------------ đọc --

    def page_rect(self, page_index: int) -> pymupdf.Rect:
        return pymupdf.Rect(self._doc[page_index].rect)

    def plain_text(self, page_index: int) -> str:
        """Văn bản thô của trang (nhanh, chỉ dùng để nhận diện trang mục lục)."""
        plain = self._analysis.plain
        if page_index not in plain:
            plain[page_index] = self._doc[page_index].get_text("text") or ""
        return plain[page_index]

    def is_toc_page(self, page_index: int) -> bool:
        toc_pages = self._analysis.toc_pages
        if page_index not in toc_pages:
            toc_pages[page_index] = looks_like_toc_text(self.plain_text(page_index))
        return toc_pages[page_index]

    def blocks(self, page_index: int) -> list[PageBlock]:
        """Các khối nội dung của trang, đã bỏ header/footer, xếp từ trên xuống."""
        return self._parsed().pages[page_index]

    def blocks_in_range(self, section: SectionRange) -> list[PageBlock]:
        """Các khối thuộc một mục, theo đúng thứ tự đọc."""
        selected: list[PageBlock] = []
        for page_index in range(section.start_page, section.end_page + 1):
            for block in self.blocks(page_index):
                if page_index == section.start_page and block.rect.y1 < section.start_y:
                    continue
                if section.end_y is not None and page_index == section.end_page and block.rect.y0 >= section.end_y:
                    continue
                selected.append(block)
        return selected

    @property
    def body_font_size(self) -> float:
        """Cỡ chữ phổ biến nhất của thân bài (0 nếu tài liệu không có chữ)."""
        return self._parsed().body_size

    @property
    def has_text_layer(self) -> bool:
        """``False`` với PDF chỉ gồm ảnh quét — cần OCR trước khi dùng."""
        return any(block.is_text for page in range(self.page_count) for block in self.blocks(page))

    def memo(self, name: str, build: Callable[[], T]) -> T:
        """Giá trị dẫn xuất từ nội dung tài liệu, tính một lần rồi nhớ cùng bản phân tích.

        Dành cho những thứ chỉ phụ thuộc vào nội dung tệp và tốn công dựng lại ở
        mỗi câu hỏi, như danh sách tiêu đề hay chỉ mục tìm kiếm. Giá trị trả về
        được dùng chung, nên nơi gọi không được sửa nó.
        """
        derived = self._analysis.derived
        if name not in derived:
            derived[name] = build()
        return derived[name]  # type: ignore[return-value]

    # ------------------------------------------------------------- cắt ảnh --

    def crop(
        self,
        page_index: int,
        rect: pymupdf.Rect,
        out_path: str | Path,
        *,
        zoom: float = 2.0,
        padding: float = CROP_PADDING,
    ) -> pymupdf.Rect:
        """Lưu một vùng của trang thành PNG; trả về vùng đã cắt thực tế."""
        page = self._doc[page_index]
        bounds = page.rect
        clip = pymupdf.Rect(
            max(bounds.x0, rect.x0 - padding),
            max(bounds.y0, rect.y0 - padding),
            min(bounds.x1, rect.x1 + padding),
            min(bounds.y1, rect.y1 + padding),
        )
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, alpha=False)
        pixmap.save(str(out_path))
        return clip

    def expand_to_panel(self, page_index: int, rect: pymupdf.Rect) -> pymupdf.Rect:
        """Nới vùng cắt ra trọn khung nền tô màu bao quanh nó (nếu có).

        Khung mã và khung ghi chú thường có nền màu rộng hơn phần chữ. Cắt theo
        khung cho ảnh gọn và đúng như trong tài liệu, thay vì cắt sát mép chữ.
        """
        expanded = pymupdf.Rect(rect)
        area = rect.get_area()
        if area <= 0:
            return expanded
        height_limit = max(rect.height * 2.5, rect.height + 60)
        for region in self._shaded_regions(page_index):
            overlap = region & rect
            if overlap.is_empty or overlap.get_area() < 0.5 * area:
                continue
            if region.height <= height_limit:
                expanded |= region
        return expanded

    # --------------------------------------------------------- phân tích ----

    def _parsed(self) -> _Analysis:
        if self._analysis.pages is None:
            self._parse()
        return self._analysis

    def _parse(self) -> None:
        drafts = [self._read_page(index) for index in range(self.page_count)]
        running = self._running_keys(drafts)
        kept = [[block for block in blocks if not self._is_boilerplate(block, running)] for blocks in drafts]
        margins = self._right_margins(kept)

        pages: list[list[PageBlock]] = []
        size_votes: Counter = Counter()
        for page_index, blocks in enumerate(kept):
            margin = margins.get(round(self._doc[page_index].rect.width))
            reflow = self._reflow and not self.is_toc_page(page_index)
            finished = []
            for block in _join_wrapped(blocks, margin) if reflow else blocks:
                if not block.is_text:
                    finished.append(block)
                    continue
                for row in block.rows:
                    if not row.mono:
                        size_votes[row.size] += len(row.text)
                finished.extend(_paragraphs(block, margin if reflow else None))
            finished.sort(key=lambda item: (item.rect.y0, item.rect.x0))
            pages.append(finished)

        # Gán cỡ chữ trước: phiên khác thấy ``pages`` đã có thì mọi thứ đi kèm cũng đã có.
        self._analysis.body_size = size_votes.most_common(1)[0][0] if size_votes else 0.0
        self._analysis.pages = pages

    def _read_page(self, page_index: int) -> list[PageBlock]:
        page = self._doc[page_index]
        blocks: list[PageBlock] = []

        raw = page.get_text("rawdict", flags=_TEXT_FLAGS)
        for raw_block in raw.get("blocks", ()):
            if raw_block.get("type") != 0:
                continue
            segments = [_assemble_line(line) for line in raw_block.get("lines", ())]
            segments = [segment for segment in segments if segment is not None]
            if segments:
                blocks.append(_text_block(page_index, pymupdf.Rect(raw_block["bbox"]), segments))

        page_area = page.rect.get_area()
        for info in page.get_image_info():
            rect = pymupdf.Rect(info["bbox"]) & page.rect
            if rect.is_empty or rect.width < MIN_IMAGE_SIDE or rect.height < MIN_IMAGE_SIDE:
                continue
            if rect.get_area() >= BACKGROUND_PAGE_SHARE * page_area:
                continue  # ảnh nền phủ kín trang, không phải hình minh hoạ
            blocks.append(PageBlock(kind="image", page_index=page_index, rect=rect))
        return blocks

    # ------------------------------------------------------ header/footer ---

    def _in_margin_band(self, block: PageBlock) -> bool:
        bounds = self._doc[block.page_index].rect
        band = bounds.height * MARGIN_BAND_RATIO
        return block.rect.y1 <= bounds.y0 + band or block.rect.y0 >= bounds.y1 - band

    @staticmethod
    def _margin_key(block: PageBlock) -> str:
        if block.is_text:
            key = boilerplate.running_key(block.raw_text)
            return f"t:{key}" if key else ""
        r = block.rect
        return f"i:{round(r.x0 / 2)}:{round(r.y0 / 2)}:{round(r.x1 / 2)}:{round(r.y1 / 2)}"

    def _running_keys(self, pages: list[list[PageBlock]]) -> set[str]:
        """Khoá của các khối lặp lại ở lề trên/dưới của phần lớn số trang."""
        if len(pages) < 2:
            return set()
        seen: Counter = Counter()
        for blocks in pages:
            keys = {self._margin_key(block) for block in blocks if self._in_margin_band(block)}
            keys.discard("")
            seen.update(keys)
        needed = max(2, math.ceil(len(pages) * RUNNING_PAGE_SHARE))
        return {key for key, count in seen.items() if count >= needed}

    def _is_boilerplate(self, block: PageBlock, running: set[str]) -> bool:
        in_band = self._in_margin_band(block)
        if block.is_image:
            return in_band and self._margin_key(block) in running
        raw = block.raw_text
        # Nhãn "Trang N", dòng khớp trọn danh sách đã biết và khối chỉ gồm ký hiệu bị
        # loại ở mọi vị trí; mảnh của dòng liên hệ ("facebook.com"…) và khối không có
        # chữ Latin nào (chữ Hán, Hy Lạp…) chỉ bị loại khi nằm trong dải lề.
        if boilerplate.is_known_boilerplate(raw, in_band=in_band):
            return True
        return in_band and (self._margin_key(block) in running or boilerplate.is_page_number(raw))

    # ------------------------------------------------------------- lề phải --

    def _right_margins(self, pages: list[list[PageBlock]]) -> dict[int, float]:
        """Ước lượng lề phải của cột chữ, theo từng bề rộng trang.

        Văn bản canh đều hai bên có rất nhiều hàng kết thúc ở cùng một toạ độ —
        lấy toạ độ phổ biến nhất. Văn bản canh trái thì lấy hàng dài nhất.
        """
        edges: dict[int, list[float]] = {}
        for page_index, blocks in enumerate(pages):
            width = self._doc[page_index].rect.width
            for block in blocks:
                for row in block.rows:
                    if not row.mono and row.x1 >= width * LONG_ROW_RATIO:
                        edges.setdefault(round(width), []).append(row.x1)

        margins: dict[int, float] = {}
        for width, values in edges.items():
            mode, count = Counter(round(value) for value in values).most_common(1)[0]
            if count >= 3 and count >= 0.2 * len(values):
                margins[width] = max(value for value in values if round(value) == mode)
            else:
                margins[width] = max(values)
        return margins

    # ---------------------------------------------------------- nền tô màu --

    def _shaded_regions(self, page_index: int) -> list[pymupdf.Rect]:
        shaded = self._analysis.shaded
        if page_index not in shaded:
            page = self._doc[page_index]
            max_height = page.rect.height * SHADE_MAX_PAGE_SHARE
            rects = []
            for drawing in page.get_drawings():
                fill = drawing.get("fill")
                if not fill or all(channel >= WHITE_LEVEL for channel in fill):
                    continue
                rect = pymupdf.Rect(drawing["rect"])
                if SHADE_MIN_HEIGHT <= rect.height <= max_height and rect.width >= SHADE_MIN_WIDTH:
                    rects.append(rect)
            shaded[page_index] = _merge_stacked(rects)
        return shaded[page_index]


# --------------------------------------------------------------------------- #
# Dựng dòng từ ký tự
# --------------------------------------------------------------------------- #


@dataclass
class _Tally:
    """Đếm ký tự theo kiểu chữ để suy ra kiểu của cả hàng/khối."""

    visible: int = 0
    bold: int = 0
    #: Mẫu số của tỉ lệ đơn cách — bỏ các span chỉ gồm chữ số (số dòng của khung mã).
    lettered: int = 0
    mono: int = 0
    sizes: Counter = field(default_factory=Counter)

    def add(self, other: _Tally) -> None:
        self.visible += other.visible
        self.bold += other.bold
        self.lettered += other.lettered
        self.mono += other.mono
        self.sizes.update(other.sizes)

    @property
    def is_mono(self) -> bool:
        return self.lettered > 0 and self.mono >= STYLE_RATIO * self.lettered

    @property
    def is_bold(self) -> bool:
        return self.visible > 0 and self.bold >= STYLE_RATIO * self.visible

    @property
    def dominant_size(self) -> float:
        return self.sizes.most_common(1)[0][0] if self.sizes else 0.0


@dataclass
class _Segment:
    """Một "line" của PyMuPDF sau khi ghép ký tự — có thể chỉ là một phần của hàng."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    tally: _Tally
    #: Span chỉ gồm chữ số đứng đầu line (số dòng của khung mã).
    number: str = ""
    #: Toạ độ x của ký tự đầu tiên không thuộc số dòng; ``None`` nếu không có.
    body_x0: float | None = None
    #: Khoảng cách giữa hai ký tự đơn cách liền nhau (đo được trong line này).
    advances: list[float] = field(default_factory=list)
    #: Bề rộng của từ đầu tiên trong line (0 nếu không đo được).
    lead_width: float = 0.0


def _assemble_line(line: dict) -> _Segment | None:
    """Ghép các ký tự của một line, chèn khoảng trắng ở những chỗ có khoảng hở.

    PyMuPDF đôi khi bỏ sót khoảng trắng sau một số ký tự có dấu ("nhịphân").
    Khoảng trắng vẫn hiện diện trên trang dưới dạng khoảng hở giữa hai ký tự,
    nên ta khôi phục nó từ toạ độ thay vì đoán bằng từ điển.
    """
    pieces: list[str] = []
    tally = _Tally()
    previous_x1: float | None = None
    previous_size = 0.0
    previous_blank = True
    number = ""
    body_x0: float | None = None
    advances: list[float] = []
    # Từ đầu tiên: từ ký tự nhìn thấy đầu tiên tới khoảng trắng (thật hoặc khôi phục) kế tiếp.
    lead_x0: float | None = None
    lead_x1 = 0.0
    lead_done = False

    for span in line.get("spans", ()):
        chars = span.get("chars") or ()
        if not chars:
            continue
        size = float(span.get("size") or 0.0)
        flags = int(span.get("flags") or 0)
        font = str(span.get("font") or "")
        mono = bool(flags & _FLAG_MONO) or bool(_MONO_FONT.search(font))
        bold = bool(flags & _FLAG_BOLD) or bool(_BOLD_FONT.search(font))

        span_text = []
        first_visible_x: float | None = None
        previous_x0: float | None = None  # chỉ so trong cùng một span
        for char in chars:
            symbol = char["c"]
            x0, _, x1, _ = char["bbox"]
            blank = symbol.isspace()
            if mono and blank and x1 - x0 < MONO_FILLER_SPACE_EM * size:
                continue  # khoảng đệm căn cột của khung mã, không phải dấu cách thật
            space_before = False
            if not blank and not previous_blank and previous_x1 is not None:
                if x0 - previous_x1 > SPACE_GAP_EM * max(size, previous_size):
                    pieces.append(" ")
                    space_before = True
                elif mono and previous_x0 is not None:
                    advances.append(x0 - previous_x0)
            if lead_x0 is not None and (blank or space_before):
                lead_done = True
            elif not blank and not lead_done:
                lead_x0 = x0 if lead_x0 is None else lead_x0
                lead_x1 = max(lead_x1, x1)
            if not blank and first_visible_x is None:
                first_visible_x = x0
            pieces.append(symbol)
            span_text.append(symbol)
            previous_x1, previous_size, previous_blank = x1, size, blank
            previous_x0 = x0

        joined = "".join(span_text).strip()
        visible = sum(1 for symbol in joined if not symbol.isspace())
        tally.visible += visible
        tally.bold += visible if bold else 0
        tally.sizes[round(size * 2) / 2] += visible
        if not joined.isdigit():
            tally.lettered += visible
            tally.mono += visible if mono else 0

        if joined and body_x0 is None:
            if joined.isdigit() and not number:
                number = joined  # span số đứng đầu: có thể là số dòng
            else:
                body_x0 = first_visible_x

    text = " ".join("".join(pieces).split())
    if not text:
        return None
    x0, y0, x1, y1 = line["bbox"]
    return _Segment(
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        tally=tally,
        number=number,
        body_x0=body_x0,
        advances=advances,
        lead_width=0.0 if lead_x0 is None else max(0.0, lead_x1 - lead_x0),
    )


def _text_block(page_index: int, rect: pymupdf.Rect, segments: list[_Segment]) -> PageBlock:
    rows, tally = _group_rows(segments)
    return PageBlock(
        kind="text",
        page_index=page_index,
        rect=rect,
        rows=tuple(rows),
        size=tally.dominant_size,
        mono=tally.is_mono,
        bold=tally.is_bold,
    )


def _group_rows(segments: list[_Segment]) -> tuple[list[Row], _Tally]:
    """Gộp các mảnh cùng hàng: "3" (số dòng) + "a. mid = …" → "3 a. mid = …"."""
    groups: list[list[_Segment]] = []
    for segment in segments:
        for group in reversed(groups):
            if _same_row(group, segment):
                group.append(segment)
                break
        else:
            groups.append([segment])

    rows: list[Row] = []
    block_tally = _Tally()
    for group in groups:
        group.sort(key=lambda item: item.x0)
        tally = _Tally()
        for segment in group:
            tally.add(segment.tally)
        block_tally.add(tally)
        x0 = min(segment.x0 for segment in group)
        # Số dòng chỉ tính khi nó mở đầu hàng; nội dung bắt đầu ở mảnh đầu tiên có chữ.
        body_x0 = next((segment.body_x0 for segment in group if segment.body_x0 is not None), None)
        advances = [advance for segment in group for advance in segment.advances]
        rows.append(
            Row(
                text=" ".join(segment.text for segment in group),
                x0=x0,
                y0=min(segment.y0 for segment in group),
                x1=max(segment.x1 for segment in group),
                y1=max(segment.y1 for segment in group),
                size=tally.dominant_size,
                mono=tally.is_mono,
                bold=tally.is_bold,
                line_number=group[0].number,
                body_x0=x0 if body_x0 is None else body_x0,
                advance=statistics.median(advances) if advances else 0.0,
                lead_width=group[0].lead_width,  # từ đầu tiên của hàng nằm ở mảnh ngoài cùng bên trái
            )
        )
    rows.sort(key=lambda row: ((row.y0 + row.y1) / 2, row.x0))
    return rows, block_tally


def _same_row(group: list[_Segment], segment: _Segment) -> bool:
    top = min(item.y0 for item in group)
    bottom = max(item.y1 for item in group)
    overlap = min(bottom, segment.y1) - max(top, segment.y0)
    shortest = min(bottom - top, segment.y1 - segment.y0)
    return shortest > 0 and overlap >= ROW_OVERLAP_RATIO * shortest


# --------------------------------------------------------------------------- #
# Nối dòng thành đoạn
# --------------------------------------------------------------------------- #


def _paragraphs(block: PageBlock, right_margin: float | None) -> list[PageBlock]:
    """Tách một khối của PyMuPDF thành các đoạn văn, mỗi đoạn một ``PageBlock``.

    PyMuPDF gom dòng thành khối theo quy tắc riêng và quy tắc đó đổi theo phiên
    bản: cùng một trang, bản này trả "đoạn văn + nhãn *Ví dụ:*" trong một khối,
    bản khác tách làm hai. Ở đây ranh giới đoạn do chính hình học quyết định —
    một hàng chỉ thuộc đoạn đang mở khi hàng trước nó bị ngắt mềm.

    Hai trường hợp giữ nguyên khối: mã nguồn (từng dòng đều là ngắt cứng, khối
    phải đi cùng nhau) và khi không nối dòng (``right_margin`` là ``None``).
    """
    if right_margin is None or block.mono or len(block.rows) < 2:
        return [replace(block, text=clean_display_text(_join_rows(block.rows, right_margin)))]

    groups: list[list[Row]] = [[block.rows[0]]]
    for previous, current in zip(block.rows, block.rows[1:], strict=False):
        if _is_soft_wrap(previous, current, right_margin):
            groups[-1].append(current)
        else:
            groups.append([current])
    if len(groups) == 1:
        return [replace(block, text=clean_display_text(_join_rows(block.rows, right_margin)))]

    paragraphs = []
    for rows in groups:
        size, mono, bold = _style_of(rows)
        paragraphs.append(
            PageBlock(
                kind="text",
                page_index=block.page_index,
                rect=pymupdf.Rect(
                    min(row.x0 for row in rows),
                    min(row.y0 for row in rows),
                    max(row.x1 for row in rows),
                    max(row.y1 for row in rows),
                ),
                rows=tuple(rows),
                text=clean_display_text(_join_rows(tuple(rows), right_margin)),
                size=size,
                mono=mono,
                bold=bold,
            )
        )
    return paragraphs


def _join_wrapped(blocks: list[PageBlock], right_margin: float | None) -> list[PageBlock]:
    """Gộp lại đoạn văn mà PyMuPDF chia thành nhiều khối.

    PyMuPDF 1.24 cắt một mục danh sách có thụt treo ("• …" rồi hàng sau thẳng
    với chữ) thành hai khối, còn PyMuPDF 2.x giữ chung một khối. Khối sau được
    nối vào khối trước khi hàng đầu của nó là phần ngắt mềm của hàng cuối khối
    trước — cùng tiêu chí với ``_paragraphs`` — nên kết quả không phụ thuộc
    phiên bản PyMuPDF.
    """
    if right_margin is None:
        return blocks
    joined: list[PageBlock] = []
    for block in blocks:
        if joined and _continues(joined[-1], block, right_margin):
            previous = joined[-1]
            rows = previous.rows + block.rows
            size, mono, bold = _style_of(rows)
            joined[-1] = replace(previous, rect=previous.rect | block.rect, rows=rows, size=size, mono=mono, bold=bold)
        else:
            joined.append(block)
    return joined


def _continues(previous: PageBlock, block: PageBlock, right_margin: float) -> bool:
    """Hàng đầu của ``block`` có phải phần nối tiếp ngắt mềm của hàng cuối ``previous``?"""
    if not (previous.is_text and block.is_text and previous.rows and block.rows):
        return False
    last, first = previous.rows[-1], block.rows[0]
    pitch = first.y0 - last.y0
    if not 0 < pitch <= WRAP_MAX_PITCH_EM * max(last.size, first.size, 1.0):
        return False  # khối sau không nằm ngay dưới: không phải dòng kế tiếp của đoạn
    return _is_soft_wrap(last, first, right_margin)


def _style_of(rows: Sequence[Row]) -> tuple[float, bool, bool]:
    """Cỡ chữ phổ biến nhất, có phải chữ đơn cách, có in đậm — cân theo số ký tự."""
    weight = sum(len(row.text) for row in rows) or 1
    sizes: Counter = Counter()
    for row in rows:
        sizes[row.size] += len(row.text)
    mono = sum(len(row.text) for row in rows if row.mono) >= STYLE_RATIO * weight
    bold = sum(len(row.text) for row in rows if row.bold) >= STYLE_RATIO * weight
    return sizes.most_common(1)[0][0], mono, bold


def _join_rows(rows: tuple[Row, ...], right_margin: float | None) -> str:
    """Ghép các hàng của một khối; hàng bị ngắt mềm được nối bằng khoảng trắng."""
    if not rows:
        return ""
    parts = [rows[0].text]
    for previous, current in zip(rows, rows[1:], strict=False):
        if right_margin is not None and _is_soft_wrap(previous, current, right_margin):
            hyphenated = previous.text.endswith("-") and previous.text[-2:-1].isalpha()
            parts.append("" if hyphenated else " ")
        else:
            parts.append("\n")
        parts.append(current.text)
    return "".join(parts)


def _is_soft_wrap(previous: Row, current: Row, right_margin: float) -> bool:
    """Hàng ``previous`` xuống dòng chỉ vì hết chỗ, không phải vì hết đoạn.

    Tiêu chí: từ đầu tiên của hàng sau, cộng một khoảng trắng, không thể đặt vừa
    vào phần còn trống ở cuối hàng trước — đúng quy tắc xuống dòng của trình dàn
    trang, nên dùng được cho cả văn bản canh đều lẫn canh trái. Bề rộng của từ
    được đo từ toạ độ các ký tự của nó. Ước lượng theo bề rộng ký tự trung bình
    của hàng trước (chỉ dùng khi không đo được) có thể hụt tới khoảng 20 % — trung
    bình ấy tính cả dấu cách và các chữ hẹp — và văn bản canh trái khi đó bị cắt
    đôi giữa câu.
    """
    if previous.mono or current.mono:
        return False  # mã nguồn: giữ nguyên từng dòng
    if _LIST_START.match(current.text) or _DOT_LEADER_END.search(previous.text):
        return False  # mục danh sách mới, hoặc một dòng của mục lục
    if abs(current.size - previous.size) > 0.6:
        return False  # đổi cỡ chữ: hai thành phần khác nhau
    em = max(current.size, 1.0)
    allowed_indent = HANGING_INDENT_EM if _LIST_START.match(previous.text) else PARAGRAPH_INDENT_EM
    if current.x0 > previous.x0 + allowed_indent * em:
        return False  # hàng sau thụt vào: đoạn mới

    words = current.text.split()
    if not words or not previous.text:
        return False
    if current.lead_width > 0:
        needed = current.lead_width + WORD_SPACE_EM * em
    else:
        char_width = (previous.x1 - previous.x0) / len(previous.text)
        needed = char_width * (len(words[0]) + 1)
    return previous.x1 + needed > right_margin + 0.5


# --------------------------------------------------------------------------- #
# Hình chữ nhật
# --------------------------------------------------------------------------- #


def _merge_stacked(rects: list[pymupdf.Rect]) -> list[pymupdf.Rect]:
    """Gộp các dải nền xếp chồng (mỗi dòng mã một dải) thành một khung liền."""
    merged: list[pymupdf.Rect] = []
    for rect in sorted(rects, key=lambda item: (item.y0, item.x0)):
        for index, region in enumerate(merged):
            x_overlap = min(region.x1, rect.x1) - max(region.x0, rect.x0)
            touching = rect.y0 <= region.y1 + SHADE_MERGE_GAP and rect.y1 >= region.y0
            if touching and x_overlap >= 0.6 * min(region.width, rect.width):
                merged[index] = region | rect
                break
        else:
            merged.append(pymupdf.Rect(rect))
    return merged
