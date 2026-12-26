# Kiến trúc

Tài liệu này giải thích mã nguồn được tổ chức thế nào và **vì sao** — đủ để một
người mới đọc xong biết phải sửa ở đâu.

1. [Tổng quan](#1-tổng-quan)
2. [Các tầng](#2-các-tầng)
3. [Đường đi của một câu hỏi](#3-đường-đi-của-một-câu-hỏi)
4. [Đọc PDF](#4-đọc-pdf)
5. [Tìm theo nội dung](#5-tìm-theo-nội-dung)
6. [Bộ nhớ đệm](#6-bộ-nhớ-đệm)
7. [Lưu trữ theo phiên](#7-lưu-trữ-theo-phiên)
8. [Giao diện](#8-giao-diện)
9. [Kiểm thử và công cụ](#9-kiểm-thử-và-công-cụ)
10. [Các quyết định thiết kế](#10-các-quyết-định-thiết-kế)
11. [Mở rộng](#11-mở-rộng)

## 1. Tổng quan

Ứng dụng nhận một tệp PDF và một câu hỏi, rồi trả về **nguyên văn** phần tài liệu
tương ứng. Có một mô hình nhỏ giúp so nghĩa giữa câu hỏi và các đoạn (tuỳ chọn),
nhưng không có mô hình nào *viết* câu trả lời: mọi thứ hiện ra đều truy được về
đúng trang của bản gốc.

```text
            ┌────────────────────────────── ai_notebook ──────────────────────────────┐
 Trình      │  ui  (Streamlit)        services             pdf  (PyMuPDF)             │
 duyệt ───► │  page · sidebar ──►  NotebookService ──►  document · sections           │
            │  reader · components    NotebookStorage      interleave · figures · toc │
            │        ▲                   │     │           words · spelling · search   │
            │        └───── Answer ◄─────┘     │                    ▲                 │
            │                                  └──►  semantic  (ONNX Runtime) ────────┤
            │                                        model · encoder · vectors ·      │
            │                                        hybrid · engine                  │
            │                       models · config (dùng chung)                      │
            └─────────────────────────────────────────────────────────────────────────┘
```

## 2. Các tầng

Phụ thuộc chỉ đi một chiều: `config → models → pdf → semantic → services → ui`.
Tầng dưới không biết tầng trên tồn tại.

| Tầng | Thư mục | Trách nhiệm | Được phép dùng |
| --- | --- | --- | --- |
| Cấu hình | `config.py` | Hằng số, biến môi trường `AI_NOTEBOOK_*` | thư viện chuẩn |
| Mô hình | `models.py` | Kiểu dữ liệu bất biến trao đổi giữa các tầng (`Heading`, `SectionContent`, `SearchHit`, `Answer` …) | thư viện chuẩn |
| PDF | `pdf/` | Đọc trang, tìm mục, dựng nội dung, tìm hình, trả dấu câu hỏi, tìm theo chữ | PyMuPDF (chỉ qua `pdf/backend.py`) |
| Nghĩa | `semantic/` | Tải mô hình, đổi câu thành vectơ, trộn điểm chữ với điểm nghĩa | tầng `pdf`, NumPy, ONNX Runtime và tokenizers (tuỳ chọn) |
| Dịch vụ | `services/` | Phân loại câu hỏi và trả về `Answer`; cất tệp theo phiên | tầng `pdf`, `semantic` |
| Giao diện | `ui/` | Vẽ trang, giữ trạng thái phiên | Streamlit, tầng `services` |

Ba ranh giới được giữ nghiêm:

- **Chỉ `ui/` nhập `streamlit`.** Phần lõi vì thế chạy được trong kiểm thử, trong
  script (`scripts/benchmark.py`) hay sau một API khác mà không cần Streamlit.
- **Chỉ `pdf/backend.py` nhập PyMuPDF.** Thư viện này đổi tên mô-đun từ `fitz`
  sang `pymupdf`; gom về một chỗ thì phần còn lại không phải bận tâm.
- **Thiếu tầng nghĩa thì ứng dụng vẫn chạy.** ONNX Runtime và tokenizers chỉ được
  nạp khi thật sự tạo bộ mã hoá. Chưa cài, chưa tải mô hình, hay máy không chạy
  được mô hình đều dẫn về cùng một đường: so theo chữ.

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
        ├─ SEARCH ──► pdf/spelling.py    trả dấu, sửa chữ gõ sai
        │             pdf/search.py      điểm BM25 của mọi đoạn
        │             semantic/hybrid.py trộn với điểm nghĩa, xếp hạng, đo độ chắc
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
ra đúng mục, và "mục 4" mở được mục đánh số La Mã "IV".

Tên mục và câu hỏi về mục đó cần hai câu trả lời khác nhau: gõ "nghỉ phép năm" thì
mở cả mục, còn hỏi "nghỉ phép năm được bao nhiêu ngày" thì đưa ra đúng đoạn. Câu có
từ để hỏi (hoặc dài từ sáu từ) mà nói thêm điều gì ngoài tên mục thì được coi là
câu hỏi về nội dung.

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

## 5. Tìm theo nội dung

Một câu hỏi đi qua bốn bước: **trả dấu và sửa chữ → so theo chữ → so theo nghĩa →
trộn điểm và đo độ chắc**. Bước ba bỏ qua được; khi đó còn lại một bộ tìm kiếm chỉ
dùng thư viện chuẩn của Python.

**Đơn vị tìm kiếm** là *đoạn văn* (một `PageBlock` thân bài), gắn sẵn tên mục và tiêu
đề phụ (dòng in đậm không đánh số) đứng trên nó. Tên mục và trang mục lục không phải
là đoạn: tìm theo tên mục đã có đường riêng. Các dòng của một khung mã được gộp thành
một đoạn.

### 5.1 Trả dấu và sửa chữ gõ sai

`pdf/spelling.py`. Người Việt hay gõ câu hỏi không dấu, và bước sau (mô hình đa ngữ)
gần như không đọc được tiếng Việt không dấu: đoạn đúng đứng đầu tụt từ 94,5 % xuống
31,1 % (bảng “Bỏ từng phần” trong [BENCHMARK.md](BENCHMARK.md)).

Đây là mô hình kênh nhiễu: chọn dãy từ làm lớn nhất tích của hai xác suất, bằng thuật
toán Viterbi.

```text
P(chữ đã gõ | từ đúng)  ·  P(từ đúng | từ đứng trước)
```

- *Vế phải học từ chính tài liệu đang mở:* đếm từ và cặp từ liền nhau. Vì vậy "ma"
  trong tài liệu lập trình ra "mã", không cần từ điển chuyên ngành nào.
- *Từ tài liệu không có* ("thì", "gì", "bác sĩ") lấy từ `common_words.txt`, khoảng 1.000
  từ và cụm từ thường gặp do dự án tự soạn. Danh sách này nâng tỉ lệ trả đúng dấu trên
  tài liệu ngắn từ 93,4 % lên 96,7 % số chữ.
- *Vế trái là vài hằng số:* thiếu dấu dễ xảy ra hơn sai dấu, sai dấu dễ hơn sai chữ cái.

Sửa nhầm một câu gõ đúng thì tệ hơn bỏ qua một lỗi, nên: câu có gõ dấu thì từ đã có
trong từ vựng không bao giờ bị thay; từ lạ chỉ bị thay khi có từ bên cạnh ủng hộ; câu
tiếng Anh không bị thêm dấu; một chữ đứng riêng mà tài liệu có nhiều cách đọc ("ma")
thì để nguyên và tìm cả hai. Câu sau khi sửa luôn được hiện lại cho người dùng.

### 5.2 So theo chữ (BM25)

`pdf/search.py`, tự cài đặt. Điểm Okapi BM25 với `k1 = 1,5`, `b = 0,4`:

```text
điểm(q, d) = Σ  idf(t) · tf · (k1 + 1) / (tf + k1 · (1 − b + b · |d| / độ_dài_TB))
            t∈q
idf(t)     = ln(1 + (N − n_t + 0,5) / (n_t + 0,5))
```

`b` thấp hơn mức quen dùng (0,75) vì phần lớn đoạn ở đây chỉ là một câu hay một gạch
đầu dòng; đoạn dài hơn là vì nói đủ ý hơn, không phải vì lan man.

- *So khớp không dấu, ưu tiên đúng dấu.* Khoá so khớp là từ đã bỏ dấu, nên "gia ma"
  tìm ra "giả mã". Nếu câu hỏi **có** dấu mà đoạn chỉ khớp ở dạng khác dấu ("mã" gặp
  "ma"), trọng số của từ đó giảm một nửa.
- *Mượn chữ của tên mục.* Dòng "Khách sạn: tối đa 900.000 đồng/đêm" không nhắc tới công
  tác; chữ đó nằm ở tên mục. Từ chỉ có ở tên mục hoặc tiêu đề phụ được tính như xuất
  hiện nửa lần, và không phụ thuộc đoạn dài hay ngắn.
- *Chỉ bỏ từ để hỏi, không dùng danh sách từ dừng.* "bao nhiêu", "thế nào", "gì" hiếm
  khi có trong văn bản nên không giúp phân biệt đoạn nào. Từ dừng thông thường thì idf
  đã tự hạ điểm, mà bỏ theo danh sách lại dễ nhầm ("là" và "lá").
- *Từ khoá và câu hỏi được lọc khác nhau.* Gõ `tìm: …` thì đoạn phải nhắc tới ít nhất
  40 % câu gõ, từ hiếm nặng hơn từ thường. Câu hỏi như khi nói chuyện thì mọi đoạn đều
  được xếp hạng: lọc sẽ mất chính những đoạn dùng từ khác.

### 5.3 So theo nghĩa

`semantic/`, tuỳ chọn. Mô hình multilingual-e5-small (bản ONNX 8 bit) đổi mỗi câu thành
một vectơ 384 chiều; hai câu gần nghĩa có vectơ gần nhau.

- `model.py` tải hai tệp đã ghim phiên bản, tải tiếp khi đứt mạng, và chỉ nhận tệp khi
  mã SHA-256 khớp. Tổng cộng 135 MB, một lần.
- `vectors.py` mã hoá mỗi đoạn **kèm tên mục và tiêu đề phụ**, rồi mã hoá thêm từng câu
  của đoạn nhiều câu. Điểm nghĩa của đoạn là trung bình của cả đoạn và câu gần nhất,
  nên câu trả lời nằm lọt trong đoạn dài không bị các câu xung quanh làm loãng.
- `engine.py` giữ một mô hình cho cả tiến trình và đọc tài liệu ở luồng nền. Hỏi khi
  chưa đọc xong thì chờ tối đa 6 giây rồi so theo chữ, và nói rõ điều đó. Vectơ chỉ nằm
  trong bộ nhớ: từ vectơ có thể đoán lại một phần nội dung, mà ứng dụng đã hứa tự xoá
  tài liệu.

### 5.4 Trộn điểm và đo độ chắc

`semantic/hybrid.py`. Hai loại điểm khác hẳn thang đo (cosine của E5 dồn trong khoảng
0,8–0,92, BM25 đi từ 0 tới vài chục), nên mỗi loại được đưa về "hơn trung bình mấy độ
lệch chuẩn" trên chính tài liệu đó rồi mới cộng: 0,6 nghĩa + 0,4 chữ với câu hỏi, ngược
lại với từ khoá.

**Độ chắc** trả lời một câu khác với thứ hạng: đoạn đứng đầu có *đủ gần* câu hỏi không.
Chỉ so chữ thì dựa vào phần câu hỏi được nhắc tới trong câu khớp nhất của đoạn; có mô
hình thì cộng thêm cosine. Ngưỡng là hồi quy logistic trên nửa chẵn của XQuAD-vi, đo
bằng cách bỏ đoạn chứa đáp án ra khỏi tài liệu. Không đủ chắc thì các đoạn vẫn hiện ra,
kèm câu "Có thể tài liệu này không nói về…".

### 5.5 Từ điểm tới màn hình

- Tiêu đề phụ khớp nhất thường không phải thứ cần đọc: hỏi "xin nghỉ phép như thế nào"
  thì đoạn ngay dưới dòng "Cách xin nghỉ phép" nhận điểm của dòng đó và đứng trước.
- Bỏ kết quả có điểm dưới 35 % điểm cao nhất; giữ tối đa 5.
- Từ khớp được tô sáng, trọn từ ghép: hỏi "công tác" thì không tô chữ "công" trong "công
  cộng". Khi một câu trong đoạn trội hẳn các câu khác, cả câu được tô nền nhạt.
- Từ khoá chỉ có ở tên mục mà mục đó không có đoạn văn nào (chỉ có hình hay bảng) thì
  giao diện đưa ra nút mở mục ấy.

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
mục BM25 (`search.search_index`), trong đó có cả từ vựng dùng để trả dấu.

Vectơ của tìm theo nghĩa có bộ nhớ đệm riêng trong `semantic/engine.py`: khoá là mã
SHA-256 của nội dung các đoạn, cũng giữ 8 tài liệu gần nhất.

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
| Đơn vị | `test_text`, `test_headings`, `test_classify`, `test_search`, `test_spelling`, `test_semantic`, `test_encoder`, `test_ui_units`, `test_models`, `test_vectorstore` | Xử lý chuỗi, mã mục, BM25, trả dấu, tải và kiểm tra mô hình, trộn điểm, dựng HTML, trạng thái, tương phản màu; dữ liệu gỡ lỗi của câu trả lời chỉ ghi tên tệp ảnh, không ghi đường dẫn; lớp bọc ChromaDB (dùng client giả) |
| Trên PDF thật | `test_document`, `test_sections`, `test_interleave`, `test_figures_toc`, `test_services`, `test_boilerplate` | Tài liệu mẫu và các PDF dựng ngay lúc chạy; văn bản canh trái không bị cắt đôi ở nhiều bề rộng cột; bộ nhớ đệm; mảnh của dòng liên hệ và chữ không phải Latin chỉ bị loại khi nằm ở dải lề |
| Cả ứng dụng | `test_app` | Chạy ứng dụng bằng `streamlit.testing.v1.AppTest`: hỏi, tìm, gợi ý, dòng nguồn, tải lại trang theo mã phiên (cả mã lạ hay sai dạng), xoá notebook, sổ tay mẫu |
| Chất lượng | `test_evaluate`, `scripts/evaluate.py`, `scripts/evaluate_xquad.py` | Hai bộ câu hỏi có nhãn và XQuAD-vi; kết quả ở [BENCHMARK.md](BENCHMARK.md) |
| Trình duyệt thật | `scripts/ui_check.mjs` | Phần AppTest không thấy vì không vẽ CSS, không chạy JavaScript (xem dưới) |

Các PDF dùng trong kiểm thử được dựng bằng mã (phần lớn trong
`tests/conftest.py`), nên kho mã chỉ chứa ba PDF, cũng dựng bằng mã và ra đúng từng
byte khi cùng phông và cùng bản PyMuPDF: hai tài liệu mẫu (`make_sample_pdf.py`,
`make_handbook_pdf.py`) và hướng dẫn sử dụng TTS Manager (`make_guide_pdf.py`), một
tài liệu có thật dùng làm bộ kiểm tra. Kiểm thử của tầng nghĩa dùng một bộ mã hoá giả
(`tests/semantic_fakes.py`) nên không cần tải mô hình; ca duy nhất dùng mô hình thật
tự bỏ qua khi máy chưa có nó.

**`scripts/ui_check.mjs`** chạy bằng Node 22+, không cần thư viện nào: nó mở
Chrome headless với `--remote-debugging-port=0`, đọc cổng trong
`DevToolsActivePort` rồi điều khiển trang qua giao thức DevTools bằng WebSocket
có sẵn của Node. Ở bề ngang máy tính (1280×800) và điện thoại (375×812, bật giả
lập cảm ứng để `(pointer: coarse)` khớp), script đi qua đúng đường người dùng đi —
thả một tệp sai loại, mở tài liệu mẫu, đọc một mục, tìm, tải lại trang, hỏi một
quy định trong sổ tay, hỏi một câu không dấu — và đo 56 điều: chữ tiếng Việt thay ngay trong DOM, thẻ gợi
ý rộng vừa chữ (đệm ≤ 48 px), thẻ kết quả rộng bằng hàng tìm kiếm, nút ≥ 44 px trên
màn hình cảm ứng, dòng nguồn đúng tệp/trang/mục, không tràn ngang, mã phiên và
lịch sử còn sau khi tải lại. Chạy thử trên bản mã trước các sửa đổi này (commit
`b16c337`), script báo sai ở đúng những chỗ đã sửa.

Cùng script đó chụp lại các ảnh trong tài liệu khi giao diện đổi:
`node scripts/ui_check.mjs http://localhost:8501 --docs docs/images`.

- **ruff** kiểm tra quy tắc (`E, F, I, B, UP, SIM`) và định dạng.
- **Độ phủ** phải từ 90 % trở lên (`pyproject.toml`).
- **CI** (`.github/workflows/ci.yml`): sáu job chạy song song — lint; kiểm thử
  trên Linux và Windows với Python 3.10 và 3.12; kiểm thử với đúng các phiên bản
  thấp nhất được hỗ trợ; `meaning`: tải mô hình thật, chấm lại hai bộ câu hỏi và báo
  đỏ nếu dưới 90 % câu có đoạn đúng trong 5 kết quả đầu; `ui`: chạy ứng dụng thật rồi `ui_check.mjs` với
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

**BM25 tự cài đặt, vectơ là phần cộng thêm.** BM25 không thêm phụ thuộc, cho phép xử
lý dấu tiếng Việt theo ý mình, và giải thích được: người dùng thấy đúng những từ đã
khớp. Nó cũng đúng ở chỗ vectơ hay sai (mã số, tên riêng, từ khoá ngắn). Vectơ thêm
phần BM25 không làm được là từ khác mà cùng nghĩa. Trên XQuAD-vi, trộn hai loại tốt
hơn từng loại đứng riêng ở cả ba cách gõ.

**Mô hình nhỏ chạy trên máy thay vì gọi dịch vụ.** Tài liệu nội bộ của công ty không
nên rời khỏi máy chỉ để tra một quy định. Bản 8 bit nặng 118 MB (cộng 17 MB bộ tách
từ), chạy bằng bộ xử lý thường, và không phát sinh chi phí theo số câu hỏi.

**Trả dấu bằng chữ của tài liệu thay vì một mô hình thêm dấu.** Một mô hình riêng sẽ
nặng thêm hàng trăm MB và vẫn không biết từ chuyên ngành của tài liệu đang mở. Đếm từ
và cặp từ của tài liệu 200 trang mất khoảng 0,1 giây, một lần.

**Nói rõ khi không chắc thay vì im lặng.** Bản đầu giấu mọi đoạn không đủ từ khớp;
nhanh gọn, nhưng 21/45 câu của bộ kiểm tra không ra đoạn đúng dù tài liệu có.
Đưa ra đoạn gần nhất kèm lời nhắc thì người đọc tự quyết được.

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
- **Đổi mô hình tìm theo nghĩa:** viết một lớp có `encode_query` và `encode_passages`
  (`semantic/encoder.Encoder`), sửa danh sách tệp trong `semantic/model.py`, rồi chọn
  lại ngưỡng độ chắc bằng `scripts/evaluate_xquad.py --dev`: cosine của mỗi mô hình nằm
  trong một khoảng khác nhau.
- **Thêm từ thường gặp cho phần trả dấu:** thêm vào `pdf/common_words.txt`, đo lại bằng
  `scripts/evaluate_xquad.py --dev`.
- **Lưu vectơ lâu dài, tìm trên nhiều tài liệu:** `ai_notebook.vectorstore` là lớp bọc
  ChromaDB chờ sẵn, chưa nối với giao diện.
- **Câu trả lời tổng hợp (RAG):** `NotebookService` đã đưa ra các đoạn kèm trang, tên mục
  và độ chắc — đúng đầu vào cần cho một mô hình ngôn ngữ.
- **Đổi giao diện:** tầng `services` trả về `Answer` thuần dữ liệu, nên có thể
  đặt sau FastAPI hay một giao diện khác mà không sửa tầng `pdf`.
