# Kiến trúc

Tài liệu này giải thích mã nguồn được tổ chức thế nào và **vì sao** — đủ để một
người mới đọc xong biết phải sửa ở đâu.

1. [Tổng quan](#1-tổng-quan)
2. [Các tầng](#2-các-tầng)
3. [Đường đi của một câu hỏi](#3-đường-đi-của-một-câu-hỏi)
4. [Đọc PDF](#4-đọc-pdf)
5. [Tìm theo nội dung (BM25)](#5-tìm-theo-nội-dung-bm25)
6. [Bộ nhớ đệm](#6-bộ-nhớ-đệm)
7. [Lưu trữ theo phiên](#7-lưu-trữ-theo-phiên)
8. [Giao diện](#8-giao-diện)
9. [Kiểm thử và công cụ](#9-kiểm-thử-và-công-cụ)
10. [Các quyết định thiết kế](#10-các-quyết-định-thiết-kế)
11. [Mở rộng](#11-mở-rộng)

## 1. Tổng quan

Ứng dụng nhận một tệp PDF và một câu hỏi ngắn, rồi trả về **nguyên văn** phần
tài liệu tương ứng. Không có mô hình ngôn ngữ nào tham gia: mọi câu trả lời đều
truy được về đúng trang của bản gốc.

```text
            ┌────────────────────────────── ai_notebook ──────────────────────────────┐
 Trình      │  ui  (Streamlit)        services             pdf  (PyMuPDF)             │
 duyệt ───► │  page · sidebar ──►  NotebookService ──►  document · sections           │
            │  reader · components    NotebookStorage      interleave · figures       │
            │        ▲                      │              toc · search               │
            │        └───── Answer ◄────────┘                                         │
            │                       models · config (dùng chung)                      │
            └─────────────────────────────────────────────────────────────────────────┘
```

## 2. Các tầng

Phụ thuộc chỉ đi một chiều: `config → models → pdf → services → ui`. Tầng dưới
không biết tầng trên tồn tại.

| Tầng | Thư mục | Trách nhiệm | Được phép dùng |
| --- | --- | --- | --- |
| Cấu hình | `config.py` | Hằng số, biến môi trường `AI_NOTEBOOK_*` | thư viện chuẩn |
| Mô hình | `models.py` | Kiểu dữ liệu bất biến trao đổi giữa các tầng (`Heading`, `SectionContent`, `SearchHit`, `Answer` …) | thư viện chuẩn |
| PDF | `pdf/` | Đọc trang, tìm mục, dựng nội dung, tìm hình, tìm theo nội dung | PyMuPDF (chỉ qua `pdf/backend.py`) |
| Dịch vụ | `services/` | Phân loại câu hỏi và trả về `Answer`; cất tệp theo phiên | tầng `pdf` |
| Giao diện | `ui/` | Vẽ trang, giữ trạng thái phiên | Streamlit, tầng `services` |

Hai ranh giới được giữ nghiêm:

- **Chỉ `ui/` nhập `streamlit`.** Phần lõi vì thế chạy được trong kiểm thử, trong
  script (`scripts/benchmark.py`) hay sau một API khác mà không cần Streamlit.
- **Chỉ `pdf/backend.py` nhập PyMuPDF.** Thư viện này đổi tên mô-đun từ `fitz`
  sang `pymupdf`; gom về một chỗ thì phần còn lại không phải bận tâm.

`app.py` chỉ có vài dòng: gọi `ai_notebook.ui.page.run()`.

## 3. Đường đi của một câu hỏi

```text
người dùng gõ "4. Giả mã" rồi nhấn Tìm
        │
ui/reader.py        ghi câu hỏi vào NotebookState, lấy thư mục ảnh từ NotebookStorage
        │
services/query.py   NotebookService.answer(pdf, câu hỏi, thư mục ảnh)
        │             parse_intent → SEARCH | TOC | FIGURE | SECTION
        │
        ├─ SECTION ─► pdf/sections.py    detect_headings → find_section → SectionRange
        │             pdf/interleave.py  build_section_content → văn bản + ảnh đan xen
        │             (không có mục nào khớp → chuyển sang tìm theo nội dung)
        ├─ SEARCH ──► pdf/search.py      search_document → các SearchHit đã xếp hạng
        ├─ FIGURE ──► pdf/figures.py     find_figure → ảnh + chú thích
        └─ TOC ─────► pdf/toc.py         extract_toc, hoặc dàn ý dựng từ tiêu đề
        │
models.Answer       luôn có, kể cả khi không tìm thấy hay tệp hỏng (khi đó mang thông báo)
        │
ui/components.py    render_exchange → HTML đã thoát ký tự + st.image
```

`NotebookService` không giữ trạng thái giữa các lần gọi và không bao giờ ném lỗi
ra giao diện cho một câu hỏi: tệp hỏng, tệp có mật khẩu, PDF chỉ gồm ảnh quét đều
thành một `Answer` mang thông báo đọc được.

Câu hỏi được phân loại theo thứ tự: tiền tố `tìm:`/`search:` → *mục lục* →
*hình N* → còn lại coi là tên mục. Mục được tìm trước hết theo mã (`III.2`);
không có mã thì so gần đúng theo tên đã bỏ dấu, nên gõ lệch nhẹ ("Giá mã") vẫn
ra đúng mục.

## 4. Đọc PDF

`pdf/document.py` là mô-đun duy nhất mở và đọc tệp PDF; `figures.py` và
`interleave.py` chỉ dùng kiểu `pymupdf.Rect` lấy qua `backend.py`. `document.py`
biến mỗi trang thành danh sách `PageBlock` đã sạch; các mô-đun khác chỉ làm việc
với dữ liệu đó.

```text
ký tự (rawdict)  →  dòng  →  hàng  →  đoạn  →  PageBlock
                    │        │        │
                    │        │        └ tự tách đoạn theo thụt lề, khoảng cách dòng, lề phải
                    │        └ gộp các mảnh cùng hàng (số dòng ở lề + dòng mã)
                    └ chèn khoảng trắng theo khoảng hở thật giữa hai ký tự
```

- **Khoảng trắng theo hình học.** PDF tiếng Việt hay mất dấu cách khi trích chữ
  ("nhịphân"). Thay vì đoán bằng quy tắc, mã đo khoảng hở giữa hai ký tự liền
  nhau: rộng hơn 0,2 lần cỡ chữ thì đó là một dấu cách. `pdf/spacing.py` chỉ còn
  là bảng dự phòng gồm các phép thay thế chính xác.
- **Tự tách đoạn.** PyMuPDF 1.24 và 2.x chia khối khác nhau. Mã không tin vào
  cách chia đó mà tự tách lại từ toạ độ, nên kết quả giống nhau trên cả hai.
  Một hàng thuộc đoạn đang mở khi hàng trước nó xuống dòng chỉ vì hết chỗ: từ
  đầu tiên của hàng sau, cộng một khoảng trắng, không vừa phần còn trống cuối
  hàng trước. Đây cũng là quy tắc xuống dòng của trình dàn trang, nên dùng được
  cho cả văn bản canh đều lẫn canh trái. Bề rộng của từ được đo từ toạ độ các ký
  tự của nó; cách ước lượng cũ theo bề rộng ký tự trung bình từng cắt 155 trên
  800 đoạn văn canh trái của tài liệu thử trong `scripts/benchmark.py` thành hai
  hoặc ba mảnh giữa câu. Theo chiều ngược lại, khi
  một đoạn hay một mục danh sách bị cắt thành hai khối, `_join_wrapped` nối
  chúng lại nếu khoảng cách dòng bình thường và hàng cuối của khối trước xuống
  dòng chỉ vì hết chỗ.
- **Header/footer.** Khối nằm ở dải lề trên/dưới và lặp lại trên phần lớn số
  trang bị loại (`pdf/boilerplate.py`); số trang đứng riêng cũng vậy.
  `pdf/boilerplate.py` còn giữ một danh sách ngắn cố định: khối khớp trọn một
  dòng đã biết (hay nhãn "Trang N") bị loại ở mọi vị trí, còn các mảnh của dòng
  liên hệ ("SĐT Zalo", "facebook.com") chỉ bị loại khi khối nằm trong dải lề
  trên/dưới — đoạn thân bài nhắc tới chúng vẫn được giữ. Khối không có chữ Latin
  nào cũng vậy: toàn ký hiệu ("•", "—") thì bị loại ở mọi nơi, còn có chữ Hán,
  Hy Lạp, Kirin… thì chỉ bị loại ở dải lề.
- **Phân loại khối** (`pdf/classify.py`): chữ đơn cách → mã; nhãn "Hình N:" → chú
  thích; tiêu đề khung đã biết → khung ghi chú. Vùng cắt của khung được nới ra
  trọn phần nền tô màu bao quanh nó.
- **Dựng mục** (`pdf/interleave.py`): văn xuôi giữ dạng chữ; hình, khung mã có số
  dòng và khung ghi chú được **cắt nguyên vùng thành ảnh** vì trích chữ sẽ làm
  hỏng bố cục. Mỗi ảnh mã kèm bản văn bản đã bỏ số dòng, dựng lại thụt lề từ toạ
  độ, để vẫn sao chép được. Khung mã vắt qua hai trang cho một đoạn mã liền.

## 5. Tìm theo nội dung (BM25)

`pdf/search.py` — tự cài đặt, không thêm thư viện.

**Đơn vị tìm kiếm** là *đoạn văn* (một `PageBlock` thân bài), gắn sẵn tên mục
chứa nó. Tiêu đề và trang mục lục không được lập chỉ mục (tiêu đề đã có đường
tìm theo tên mục). Các dòng của một khung mã được gộp thành một đoạn.

**Chấm điểm** bằng Okapi BM25 với `k1 = 1,5`, `b = 0,75`:

```text
điểm(q, d) = Σ  idf(t) · tf · (k1 + 1) / (tf + k1 · (1 − b + b · |d| / độ_dài_TB))
            t∈q
idf(t)     = ln(1 + (N − n_t + 0,5) / (n_t + 0,5))
```

**Riêng cho tiếng Việt:**

- *So khớp không dấu, ưu tiên đúng dấu.* Khoá so khớp là từ đã bỏ dấu, nên
  "gia ma" tìm ra "giả mã". Nếu người dùng **có** gõ dấu mà đoạn văn chỉ khớp ở
  dạng không dấu ("mã" gặp "ma"), trọng số của từ đó giảm một nửa.
- *Chuẩn hoá Unicode NFC trước khi tách token*, để chữ gõ kiểu tổ hợp và kiểu
  dựng sẵn cho cùng một khoá.
- *Không dùng danh sách từ dừng.* Tiếng Việt là ngôn ngữ đơn âm tiết: "là",
  "của" vô nghĩa khi đứng riêng nhưng là một phần của cụm cần tìm. IDF đã tự hạ
  điểm các từ quá phổ biến.
- *Chỉ bỏ từ để hỏi.* "được nghỉ phép bao nhiêu ngày" chỉ tìm "nghỉ phép ngày":
  "bao nhiêu", "thế nào", "gì", "không"… hiếm khi có trong văn bản, nên nếu tính
  chúng thì quy tắc quá bán (dưới đây) loại mất đoạn cần tìm. Từ đơn chỉ bị bỏ khi
  gõ đúng dạng có dấu ("là", không phải "lá"); câu gõ không dấu chỉ bỏ cụm như
  "bao nhieu". Câu chỉ toàn từ để hỏi thì giữ nguyên. Danh sách nằm trong
  `QUESTION_WORDS` và `QUESTION_PHRASES` của `pdf/search.py`.

**Lọc nhiễu:**

- *Quy tắc quá bán:* đoạn văn phải chứa hơn một nửa số từ của câu hỏi. Thiếu quy
  tắc này, "cài đặt" khớp với mọi đoạn có chữ "đặt".
- *Ngưỡng tương đối:* bỏ kết quả có điểm dưới 35 % điểm cao nhất; giữ tối đa 5.

**Hiệu năng:** chỉ mục đảo (từ → các đoạn chứa nó) nên một truy vấn chỉ chấm
điểm các đoạn có ít nhất một từ của câu hỏi. Chỉ mục dựng một lần cho mỗi tài
liệu rồi được nhớ (mục 6).

**Từ chỉ có ở tên mục:** tiêu đề không nằm trong chỉ mục, nên `tìm: giả mã` có thể
không ra đoạn nào dù tài liệu có mục "4. Giả mã". Khi đó `titles_containing` tìm
các tiêu đề chứa mọi từ của câu hỏi và giao diện đưa chúng ra thành nút bấm.

**Trích đoạn:** `make_excerpt` chọn cửa sổ chứa nhiều từ khớp nhất và trả về vị
trí của chúng; giao diện bọc các vị trí đó trong `<mark>`.

## 6. Bộ nhớ đệm

Phân tích một tài liệu dài là việc tốn nhất (xem
[BENCHMARK.md](BENCHMARK.md)), và kết quả chỉ phụ thuộc vào nội dung tệp. Vì vậy
`pdf/document.py` giữ một bộ nhớ đệm trong tiến trình:

| | |
| --- | --- |
| Khoá | đường dẫn tuyệt đối + thời điểm sửa (`st_mtime_ns`) + kích thước + cờ nối dòng |
| Giá trị | các `PageBlock` của mọi trang, cỡ chữ thân bài, và các giá trị dẫn xuất |
| Giới hạn | 8 tài liệu dùng gần nhất (LRU) |
| An toàn luồng | có khoá; Streamlit phục vụ mỗi phiên trên một luồng |

Tải lên một bản khác cùng tên làm đổi thời điểm sửa và kích thước, nên tự nhận
bản phân tích mới — không cần lệnh xoá đệm. Bộ nhớ đệm chỉ giữ dữ liệu đã rút
ra, **không giữ tệp đang mở**: mỗi câu hỏi vẫn mở và đóng tệp bằng `with`.

`PdfDocument.memo(tên, hàm_dựng)` cho các mô-đun khác gửi nhờ giá trị dẫn xuất
vào cùng chỗ. Hiện có hai: danh sách tiêu đề (`sections.detect_headings`) và chỉ
mục BM25 (`search.search_document`).

Tầng giao diện có thêm một lớp đệm riêng cho dàn ý (`ui/data.py`,
`st.cache_data`) để mỗi lượt vẽ lại trang không phải gọi xuống tầng dưới.

## 7. Lưu trữ theo phiên

`services/storage.py` — mỗi phiên trình duyệt có một thư mục riêng:

```text
runtime/sessions/<mã phiên>/
    uploads/        PDF đã tải lên
    rendered/       ảnh đã cắt, một thư mục cho mỗi (tài liệu, câu hỏi)
    notebook.json   ảnh chụp notebook để tải lại trang không mất
```

- Tệp tải lên phải có chữ ký `%PDF-`, không rỗng, không vượt 50 MB.
- Tên tệp được làm sạch (`safe_pdf_name`): bỏ phần đường dẫn và ký tự lạ.
- Thư mục của phiên không hoạt động quá 24 giờ bị dọn mỗi khi có một phiên mới
  bắt đầu.
- "Xoá notebook" chỉ xoá thư mục của chính phiên đó.

**Tải lại trang (F5).** `st.session_state` mất khi trình duyệt tải lại trang, nên
`ui/page.py` ghi mã phiên vào đường dẫn (`?phien=<32 ký tự hex>`) và, mỗi khi
notebook đổi, ghi `NotebookState.snapshot()` vào `notebook.json` (ghi ra tệp tạm
rồi `os.replace`, nên không bao giờ còn nửa tệp). Ảnh chụp chỉ gồm tên notebook,
danh sách tài liệu (tên, đường dẫn), tài liệu đang mở, lịch sử câu hỏi và câu
đang xem — không gồm câu trả lời: câu đang xem được hỏi lại, và nhờ bộ nhớ đệm
thì gần như tức thì. Khi nạp lại:

- mã phiên phải khớp dạng 32 ký tự hex và thư mục phải có `notebook.json`; nếu
  không, ứng dụng mở notebook trống và bỏ tham số khỏi đường dẫn;
- chỉ nhận lại tệp nằm ngay trong `uploads/` của phiên đó (`NotebookStorage.owns`)
  hoặc là tài liệu mẫu, nên sửa tay `notebook.json` không mở được tệp khác trên
  máy chủ;
- số tài liệu, số câu trong lịch sử và độ dài tên đều có giới hạn.

Hệ quả cần biết: ai có đường dẫn đều mở được notebook trong 24 giờ, giống một
đường dẫn chia sẻ không cần đăng nhập. Notebook trống thì không ghi gì và đường
dẫn không mang mã phiên.

## 8. Giao diện

```text
page ── sidebar ─┐
  │  └─ reader ──┼── components ── theme (+ styles.css)
  │              └── uploads
  └─ i18n (+ i18n.js)       state · data · compat
```

- `state.py` bọc `st.session_state` thành lớp `NotebookState` có thuộc tính đặt
  tên; nó chỉ cần một `MutableMapping` nên kiểm thử được mà không cần Streamlit.
- `components.py` tách phần dựng HTML thành **hàm thuần** (`*_html`): nhận dữ
  liệu, trả chuỗi. Mọi văn bản lấy từ PDF hay từ người dùng đi qua `html.escape`
  trước khi vào trang.
- `uploads.py` là ô tải tệp dùng chung cho màn hình chào và thanh bên. Tệp được
  lưu trong callback `on_change`, tức là trước lượt vẽ kế tiếp, nên không cần
  nút "thêm"; phần lưu (`add_uploads`) là hàm thường, kiểm thử được với kho giả.
- `theme.py` giữ bảng màu ở một nơi (`PALETTE`); một kiểm thử tính tỉ lệ tương
  phản WCAG cho từng cặp chữ/nền và so bảng màu với `.streamlit/config.toml`.
- `compat.py` gom khác biệt giữa các bản Streamlit (ví dụ
  `use_container_width` → `width="stretch"`).
- `i18n.py` + `i18n.js` Việt hoá phần chữ tiếng Anh mà Streamlit không cho đổi
  (ô tải tệp và lỗi của nó, nút bỏ tệp, phân trang, lời nhắc "Press Enter").
  `i18n.py` đặt một iframe cao 0 (`st.components.v1.html`); iframe cùng nguồn với
  trang nên tạo được thẻ `<script>` trong trang chính, chạy `i18n.js` một lần cho
  cả phiên. Đoạn mã theo dõi DOM (`MutationObserver`) và chỉ đổi giá trị của các
  nút chữ React đã tạo, không thay nút, để React vẫn cập nhật được chúng. Vì chữ
  được thay thật (không che bằng CSS), trình đọc màn hình đọc đúng tiếng Việt.
  Đây là phần dựa vào cấu trúc bên trong của Streamlit (`data-testid`, chữ gốc),
  nên được `scripts/ui_check.mjs` kiểm trên trình duyệt thật (mục 9).
- Hàng thẻ gợi ý: Streamlit chia đều bề ngang cho các cột và ghi cứng bề rộng
  đo được (px) vào các lớp bọc bên trong. `styles.css` bỏ các bề rộng đó và cho
  hàng `flex-wrap`, nên trình duyệt tự xuống dòng và mỗi thẻ rộng vừa chữ — không
  ước lượng bề rộng chữ ở phía Python.

Lý do của các lựa chọn về bố cục, màu và chữ nằm trong
[DESIGN_REFERENCES.md](DESIGN_REFERENCES.md).

## 9. Kiểm thử và công cụ

| Lớp kiểm thử | Tệp | Kiểm tra gì |
| --- | --- | --- |
| Đơn vị | `test_text`, `test_headings`, `test_classify`, `test_search`, `test_ui_units`, `test_models`, `test_vectorstore` | Xử lý chuỗi, mã mục, BM25, dựng HTML, trạng thái, tương phản màu; dữ liệu gỡ lỗi của câu trả lời chỉ ghi tên tệp ảnh, không ghi đường dẫn; lớp bọc ChromaDB (dùng client giả) |
| Trên PDF thật | `test_document`, `test_sections`, `test_interleave`, `test_figures_toc`, `test_services`, `test_boilerplate` | Tài liệu mẫu và các PDF dựng ngay lúc chạy; văn bản canh trái không bị cắt đôi ở nhiều bề rộng cột; bộ nhớ đệm; mảnh của dòng liên hệ và chữ không phải Latin chỉ bị loại khi nằm ở dải lề |
| Cả ứng dụng | `test_app` | Chạy ứng dụng bằng `streamlit.testing.v1.AppTest`: hỏi, tìm, gợi ý, dòng nguồn, tải lại trang theo mã phiên (cả mã lạ hay sai dạng), xoá notebook, sổ tay mẫu |
| Trình duyệt thật | `scripts/ui_check.mjs` | Phần AppTest không thấy vì không vẽ CSS, không chạy JavaScript (xem dưới) |

Các PDF dùng trong kiểm thử được dựng bằng mã (phần lớn trong
`tests/conftest.py`), nên ngoài hai tài liệu mẫu, kho mã không chứa PDF nào khác.
Hai tài liệu mẫu cũng được dựng bằng mã (`scripts/make_sample_pdf.py`,
`scripts/make_handbook_pdf.py`, dùng chung một bộ dựng trang) và ra đúng từng
byte khi cùng phông và cùng bản PyMuPDF.

**`scripts/ui_check.mjs`** chạy bằng Node 22+, không cần thư viện nào: nó mở
Chrome headless với `--remote-debugging-port=0`, đọc cổng trong
`DevToolsActivePort` rồi điều khiển trang qua giao thức DevTools bằng WebSocket
có sẵn của Node. Ở bề ngang máy tính (1280×800) và điện thoại (375×812, bật giả
lập cảm ứng để `(pointer: coarse)` khớp), script đi qua đúng đường người dùng đi —
thả một tệp sai loại, mở tài liệu mẫu, đọc một mục, tìm, tải lại trang, hỏi một
quy định trong sổ tay — và đo 43 điều: chữ tiếng Việt thay ngay trong DOM, thẻ gợi
ý rộng vừa chữ (đệm ≤ 48 px), thẻ kết quả rộng bằng hàng tìm kiếm, nút ≥ 44 px trên
màn hình cảm ứng, dòng nguồn đúng tệp/trang/mục, không tràn ngang, mã phiên và
lịch sử còn sau khi tải lại. Chạy thử trên bản mã trước các sửa đổi này (commit
`b16c337`), script báo sai ở đúng những chỗ đã sửa.

- **ruff** kiểm tra quy tắc (`E, F, I, B, UP, SIM`) và định dạng.
- **Độ phủ** phải từ 90 % trở lên (`pyproject.toml`).
- **CI** (`.github/workflows/ci.yml`): năm job chạy song song — lint; kiểm thử
  trên Linux và Windows với Python 3.10 và 3.12; kiểm thử với đúng các phiên bản
  thấp nhất được hỗ trợ; `ui`: chạy ứng dụng thật rồi `ui_check.mjs` với
  Streamlit 1.35.0 và bản mới nhất (lưu ảnh chụp từng bước 7 ngày, để bản
  Streamlit mới đổi cấu trúc trang thì CI báo ngay); build ảnh Docker và chờ ứng
  dụng báo `healthy`.
- **Docker**: ảnh `python:3.12-slim`, chạy bằng người dùng thường, dữ liệu ghi
  vào volume `/data`, có `HEALTHCHECK`.

Chạy toàn bộ kiểm tra trên máy: `.\scripts\check.ps1` (thêm `-Ui` để chạy cả
`ui_check.mjs` trên một máy chủ Streamlit tạm, thư mục dữ liệu tạm).

## 10. Các quyết định thiết kế

**Trả lời bằng nguyên văn, không dùng mô hình ngôn ngữ.** Mục tiêu là đọc đúng
tài liệu. Trích nguyên văn thì không thể bịa, không cần khoá API, chạy được hoàn
toàn trên máy, và mọi câu trả lời đối chiếu được với số trang.

**Bố cục "người đọc" thay vì "hội thoại".** Streamlit có sẵn `st.chat_message`,
và bản cũ dùng kiểu chat. Nhưng câu trả lời ở đây là cả một mục, có khi dài vài
trang: khung chat cuộn xuống cuối sẽ đưa người đọc tới *phần kết* của mục. Vì
vậy câu trả lời mới thay câu trả lời cũ và bắt đầu từ đầu trang; các câu hỏi
trước nằm ở "Đã xem gần đây".

**Cắt ảnh cho hình, mã và khung ghi chú.** Trích chữ làm mất thụt lề, số dòng và
nền màu. Ảnh giữ đúng như bản gốc; bản văn bản đi kèm lo việc sao chép và trình
đọc màn hình.

**Quy tắc thay vì mô hình cho việc nhận diện tiêu đề và khung mã.** Quy tắc giải
thích được, kiểm thử được từng trường hợp, và không cần dữ liệu huấn luyện. Cái
giá: tài liệu trình bày khác hẳn có thể cần thêm quy tắc (xem "Giới hạn" trong
README).

**BM25 tự cài đặt thay vì thư viện hay vector.** Khoảng 300 dòng, không thêm phụ
thuộc, và cho phép xử lý dấu tiếng Việt theo ý mình. Tìm theo từ khoá cũng là
thứ giải thích được: người dùng thấy đúng những từ đã khớp. Tìm theo ý nghĩa
bằng vector là bước tiếp theo hợp lý (mục 11), không phải điểm xuất phát.

**Bộ nhớ đệm theo tệp (đường dẫn, thời điểm sửa, kích thước), không theo
phiên.** Hai người mở cùng một tài liệu mẫu dùng chung một bản phân tích; khoá
gồm thời điểm sửa nên không bao giờ trả về dữ liệu của bản cũ.

**Hỗ trợ một dải phiên bản thay vì ghim một bản.** Cận dưới (Streamlit 1.35,
PyMuPDF 1.24) là các bản thấp nhất mà bộ kiểm thử thực sự chạy qua; CI có một
job riêng cho đúng các bản đó.

## 11. Mở rộng

- **Thêm một kiểu câu hỏi:** thêm giá trị vào `AnswerKind`, nhận diện trong
  `services/query.parse_intent`, viết `_answer_…`, và thêm một nhánh hiển thị
  trong `ui/components.render_exchange`.
- **Thêm kiểu khung/tiêu đề mới:** bổ sung quy tắc trong `pdf/classify.py` hoặc
  `pdf/headings.py`, kèm một PDF dựng trong `tests/conftest.py`.
- **Tìm theo ý nghĩa (RAG):** `collect_passages` đã cho sẵn các đoạn văn kèm
  trang và tên mục — đúng đầu vào cần để tạo vector.
  `ai_notebook.vectorstore.ChromaVectorStore` là lớp bọc ChromaDB chờ sẵn; phần
  còn thiếu là mô hình tạo vector và, nếu muốn câu trả lời tổng hợp, một mô hình
  ngôn ngữ. Kết hợp điểm BM25 với điểm vector (tìm kiếm lai) là hướng tự nhiên.
- **Đổi giao diện:** tầng `services` trả về `Answer` thuần dữ liệu, nên có thể
  đặt sau FastAPI hay một giao diện khác mà không sửa tầng `pdf`.
