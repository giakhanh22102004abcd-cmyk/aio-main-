# Lịch sử thay đổi

Định dạng theo [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); số phiên
bản theo [Semantic Versioning](https://semver.org/lang/vi/).

## Chưa phát hành

Làm lại giao diện cho gọn và dễ dùng hơn; cách hỏi và kết quả không đổi. Sau đó:
dùng được cho tình huống doanh nghiệp (tài liệu mẫu, dòng nguồn, tải lại trang
không mất notebook) và kiểm tra giao diện trên trình duyệt thật.

### Thêm mới — dùng trong doanh nghiệp

- **Dòng nguồn** cuối mỗi câu trả lời: `Nguồn “tệp.pdf”, trang 2, mục “6. …”`
  (cho cả mục và hình), để người đọc mở bản gốc kiểm chứng.
- **Tài liệu mẫu kiểu doanh nghiệp:** `samples/so-tay-nhan-vien-mau.pdf`, sổ tay
  nhân viên 3 trang, 10 mục của một công ty hư cấu (header và footer mọi trang ghi
  rõ là tài liệu mẫu), dựng bằng `scripts/make_handbook_pdf.py`. Màn hình chào có
  hai nút tài liệu mẫu, sổ tay đứng trước.
- **Màn hình chào nói rõ “Dùng để làm gì”:** bài toán, đầu vào, đầu ra, dùng vào
  việc gì.
- **Tải lại trang (F5) không mất notebook:** đường dẫn mang mã phiên
  (`?phien=…`), trạng thái được ghi vào `notebook.json` trong thư mục của phiên
  (ghi nguyên tử). Mã phiên lạ hoặc sai dạng thì mở notebook trống; chỉ nạp lại
  tệp nằm trong thư mục của phiên hoặc là tài liệu mẫu.
- **Đo chất lượng tìm kiếm:** `scripts/evaluate.py` chạy 83 câu hỏi có nhãn qua
  `NotebookService.answer`; kết quả và giới hạn ở `docs/BENCHMARK.md`. Trong đó
  có 23 câu hỏi như khi nói chuyện trên sổ tay mẫu, gửi nguyên văn không có
  “tìm:”, thêm sau khi dùng thử và viết trước khi sửa phần tìm kiếm.
- **Hỏi như khi nói chuyện:** tìm theo nội dung bỏ qua từ để hỏi (“được”, “bao
  nhiêu”, “thế nào”, “gì”, “không”…) khi câu còn từ khác. Trước đây các từ này
  vẫn tính vào quy tắc phải khớp quá nửa số từ, nên “được nghỉ phép bao nhiêu
  ngày” không ra kết quả. Trên 20 câu hỏi kiểu này: số câu có đoạn liên quan
  trong 5 kết quả đầu tăng từ 6 lên 12, Recall@5 từ 0,300 lên 0,562, MRR từ
  0,300 lên 0,504. Các câu cũ không kém đi (tìm mục 25/26; “tìm:” Recall@5 0,642
  lên 0,660, MRR 0,796). Đổi lại, câu hỏi mà tài liệu không có đáp án dễ nhận
  vài đoạn gần giống hơn (0/3 câu không nhận đoạn nào, trước là 2/3); câu trả lời
  cho câu hỏi kiểu này nhắc người dùng đọc kỹ vì ứng dụng chỉ so theo chữ.

### Thêm mới — kiểm tra trên trình duyệt thật

- `scripts/ui_check.mjs`: mở ứng dụng trong Chrome headless (giao thức DevTools,
  không cần thư viện) ở bề ngang máy tính và điện thoại cảm ứng, đo 43 điều. Job
  `ui` mới trong CI chạy nó với Streamlit thấp nhất và mới nhất, lưu ảnh chụp
  từng bước. Trên máy: `.\scripts\check.ps1 -Ui`.

### Sửa lỗi

- Chữ tiếng Anh của Streamlit trước chỉ bị CSS che: trình đọc màn hình vẫn đọc
  “Browse files”, và lỗi tải tệp (“text/plain files are not allowed.”) vẫn hiện
  tiếng Anh. Nay `ui/i18n.js` thay chữ ngay trong trang: ô tải tệp, năm loại
  lỗi, nút bỏ tệp, phân trang, lời nhắc “Nhấn Enter để tìm”.
- Thẻ gợi ý trước được chia hàng theo bề rộng ước lượng từ số ký tự; nay trình
  duyệt tự xuống dòng và mỗi thẻ rộng vừa chữ, kể cả khi Streamlit ghi cứng bề
  rộng cũ vào các lớp bọc của nút.
- Thẻ kết quả tìm kiếm và ghi chú hẹp hơn hàng tìm kiếm; nay rộng bằng nhau.
- Trên màn hình cảm ứng, mọi nút (dàn ý, thẻ gợi ý, chọn tệp, bỏ tệp) cao ít nhất
  44 px.
- Ô hỏi gợi ý “4. Giả mã” cả khi mở tài liệu khác; nay là chữ chung cho mọi tài
  liệu, còn ví dụ trong “Các cách hỏi” lấy từ chính tài liệu đang mở.
- Chữ trên màn hình bỏ từ kỹ thuật (“lớp chữ”, “OCR”, “khối văn bản”, “ảnh cắt
  từ PDF”, “phiên”). Màn hình chào thêm dòng “Chưa làm được”, nói bằng lời thường
  những gì ứng dụng chưa làm: câu hỏi dài, từ đồng nghĩa, bản scan, hỏi nhiều tài
  liệu một lúc. Khi không tìm thấy, ứng dụng nhắc gõ ngắn hơn (tên mục hoặc 2–3
  từ khoá).
- Nút “Hiện thông tin kỹ thuật” không còn hiện cho người dùng; chỉ có khi chạy
  với `AI_NOTEBOOK_DEV=1`.
- Chạy được với Streamlit mới (đã thử 1.68): ô tải tệp của bản mới đổi cấu trúc
  (nút “Upload”, thẻ tệp, lỗi “Error: …” trong thẻ), `i18n.js` nay Việt hoá cả
  hai kiểu; một kiểm thử đọc mã phiên trên đường dẫn nhận cả chuỗi lẫn danh sách.

### Thay đổi

- **Bảng màu mới:** nền trắng (trùng nền ảnh cắt từ PDF), chữ xanh đen, một màu
  nhấn xanh mực, vàng dạ quang chỉ để tô từ khớp. Mọi cặp chữ/nền đạt WCAG 2.2
  AA; viền ô nhập đạt 3:1 (có kiểm thử).
- **Tải tệp không cần bấm thêm nút:** tệp được thêm ngay khi thả vào
  (`ui/uploads.py`). Lần đầu, ô tải tệp nằm giữa màn hình chào; khi đã có tài
  liệu, nó chuyển sang thanh bên. Chữ trong ô tải tệp nay là tiếng Việt.
- **Vùng đọc:** tên tài liệu kèm số trang/mục ở đầu trang; ô tìm và nút "Tìm"
  trên một hàng; gợi ý dạng nút vừa chữ; bảng "Các cách hỏi" thay cho chú giải
  ẩn trong dấu (?).
- **Thanh bên:** tài liệu, dàn ý (mục đang đọc được tô nền), đã xem gần đây; việc
  ít dùng (đổi tên notebook, thông tin kỹ thuật, xoá notebook) gom vào khung
  "Thiết lập". Trên điện thoại thanh bên tự gập lại.

### Thêm mới

- Nút **"Mục trước" / "Mục tiếp"** cuối mỗi mục để đọc liền một mạch.
- Ca kiểm thử cho giao diện: bảng màu, hàng nút gợi ý, xác định mục đang đọc,
  tải tệp, nút mục trước/tiếp, dòng nguồn, tải lại trang, sổ tay mẫu. Tổng hiện
  nay: 507 ca (506 đạt, 1 bỏ qua), độ phủ dòng 96,6 %.
- Ảnh chụp màn hình mới trong README và `docs/DESIGN_REFERENCES.md`.

## 2.0.0 — 2026-12-04

Bản viết lại toàn bộ. Cách dùng không đổi (tải PDF lên, hỏi theo tên mục), nhưng
mã nguồn, giao diện và cách đọc PDF đều được làm lại.

### Thêm mới

- **Tìm theo nội dung.** Khi câu hỏi không khớp tên mục nào, hoặc khi gõ
  `tìm: …`, ứng dụng trả về các đoạn văn khớp nhất, tô đậm từ khớp, gom theo mục
  và có nút mở cả mục. Xếp hạng bằng BM25 tự cài đặt, so khớp không dấu nhưng ưu
  tiên đúng dấu (`ai_notebook/pdf/search.py`). Từ khoá chỉ xuất hiện ở tên mục
  thì ứng dụng chỉ đường tới mục đó.
- **Bộ nhớ đệm kết quả phân tích.** Câu hỏi thứ hai trên cùng một tài liệu không
  phải đọc lại từng trang; danh sách tiêu đề và chỉ mục tìm kiếm cũng được nhớ.
  Số đo trong [docs/BENCHMARK.md](docs/BENCHMARK.md).
- **Gói `ai_notebook`** chia ba tầng `pdf → services → ui` trên nền `config` và
  `models`, phụ thuộc một chiều; chỉ tầng `ui` dùng Streamlit.
- **Giao diện mới** kiểu "nguồn bên trái — nội dung ở giữa": dàn ý tài liệu, gợi
  ý câu hỏi lấy từ chính tài liệu, lịch sử đã xem, màn hình chào có tài liệu mẫu
  (do dự án tự soạn, dựng lại được bằng `scripts/make_sample_pdf.py`), dòng
  nguồn (tệp, trang, số khối) trên mỗi câu trả lời.
- **Không còn ngõ cụt.** Hỏi `Mục lục` trên tài liệu không có trang mục lục thì
  nhận dàn ý dựng từ các tiêu đề; hỏi sai tên mục thì nhận các mục gần giống để
  bấm. Trước đây cả hai trường hợp chỉ có một dòng "không tìm thấy".
- **Sao chép được mã trong ảnh:** mỗi ảnh khung mã kèm bản văn bản đã bỏ số dòng
  và dựng lại thụt lề.
- **Lưu trữ theo phiên:** mỗi phiên trình duyệt một thư mục riêng, tự dọn sau 24
  giờ không hoạt động; tệp tải lên được kiểm tra chữ ký `%PDF-`, kích thước và
  tên tệp.
- **Bộ kiểm thử** pytest gồm kiểm thử đơn vị, kiểm thử trên PDF thật và kiểm thử
  cả ứng dụng bằng `streamlit.testing`.
- **Công cụ phát triển:** ruff (lint + định dạng, ghim ở bản 0.17.x), ngưỡng độ
  phủ 90 %, GitHub Actions (`.github/workflows/ci.yml`), `Dockerfile`,
  `scripts/benchmark.py`, `scripts/check.ps1`, `.gitattributes` cố định kiểu
  xuống dòng (LF, riêng tệp `.ps1` dùng CRLF).
- **Tài liệu:** README, kiến trúc, tài liệu tham khảo thiết kế, kết quả đo.

### Thay đổi

- **Sửa lỗi dính chữ tận gốc.** Khoảng trắng được chèn theo khoảng hở thật giữa
  các ký tự trên trang, thay cho các quy tắc "đoán từ" của V56–V58.
- **Mở tệp một lần cho mỗi câu hỏi** bằng context manager — thay cho loạt bản vá
  lỗi `document closed` của V53–V55.
- **Header/footer** được nhận ra bằng cách đếm phần lặp lại ở lề của các trang,
  không còn phụ thuộc hoàn toàn vào danh sách dòng cố định. Danh sách cố định
  các mảnh của dòng liên hệ nay chỉ áp dụng trong dải lề trên/dưới, nên đoạn
  thân bài có nhắc tới, chẳng hạn, một đường dẫn Facebook không còn bị bỏ mất.
- Tự tách đoạn văn từ hình học của trang, nên kết quả giống nhau trên PyMuPDF
  1.24 và 2.x (hai dòng phiên bản chia khối khác nhau). Một hàng được nối vào
  đoạn đang mở khi từ đầu tiên của nó — bề rộng đo từ toạ độ thật của các ký tự
  — không vừa chỗ trống cuối hàng trước, nên văn bản canh trái cũng ra đúng từng
  đoạn. Một đoạn văn hay một mục danh sách bị PyMuPDF cắt thành hai khối cũng
  được nối lại.
- Yêu cầu tối thiểu: Python 3.10, Streamlit 1.35, PyMuPDF 1.24.

### Sửa lỗi

- Quy tắc tách từ cũ làm hỏng văn bản vốn đúng: "kiểm tra" → "kiểm t ra",
  "app.py" → "app. py", "OpenAI" → "Open AI".
- Mọi phiên dùng chung một thư mục `runtime/`: hai người tải tệp cùng tên ghi đè
  lên nhau, và nút xoá notebook của một người xoá luôn tệp của mọi người khác.
- Đoạn văn không có chữ Latin nào (chữ Hán, Hy Lạp, Kirin…) bị coi là khối rỗng
  và bị bỏ mất ở bất kỳ đâu trên trang. Nay ở giữa trang chỉ khối toàn ký hiệu
  ("•", "—") mới bị bỏ.

### Gỡ bỏ

- `INSTALL_V58.ps1` — trình cài đặt cũ tự tắt mọi tiến trình Python trên máy và
  chép đè vào `D:\aio`. Thay bằng `scripts/start.ps1`, chỉ tạo `.venv` trong thư
  mục dự án.
- Thư mục `src/` và `scip2/` (mã cũ, bản sao `ChromaVectorStore.py`, sổ tay
  `notebook.ipynb`). Lớp bọc ChromaDB được giữ lại và viết gọn ở
  `ai_notebook/vectorstore/`.
- Đoạn CSS ẩn mục "Clear caches" (V56). Thanh công cụ của Streamlit nay được thu
  gọn bằng thiết lập chính thức `toolbarMode = "minimal"`.

## Các bản trước (V52–V58)

Loạt bản vá nối tiếp trên cùng một cấu trúc `app.py` + `src/`, không đánh số
theo Semantic Versioning.

| Bản | Nội dung chính |
| --- | --- |
| V58 | Sửa khoảng trắng tổng quát cho văn bản trích từ PDF |
| V57 | Mở rộng danh sách cụm tiếng Việt bị dính chữ |
| V56 | Sửa dính chữ; ẩn mục "Clear caches" của Streamlit |
| V53–V55 | Các bản vá lỗi `ValueError: document closed` |
| V52 | Tách phần xử lý PDF thành nhiều mô-đun trong `src/` |

Mã của các bản này không nằm trong lịch sử git của kho; kho bắt đầu từ bản
2.0.0.
