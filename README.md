<div align="center">

# Khánh AI Notebook

**Hỏi tài liệu PDF theo tên mục hoặc từ khóa, nhận lại đúng nội dung gốc kèm số trang**

[Bài viết đầy đủ trên Notion](https://www.notion.so/42dadf769ce0812ebdd7cdb391ffc5a1) · [Hồ sơ tác giả](https://github.com/giakhanh22102004abcd-cmyk) · Vai trò: **Trưởng nhóm**

| **~4 ms** | **96,5%** | **450** | **0** |
|:---:|:---:|:---:|:---:|
| tìm kiếm, tài liệu 200 trang | độ phủ kiểm thử | ca kiểm thử | lời gọi mô hình ngôn ngữ |

</div>

## Tóm tắt

Ứng dụng trả lời câu hỏi trên tài liệu PDF bằng chính nội dung nguyên văn của tài liệu (văn bản, hình, khung mã, khung ghi chú) theo đúng thứ tự bản gốc, kèm số trang. Không dùng mô hình ngôn ngữ nên không có nội dung bịa. Tìm theo nội dung dùng BM25 tự cài đặt, hỗ trợ tiếng Việt có dấu và không dấu; kiến trúc ba tầng tách xử lý PDF khỏi giao diện.

## 1. Giới thiệu

**Bài toán.** Tìm lại một mục hay một khái niệm trong PDF bài giảng hàng trăm trang, giữ nguyên bố cục khung mã và hình, xử lý tiếng Việt bị dính chữ khi trích từ PDF.

**Mục tiêu.**

1. Nhận diện tiêu đề nhiều cấp và đúng phạm vi mục.
2. Giữ đúng thứ tự văn bản, hình, khung mã.
3. BM25 không phân biệt dấu.
4. Nhanh từ câu hỏi thứ hai, kiểm thử đầy đủ.

## 2. Phương pháp và kiến trúc

- **Tầng xử lý PDF:** ký tự → dòng → đoạn, khôi phục khoảng trắng từ tọa độ, loại header/footer, phân loại khối, cắt ảnh.
- **Tầng nghiệp vụ:** câu hỏi → câu trả lời, lưu trữ theo phiên.
- **Tầng giao diện:** nơi duy nhất dùng Streamlit.
- **Tìm kiếm:** BM25 tự cài đặt, bộ nhớ đệm chỉ mục.

## 3. Kết quả

| Hạng mục | Kết quả |
|---|---|
| Tìm theo nội dung, các lần sau | 0,8 ms (2 trang) · 4 ms (200 trang) |
| Mở tài liệu 200 trang | khoảng 1 giây |
| Kiểm thử | 450 ca, độ phủ dòng 96,5% |
| CI | Linux và Windows, Python 3.10 và 3.12, Docker health check |

## 4. Giới hạn và hướng tiếp theo

**Giới hạn.**

- Cần PDF có lớp văn bản, chưa có OCR.
- Tìm theo từ khóa, chưa theo ngữ nghĩa.

**Hướng tiếp theo.**

1. Nối kho vector để tìm theo ngữ nghĩa.
2. Thêm OCR.
3. Hỏi trên nhiều tài liệu cùng lúc.

## 5. Tài liệu tham khảo

1. Robertson S., Zaragoza H. (2009). *The Probabilistic Relevance Framework: BM25 and Beyond.* Foundations and Trends in IR.
2. Manning C. D., Raghavan P., Schütze H. (2008). *Introduction to Information Retrieval.* Cambridge University Press.
3. Artifex. *PyMuPDF Documentation.*
4. W3C (2023). *Web Content Accessibility Guidelines (WCAG) 2.2.*

Kiến trúc: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Đo tốc độ: [docs/BENCHMARK.md](docs/BENCHMARK.md) · Tham khảo thiết kế: [docs/DESIGN_REFERENCES.md](docs/DESIGN_REFERENCES.md).

---

## 6. Phụ lục kỹ thuật

Cài đặt, cách dùng, cấu trúc mã nguồn và kiểm thử.

### Tổng quan sản phẩm

Hỏi một tài liệu PDF **theo tên mục hoặc từ khoá** và nhận lại đúng nội dung —
văn bản, hình, khung mã, khung ghi chú — **theo đúng thứ tự trong bản gốc**, kèm
số trang để đối chiếu.

```text
Bạn gõ:      4. Giả mã
Ứng dụng:    tiêu đề mục → ảnh khung mã cắt nguyên từ PDF, kèm bản chữ để sao chép

Bạn gõ:      đệ quy
Ứng dụng:    các đoạn văn khớp nhất, tô sáng từ khớp, gom theo mục, kèm số trang
```

Ứng dụng viết bằng [Streamlit](https://streamlit.io) và
[PyMuPDF](https://pymupdf.readthedocs.io). Nó không gọi mô hình ngôn ngữ nào:
mọi câu trả lời đều là nội dung nguyên văn của tài liệu, nên không có chuyện
"bịa" nội dung.

| Xem một mục | Tìm theo nội dung |
| --- | --- |
| ![Một mục có khung mã](docs/images/02-xem-mot-muc.jpg) | ![Kết quả tìm theo nội dung](docs/images/03-tim-theo-noi-dung.jpg) |

> Phiên bản 2.0.0 là bản viết lại toàn bộ của loạt V52–V58. Những gì đã thay đổi
> nằm trong [CHANGELOG.md](CHANGELOG.md).

### Mục lục

1. [Tính năng](#tính-năng)
2. [Bắt đầu nhanh](#bắt-đầu-nhanh)
3. [Cách dùng](#cách-dùng)
4. [Cấu trúc dự án](#cấu-trúc-dự-án)
5. [Cấu hình](#cấu-hình)
6. [Kiểm thử và chất lượng mã](#kiểm-thử-và-chất-lượng-mã)
7. [Hiệu năng](#hiệu-năng)
8. [Kho vector (tuỳ chọn)](#kho-vector-tuỳ-chọn)
9. [Giới hạn hiện tại](#giới-hạn-hiện-tại)
10. [Tài liệu thêm](#tài-liệu-thêm)

### Tính năng

| Bạn gõ | Bạn nhận được |
| --- | --- |
| `4. Giả mã`, `III.2. Chunking`, `mục 4` | Nội dung mục đó tới trước tiêu đề kế tiếp; mục cha (`III.`) chỉ gồm phần mở đầu, trước mục con đầu tiên (`III.1.`) |
| `Giả mã`, `Cài đặt` (không kèm số) | Mục có tên khớp nhất; gõ sai nhẹ (`Giá mã`) vẫn tìm được |
| `đệ quy`, `de quy` (từ khoá, có dấu hay không đều được) | Các đoạn văn khớp nhất, khi không có mục nào tên như vậy |
| `tìm: vòng lặp` | Ép tìm theo nội dung, kể cả khi có mục mang tên đó |
| `Mục lục` | Trang mục lục của tài liệu; nếu không có thì dàn ý dựng từ các tiêu đề |
| `Hình 2`, `Figure 3` | Hình đó cùng chú thích |

- **Đúng thứ tự bản gốc.** Văn bản giữ dạng chữ (đọc, tìm, sao chép được). Hình,
  khung mã có đánh số dòng và khung ghi chú được cắt nguyên vùng thành ảnh, vì
  trích chữ sẽ làm hỏng bố cục của chúng.
- **Tìm theo nội dung.** Xếp hạng bằng BM25 tự cài đặt. Gõ không dấu vẫn tìm
  được; gõ có dấu thì kết quả đúng dấu được ưu tiên. Từ khớp được tô sáng, kết
  quả gom theo mục và có nút mở cả mục để đọc trong ngữ cảnh.
- **Mã vẫn sao chép được.** Mỗi ảnh khung mã có phần "Sao chép mã (dạng văn bản)"
  với thụt lề được dựng lại từ toạ độ; khung mã vắt qua hai trang vẫn cho một
  đoạn mã liền.
- **Tiếng Việt không dính chữ.** Khoảng trắng được khôi phục từ khoảng hở thật
  giữa các ký tự trên trang chứ không đoán bằng quy tắc; `pdf/spacing.py` chỉ
  còn giữ một bảng dự phòng nhỏ gồm các phép thay thế chính xác.
- **Sạch header/footer.** Chữ lặp lại ở lề trên/dưới của các trang và số trang
  được loại tự động; đoạn văn của thân bài được giữ nguyên.
- **Biết nói "không tìm thấy".** Khi không có gì phù hợp, ứng dụng nói rõ và gợi
  ý các mục gần nhất để bấm.
- **Nhanh từ câu hỏi thứ hai.** Kết quả phân tích tài liệu được nhớ lại, xem
  [Hiệu năng](#hiệu-năng).
- **Riêng tư theo phiên.** Mỗi phiên trình duyệt có thư mục tạm riêng; dữ liệu
  của phiên không hoạt động quá 24 giờ được dọn tự động.
- **Giao diện gọn, dễ dùng.** Nền trắng và một màu nhấn; mọi cặp chữ/nền đạt
  tương phản WCAG 2.2 AA (có kiểm thử tự động); nút cao tối thiểu 44 px; toàn bộ
  nhãn bằng tiếng Việt, kể cả ô tải tệp; trên điện thoại thanh bên tự gập lại.
  Chi tiết ở [docs/DESIGN_REFERENCES.md](docs/DESIGN_REFERENCES.md).

### Bắt đầu nhanh

Cần Python 3.10 trở lên.

**Cách 1 — dùng script (Windows PowerShell).** Script tạo môi trường ảo `.venv`
ở lần chạy đầu, cài thư viện rồi mở ứng dụng. Nó không xoá hay ghi đè tệp nào.

```powershell
.\scripts\start.ps1
```

Nếu PowerShell báo `running scripts is disabled on this system`, hãy chạy
`powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1` — thiết lập này
chỉ áp dụng cho đúng lần chạy đó và không đổi cấu hình của máy.

**Cách 2 — tự chạy từng bước.** Các lệnh dưới gọi thẳng Python trong `.venv`
nên không cần kích hoạt môi trường ảo (`Activate.ps1` cũng có thể bị chặn như
trên); pip được nâng cấp trước khi cài thư viện.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Trên Linux/macOS, Python của môi trường ảo là `.venv/bin/python`.

**Cách 3 — Docker.**

```powershell
docker build -t khanh-ai-notebook .
docker run --rm -p 8501:8501 khanh-ai-notebook
```

Ứng dụng mở tại <http://localhost:8501>. Chưa có PDF trong tay? Nhấn
**"Dùng thử với tài liệu mẫu"** ở màn hình đầu.

![Màn hình chào](docs/images/01-man-hinh-chao.jpg)

### Cách dùng

1. **Tải tài liệu lên:** thả tệp PDF vào ô giữa trang (lần đầu) hoặc ô *Thêm
   tài liệu PDF* ở thanh bên. Tệp được thêm ngay, không cần bấm thêm nút nào
   (tối đa 50 MB mỗi tệp; thêm được nhiều tệp và chuyển qua lại trong danh sách
   tài liệu ở thanh bên).
2. **Hỏi** bằng một trong ba cách: gõ tên mục hoặc từ khoá vào ô tìm rồi nhấn
   Enter (hoặc nút *Tìm*), bấm một gợi ý, hoặc bấm một dòng trong *Dàn ý* ở thanh
   bên — mục đang đọc được tô nền trong dàn ý.
3. **Đọc.** Phía trên câu trả lời là dòng nguồn: tên tệp, khoảng trang, số khối
   văn bản và số ảnh đã cắt. Cuối mỗi mục có nút *Mục trước* / *Mục tiếp* để đọc
   liền một mạch. Các câu hỏi đã xem nằm ở *Đã xem gần đây*.

Khung *Thiết lập* ở cuối thanh bên gom các việc ít dùng: đổi tên notebook, *Hiện
thông tin kỹ thuật* (dữ liệu thô của câu trả lời, khi cần tìm lỗi) và *Xoá
notebook…* (xoá mọi tệp của phiên sau một bước xác nhận).

### Cấu trúc dự án

```text
khanh-ai-notebook/
├── app.py                    Điểm vào: `streamlit run app.py`
├── ai_notebook/              Mã nguồn
│   ├── config.py             Thiết lập và biến môi trường
│   ├── models.py             Kiểu dữ liệu dùng chung giữa các tầng
│   ├── pdf/                  Tầng xử lý PDF (không biết gì về Streamlit)
│   │   ├── backend.py          nạp PyMuPDF (tên `pymupdf` hoặc `fitz`)
│   │   ├── document.py         đọc trang: ký tự → dòng → đoạn; cắt ảnh; bộ nhớ đệm
│   │   ├── headings.py         nhận diện và so khớp tiêu đề mục
│   │   ├── sections.py         tìm phạm vi của một mục
│   │   ├── classify.py         phân loại khối: mã, chú thích, khung ghi chú
│   │   ├── interleave.py       dựng nội dung mục theo thứ tự bản gốc
│   │   ├── search.py           tìm theo nội dung bằng BM25
│   │   ├── figures.py          tìm hình theo số
│   │   ├── toc.py              trang mục lục
│   │   └── text.py, spacing.py, boilerplate.py   xử lý chuỗi
│   ├── services/             Tầng nghiệp vụ
│   │   ├── query.py            câu hỏi → câu trả lời
│   │   └── storage.py          tệp tải lên và ảnh, theo từng phiên
│   ├── ui/                   Tầng giao diện (nơi duy nhất dùng Streamlit)
│   │   ├── page.py             lắp ráp trang
│   │   ├── sidebar.py          nguồn, dàn ý, lịch sử, thiết lập
│   │   ├── reader.py           ô hỏi, gợi ý, câu trả lời
│   │   ├── uploads.py          ô tải tệp: lưu và thêm tệp ngay khi thả
│   │   ├── components.py       dựng HTML và vẽ câu trả lời
│   │   ├── state.py            trạng thái phiên
│   │   ├── theme.py, styles.css   bảng màu và CSS
│   │   └── data.py, compat.py     bộ đệm; khác biệt giữa các bản Streamlit
│   └── vectorstore/          Kho vector ChromaDB (tuỳ chọn, chưa nối vào giao diện)
├── tests/                    Bộ kiểm thử (pytest)
├── samples/                  Tài liệu mẫu (do dự án tự soạn)
├── scripts/
│   ├── start.ps1             Cài đặt và chạy trên Windows
│   ├── check.ps1             Chạy lint, kiểm tra định dạng và kiểm thử
│   ├── benchmark.py          Đo tốc độ
│   └── make_sample_pdf.py    Dựng lại tài liệu mẫu
├── docs/                     Kiến trúc, tham khảo thiết kế, số đo, ảnh màn hình
├── .github/workflows/ci.yml  Kiểm tra tự động (GitHub Actions)
├── Dockerfile                Ảnh chạy ứng dụng
├── .streamlit/config.toml    Chủ đề và thiết lập máy chủ Streamlit
├── CHANGELOG.md              Lịch sử thay đổi
├── .gitattributes, .gitignore, .dockerignore
└── pyproject.toml, requirements*.txt
```

Phụ thuộc chỉ đi một chiều: `config → models → pdf → services → ui` (tầng sau
dùng tầng trước). Chi tiết và lý do của từng quyết định nằm trong
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

### Cấu hình

Thiết lập mặc định nằm trong [`ai_notebook/config.py`](ai_notebook/config.py).
Bốn giá trị có thể đổi bằng biến môi trường mà không sửa mã:

| Biến môi trường | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `AI_NOTEBOOK_RUNTIME_DIR` | `runtime/` trong dự án | Nơi lưu tệp tải lên và ảnh đã cắt |
| `AI_NOTEBOOK_PDF_ZOOM` | `2.0` | Độ phóng khi cắt ảnh (2.0 = 144 dpi) |
| `AI_NOTEBOOK_REFLOW` | `true` | Nối các dòng bị ngắt mềm thành đoạn văn |
| `AI_NOTEBOOK_SHOW_COPY_TEXT` | `false` | Hiện khung văn bản trích xuất của cả mục |

```powershell
$env:AI_NOTEBOOK_RUNTIME_DIR = "D:\du-lieu-tam"; .\.venv\Scripts\python.exe -m streamlit run app.py
```

Màu sắc được khai báo một lần trong `ai_notebook/ui/theme.py` (`PALETTE`);
`.streamlit/config.toml` lặp lại bốn màu nền tảng cho các thành phần gốc của
Streamlit, và một kiểm thử bảo đảm hai nơi luôn khớp nhau. Giới hạn kích thước
tệp cũng phải khớp ở hai nơi: `max_upload_mb` và `server.maxUploadSize`.

### Kiểm thử và chất lượng mã

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

Nếu dùng `.venv` tạo ở Cách 1 hoặc Cách 2, hãy gọi Python của nó:
`.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` rồi
`.\.venv\Scripts\python.exe -m pytest`.

Chạy cả lint, kiểm tra định dạng và kiểm thử kèm độ phủ bằng một lệnh:

```powershell
.\scripts\check.ps1
```

`check.ps1` dùng `.venv` nếu có (không thì dùng `python` trên PATH); khi môi
trường đó thiếu ruff hay pytest, script dừng lại và nói rõ cần cài gì. Nếu
PowerShell chặn chạy script, dùng
`powershell -ExecutionPolicy Bypass -File .\scripts\check.ps1` như ở phần
[Bắt đầu nhanh](#bắt-đầu-nhanh).

Bộ kiểm thử có 450 ca (449 đạt, 1 bỏ qua), độ phủ dòng 96,5 %, gồm ba lớp:

- **Đơn vị** — xử lý chuỗi, nhận diện tiêu đề, phân loại khối, BM25, dựng HTML,
  trạng thái phiên, độ tương phản màu theo WCAG.
- **Trên PDF thật** — tài liệu mẫu tiếng Việt do dự án tự soạn (`samples/`) và
  các PDF dựng ngay trong lúc chạy (mục nhiều cấp, hình có chú thích, khung ghi
  chú, trang mục lục, header/footer).
- **Cả ứng dụng** — `tests/test_app.py` chạy ứng dụng bằng
  `streamlit.testing.v1.AppTest`: mở tài liệu, hỏi, tìm, bấm gợi ý, xoá notebook.
  Bỏ qua lớp này bằng `python -m pytest -m "not ui"`.

Ca bị bỏ qua thuộc cặp kiểm thử `chromadb` loại trừ nhau: một ca chỉ chạy khi
`chromadb` dùng được, ca kia chỉ chạy khi không, nên lần chạy nào cũng có đúng
một ca của cặp này bị bỏ qua.

Tài liệu mẫu được dựng lại bằng `python scripts/make_sample_pdf.py`. Script cần
năm tệp phông DejaVu: `DejaVuSerif.ttf`, `DejaVuSerif-Bold.ttf`,
`DejaVuSerif-Italic.ttf`, `DejaVuSans.ttf` và `DejaVuSansMono.ttf`. Mỗi tệp được
tìm riêng: trước hết trong thư mục `--font-dir`, rồi trong matplotlib nếu đã cài
(matplotlib kèm đủ cả năm tệp), rồi trong các thư mục phông thường gặp của
Linux/macOS. Nhiều ca kiểm thử dựa vào nội dung và bố cục của tài liệu này, nên
sau khi dựng lại cần chạy lại `python -m pytest`.

| Công cụ | Vai trò | Cấu hình |
| --- | --- | --- |
| [ruff](https://docs.astral.sh/ruff/) | Lint (`E, F, I, B, UP, SIM`) và định dạng | `pyproject.toml` |
| pytest-cov | Kiểm thử thất bại nếu độ phủ dưới 90 % | `pyproject.toml` |
| GitHub Actions | Bốn việc chạy song song: lint; kiểm thử trên Linux/Windows × Python 3.10/3.12; kiểm thử với phiên bản thấp nhất; build ảnh Docker và chờ health check | `.github/workflows/ci.yml` |
| Docker | `python:3.12-slim`, chạy bằng người dùng thường, có health check | `Dockerfile` |

Các môi trường đã chạy đạt toàn bộ kiểm thử:

| Hệ điều hành | Python | Streamlit | PyMuPDF |
| --- | --- | --- | --- |
| Windows 11 | 3.11 | 1.35.0 | 1.24.0 |
| Windows 11 | 3.11 | 1.68.0 | 2.2 |
| Linux (container) | 3.12 | 1.68.0 | 2.2 |

GitHub Actions chạy quy trình kiểm tra trong `.github/workflows/ci.yml` ở mỗi
lần đẩy mã lên nhánh `main` và ở mỗi pull request; kết quả nằm ở thẻ *Actions*
của kho mã. Python 3.10 với đúng các phiên bản thấp nhất (Streamlit 1.35,
PyMuPDF 1.24) được kiểm ở đó, trong job `minimum`.

> **Nếu pytest lỗi ngay khi khởi động** với thông báo kiểu
> `ModuleNotFoundError: No module named '….pytest_plugin'`: đó là một plugin
> pytest hỏng trong môi trường Python của máy, không liên quan đến dự án. Dùng
> môi trường ảo sạch (`.venv`), hoặc tắt việc tự nạp plugin:
>
> ```powershell
> $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"; python -m pytest
> ```

### Hiệu năng

Đo bằng `python scripts/benchmark.py` trên một tài liệu 200 trang dựng tự động
(trung vị của 7 lần chạy; bảng đầy đủ ở [docs/BENCHMARK.md](docs/BENCHMARK.md)):

| Thao tác | Lần đầu | Các lần sau |
| --- | ---: | ---: |
| Xem một mục | ≈ 1,1 giây | ≈ 2 ms |
| Tìm theo nội dung | ≈ 1,2 giây | ≈ 4 ms |

"Lần đầu" phải phân tích cả 200 trang (≈ 4,8 ms mỗi trang). Kết quả phân tích,
danh sách tiêu đề và chỉ mục tìm kiếm được nhớ theo tệp (đường dẫn, thời điểm
sửa, kích thước), nên các câu hỏi sau không phải làm lại. Một truy vấn BM25 trên
840 đoạn văn mất khoảng 2 ms.

Số liệu phụ thuộc máy và những gì máy đang chạy cùng lúc: hai lượt đo liền nhau
trên cùng một máy rảnh vẫn có thể lệch nhau khoảng 20 %. Hãy chạy lại lệnh trên
để có con số của máy bạn.

### Kho vector (tuỳ chọn)

`ai_notebook.vectorstore.ChromaVectorStore` là lớp bọc gọn quanh ChromaDB (thêm
đoạn văn kèm vector, tìm theo độ tương đồng, thống kê, xoá). Nó là nền cho bước
tìm kiếm ngữ nghĩa và **chưa được nối vào giao diện**; ứng dụng chạy bình thường
khi không cài nó.

```powershell
python -m pip install -r requirements-rag.txt
```

Cần `chromadb >= 0.5` — các bản 0.4.x không chạy được với NumPy 2.

### Giới hạn hiện tại

- **PDF phải có lớp chữ.** Tệp chỉ gồm ảnh quét cần được nhận dạng chữ (OCR)
  trước; ứng dụng phát hiện và báo trường hợp này.
- **Mục phải có tiêu đề đánh số** dạng `1. Tên mục`, `III.2. Tên mục` hoặc
  `2.1. Tên mục`. Tài liệu chỉ dùng tiêu đề không số sẽ không có dàn ý (tìm theo
  nội dung vẫn dùng được).
- **Nhận diện khung mã và khung ghi chú dựa trên quy tắc** (phông đơn cách, nền
  tô màu, và một danh sách tên khung đã biết trong `pdf/classify.py`, được tinh
  chỉnh cho các bài giảng RAG của AI VIET NAM). Tài liệu trình bày khác hẳn có
  thể cần bổ sung quy tắc.
- **Bố cục nhiều cột** chưa được kiểm thử. Lề phải được ước lượng chung cho mọi
  trang cùng khổ, nên dòng trong một cột hẹp có thể không được nối lại thành
  đoạn.
- **Tìm theo từ khoá, chưa theo ý nghĩa.** "Đệ quy" không tìm ra đoạn chỉ viết
  "hàm tự gọi lại chính nó". Tìm theo ý nghĩa cần mô hình tạo vector, chưa có
  trong bản này.
- **Bộ nhớ đệm nằm trong tiến trình**, không chia sẻ giữa nhiều máy chủ.

### Tài liệu thêm

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — các tầng, luồng dữ liệu, cách đọc
  PDF, BM25, bộ nhớ đệm và các quyết định thiết kế.
- [docs/DESIGN_REFERENCES.md](docs/DESIGN_REFERENCES.md) — tài liệu tham khảo về
  thiết kế web/UX và cách từng nguyên tắc được áp dụng vào giao diện.
- [docs/BENCHMARK.md](docs/BENCHMARK.md) — kết quả đo tốc độ.
- [CHANGELOG.md](CHANGELOG.md) — lịch sử thay đổi.
