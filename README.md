<div align="center">

# Khánh AI Notebook

**Hỏi tài liệu PDF theo tên mục hoặc từ khóa, nhận lại đúng nội dung gốc kèm số trang**

[Bài viết đầy đủ trên Notion](https://www.notion.so/42dadf769ce0812ebdd7cdb391ffc5a1) · [Hồ sơ tác giả](https://github.com/giakhanh22102004abcd-cmyk) · Vai trò: **Trưởng nhóm**

| **25/26** | **~4 ms** | **507** | **0** |
|:---:|:---:|:---:|:---:|
| câu hỏi theo tên mục mở đúng mục | tìm kiếm, tài liệu 200 trang | ca kiểm thử, độ phủ 96,6 % | lời gọi mô hình ngôn ngữ |

</div>

## Tóm tắt

Nhân viên hỏi một quy định hay một mục trong tài liệu PDF dài (sổ tay nhân viên, quy trình, tài liệu kỹ thuật, bài giảng) và nhận lại nguyên văn phần đó theo đúng thứ tự bản gốc (văn bản, hình, khung mã, khung ghi chú), kèm nguồn: tên tệp, trang, mục. Ứng dụng không dùng mô hình ngôn ngữ nên không bịa nội dung: điều tài liệu không viết thì nó báo không tìm thấy. Tìm theo nội dung dùng BM25 tự cài đặt, gõ có dấu hay không dấu đều được; kiến trúc ba tầng tách xử lý PDF khỏi giao diện.

![Hỏi “hoàn ứng” trong sổ tay nhân viên mẫu: ứng dụng mở đúng mục 6 và ghi nguồn](docs/images/04-tra-quy-dinh.jpg)

## 1. Giới thiệu

**Bài toán.** Trong doanh nghiệp, câu trả lời cho “được bao nhiêu ngày phép?” hay “hoàn ứng công tác phí trong bao lâu?” nằm sẵn trong một tệp PDF dài, nhưng tìm ra nó mất thời gian, và hỏi đồng nghiệp thì nhận câu trả lời theo trí nhớ, không kiểm chứng được.

| | |
| --- | --- |
| **Việc đang làm tay** | Mở PDF, dùng Ctrl+F hoặc cuộn qua từng trang; hoặc hỏi đồng nghiệp, bộ phận Nhân sự |
| **Đầu vào** | Một hay nhiều tệp PDF có lớp chữ (tối đa 50 MB mỗi tệp) và một câu hỏi: tên mục (`3. Nghỉ phép năm`, `nghỉ phép`), `Mục lục`, `Hình 2`, vài từ khoá (`hoàn ứng`), hoặc hỏi như khi nói chuyện (`được nghỉ phép bao nhiêu ngày`) |
| **Đầu ra** | Nguyên văn phần tương ứng, đúng thứ tự bản gốc, kèm dòng nguồn `Nguồn “tệp.pdf”, trang 2, mục “6. …”`. Không có trong tài liệu: “Không tìm thấy” và các mục gần nhất để bấm |
| **Cách dùng** | Mở trang web, thả tệp PDF vào ô giữa trang, gõ câu hỏi rồi nhấn Enter, hoặc bấm một gợi ý lấy từ dàn ý. Người dùng không cài gì. Tải lại trang hay mở lại đường dẫn trong 24 giờ vẫn còn notebook |
| **Kết quả đo được** | Mở đúng mục ở 25/26 câu hỏi theo tên mục; tìm theo nội dung đạt Recall@5 0,660 và MRR 0,796 trên 27 câu; hỏi như khi nói chuyện: 12/20 câu có đoạn trả lời trong 5 kết quả đầu (trước lần sửa gần nhất: 6/20); từ câu hỏi thứ hai, tìm trên tài liệu 200 trang mất khoảng 4 ms. Bộ câu hỏi và giới hạn của nó: [docs/BENCHMARK.md](docs/BENCHMARK.md) |
| **Dùng vào** | Tra quy định nội bộ, hướng dẫn nhân viên mới, đọc nhanh tài liệu kỹ thuật và bài giảng. Tài liệu được xử lý ngay trên máy chủ chạy ứng dụng, không gửi cho dịch vụ bên ngoài; có Dockerfile để chạy trong mạng nội bộ |

Màn hình chào có hai tài liệu mẫu do dự án tự soạn để thử ngay: **sổ tay nhân viên** của một công ty hư cấu (10 mục: giờ làm việc, nghỉ phép, công tác phí, bảo mật…) và một **bài giảng** về tìm kiếm nhị phân (có khung mã).

```text
Gõ:  nghỉ phép       →  mục “3. Nghỉ phép năm” nguyên văn · Nguồn “so-tay-nhan-vien-mau.pdf”, trang 1, mục “3. Nghỉ phép năm”
Gõ:  hoàn ứng        →  mục “6. Công tác phí và hoàn ứng chi phí” · trang 2
Gõ:  nghỉ thai sản   →  Không tìm thấy (sổ tay mẫu không có quy định này; ứng dụng không tự viết thêm)
Gõ:  được nghỉ phép bao nhiêu ngày  →  các đoạn khớp nhất, có “được 12 ngày phép năm”, kèm lời nhắc đọc kỹ
```

**Mục tiêu kỹ thuật.**

1. Nhận diện tiêu đề nhiều cấp và đúng phạm vi mục.
2. Giữ đúng thứ tự văn bản, hình, khung mã.
3. BM25 không phân biệt dấu.
4. Mọi câu trả lời ghi nguồn; không có thì nói không có.
5. Nhanh từ câu hỏi thứ hai, kiểm thử đầy đủ, kể cả trên trình duyệt thật.

## 2. Phương pháp và kiến trúc

- **Tầng xử lý PDF:** ký tự → dòng → đoạn, khôi phục khoảng trắng từ tọa độ, loại header/footer, phân loại khối, cắt ảnh.
- **Tầng nghiệp vụ:** câu hỏi → câu trả lời, lưu trữ theo phiên.
- **Tầng giao diện:** nơi duy nhất dùng Streamlit.
- **Tìm kiếm:** BM25 tự cài đặt, bộ nhớ đệm chỉ mục.

## 3. Kết quả

| Hạng mục | Kết quả |
|---|---|
| Mở đúng mục theo tên (83 câu hỏi có nhãn, 26 câu loại này) | 25/26 = 96,2 %, kể cả gõ không dấu, sai dấu, sai một chữ cái |
| Tìm theo nội dung, gõ “tìm:” (27 câu) | Recall@5 0,660 · MRR 0,796 |
| Hỏi như khi nói chuyện, sổ tay mẫu (20 câu) | 12/20 câu có đoạn trả lời trong 5 kết quả đầu (trước khi bỏ từ để hỏi: 6/20) · Recall@5 0,562 · MRR 0,504 |
| Câu hỏi không có trong tài liệu (10 câu) | 6/10 câu được báo đúng là không có; 4 câu vẫn nhận vài đoạn chỉ trùng từ, 3 trong số đó là câu hỏi kiểu nói chuyện |
| Tìm theo nội dung, các lần sau | 0,8 ms (2 trang) · 4 ms (200 trang) |
| Mở tài liệu 200 trang | khoảng 1 giây |
| Kiểm thử | 507 ca (506 đạt, 1 bỏ qua), độ phủ dòng 96,6 % |
| Giao diện trên Chrome thật | 43 điều kiểm tra ở bề ngang máy tính và điện thoại cảm ứng, chạy trong CI |
| CI | Lint; kiểm thử trên Linux và Windows, Python 3.10 và 3.12; phiên bản thấp nhất; giao diện trên Chrome với Streamlit thấp nhất và mới nhất; Docker health check |

Cách đo và từng câu chưa đạt: [docs/BENCHMARK.md](docs/BENCHMARK.md).

## 4. Giới hạn và hướng tiếp theo

**Giới hạn.**

- Cần PDF có lớp văn bản, chưa có OCR; mục phải có tiêu đề đánh số (`1. Tên mục`, `III.2. Tên mục`).
- Tìm theo từ khoá, chưa theo ý nghĩa: gõ sai một chữ cái (`embeding`) hoặc dùng từ khác văn bản (`làm ở nhà` thay cho `làm việc từ xa`) thường không ra kết quả; câu hỏi mà tài liệu không có đáp án vẫn có thể nhận vài đoạn chỉ trùng từ.
- Bộ câu hỏi đánh giá nhỏ (83 câu), do chính dự án soạn, trên các PDF tự dựng; chưa đo trên tài liệu thật của một doanh nghiệp.
- Chưa có đăng nhập: ai có đường dẫn chứa mã phiên đều mở được notebook đó trong 24 giờ.

**Hướng tiếp theo.**

1. Nối kho vector để tìm theo ý nghĩa; so khớp gần đúng cho từ gõ sai.
2. Thêm OCR cho bản quét.
3. Đăng nhập và phân quyền theo nhóm; hỏi trên nhiều tài liệu cùng lúc.

## 5. Tài liệu tham khảo

1. Robertson S., Zaragoza H. (2009). *The Probabilistic Relevance Framework: BM25 and Beyond.* Foundations and Trends in IR.
2. Manning C. D., Raghavan P., Schütze H. (2008). *Introduction to Information Retrieval.* Cambridge University Press.
3. Artifex. *PyMuPDF Documentation.*
4. W3C (2023). *Web Content Accessibility Guidelines (WCAG) 2.2.*

Kiến trúc: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Đo tốc độ và chất lượng: [docs/BENCHMARK.md](docs/BENCHMARK.md) · Tham khảo thiết kế: [docs/DESIGN_REFERENCES.md](docs/DESIGN_REFERENCES.md).

---

## 6. Phụ lục kỹ thuật

Cài đặt, cách dùng, cấu trúc mã nguồn và kiểm thử.

### Tổng quan sản phẩm

Hỏi một tài liệu PDF **theo tên mục hoặc từ khoá** và nhận lại đúng nội dung —
văn bản, hình, khung mã, khung ghi chú — **theo đúng thứ tự trong bản gốc**, kèm
số trang để đối chiếu.

```text
Bạn gõ:      3. Nghỉ phép năm        (hoặc chỉ "nghỉ phép", "nghi phep")
Ứng dụng:    nguyên văn mục 3 của sổ tay → dòng nguồn: tệp, trang, mục

Bạn gõ:      4. Giả mã
Ứng dụng:    tiêu đề mục → ảnh khung mã cắt nguyên từ PDF, kèm bản chữ để sao chép

Bạn gõ:      mảng đã sắp xếp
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
- **Ghi nguồn.** Cuối mỗi mục và mỗi hình là dòng nguồn: tên tệp, trang, tên
  mục; mỗi kết quả tìm theo nội dung ghi số trang. Người đọc mở bản gốc đúng chỗ
  để kiểm chứng.
- **Biết nói "không tìm thấy".** Khi không có gì phù hợp, ứng dụng nói rõ và gợi
  ý các mục gần nhất để bấm.
- **Tải lại trang không mất notebook.** Đường dẫn có mã phiên (`?phien=…`); tải
  lại trang hay mở lại đường dẫn trong 24 giờ thì tài liệu, câu đang xem và lịch
  sử vẫn còn.
- **Nhanh từ câu hỏi thứ hai.** Kết quả phân tích tài liệu được nhớ lại, xem
  [Hiệu năng](#hiệu-năng).
- **Riêng tư theo phiên.** Mỗi phiên trình duyệt có thư mục tạm riêng; dữ liệu
  của phiên không hoạt động quá 24 giờ được dọn tự động.
- **Giao diện gọn, dễ dùng.** Nền trắng và một màu nhấn; mọi cặp chữ/nền đạt
  tương phản WCAG 2.2 AA (có kiểm thử tự động); trên màn hình cảm ứng mọi nút
  cao tối thiểu 44 px; toàn bộ chữ bằng tiếng Việt, kể cả ô tải tệp và thông báo
  lỗi của nó (thay ngay trong trang, nên trình đọc màn hình cũng đọc tiếng Việt);
  trên điện thoại thanh bên tự gập lại.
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

Ứng dụng mở tại <http://localhost:8501>. Chưa có PDF trong tay? Bấm **Sổ tay
nhân viên (công ty hư cấu)** hoặc **Bài giảng tìm kiếm nhị phân** ở màn hình đầu.

![Màn hình chào](docs/images/01-man-hinh-chao.jpg)

### Cách dùng

1. **Tải tài liệu lên:** thả tệp PDF vào ô giữa trang (lần đầu) hoặc ô *Thêm
   tài liệu PDF* ở thanh bên. Tệp được thêm ngay, không cần bấm thêm nút nào
   (tối đa 50 MB mỗi tệp; thêm được nhiều tệp và chuyển qua lại trong danh sách
   tài liệu ở thanh bên).
2. **Hỏi** bằng một trong ba cách: gõ tên mục hoặc từ khoá vào ô tìm rồi nhấn
   Enter (hoặc nút *Tìm*), bấm một gợi ý, hoặc bấm một dòng trong *Dàn ý* ở thanh
   bên — mục đang đọc được tô nền trong dàn ý.
3. **Đọc.** Phía trên câu trả lời là tên tệp, khoảng trang, số khối văn bản và
   số ảnh đã cắt; cuối câu trả lời là dòng *Nguồn* (tệp, trang, mục) để đối chiếu
   với bản gốc. Cuối mỗi mục có nút *Mục trước* / *Mục tiếp* để đọc liền một
   mạch. Các câu hỏi đã xem nằm ở *Đã xem gần đây*.

Đường dẫn trên thanh địa chỉ mang mã phiên (`?phien=…`): tải lại trang hay mở lại
đường dẫn trong 24 giờ thì notebook vẫn còn. Ai có đường dẫn này cũng mở được
notebook đó, nên đừng gửi nó cho người không được xem tài liệu.

Khung *Thiết lập* ở cuối thanh bên gom các việc ít dùng: đổi tên notebook và *Xoá
notebook…* (xoá mọi tệp của phiên sau một bước xác nhận). Khi chạy với
`AI_NOTEBOOK_DEV=1`, khung này có thêm nút *Hiện thông tin kỹ thuật* (dữ liệu thô
của câu trả lời, để tìm lỗi); người dùng bình thường không thấy nút này.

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
│   │   └── storage.py          tệp tải lên, ảnh và notebook.json, theo từng phiên
│   ├── ui/                   Tầng giao diện (nơi duy nhất dùng Streamlit)
│   │   ├── page.py             lắp ráp trang
│   │   ├── sidebar.py          nguồn, dàn ý, lịch sử, thiết lập
│   │   ├── reader.py           ô hỏi, gợi ý, câu trả lời
│   │   ├── uploads.py          ô tải tệp: lưu và thêm tệp ngay khi thả
│   │   ├── components.py       dựng HTML và vẽ câu trả lời, dòng nguồn
│   │   ├── state.py            trạng thái phiên; ảnh chụp notebook để tải lại trang
│   │   ├── i18n.py, i18n.js    Việt hoá chữ gốc của Streamlit ngay trong trang
│   │   ├── theme.py, styles.css   bảng màu và CSS
│   │   └── data.py, compat.py     bộ đệm; khác biệt giữa các bản Streamlit
│   └── vectorstore/          Kho vector ChromaDB (tuỳ chọn, chưa nối vào giao diện)
├── tests/                    Bộ kiểm thử (pytest)
├── samples/                  Hai tài liệu mẫu do dự án tự soạn: sổ tay nhân viên (công ty hư cấu), bài giảng
├── scripts/
│   ├── start.ps1             Cài đặt và chạy trên Windows
│   ├── check.ps1             Chạy lint, kiểm tra định dạng và kiểm thử (-Ui: cả giao diện)
│   ├── ui_check.mjs          Kiểm tra giao diện trên Chrome thật (máy tính, điện thoại)
│   ├── benchmark.py          Đo tốc độ
│   ├── evaluate.py           Đo chất lượng tìm mục và tìm kiếm trên câu hỏi có nhãn
│   ├── make_sample_pdf.py    Dựng lại bài giảng mẫu
│   └── make_handbook_pdf.py  Dựng lại sổ tay nhân viên mẫu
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
| `AI_NOTEBOOK_DEV` | `false` | Chế độ người phát triển: thêm nút xem dữ liệu thô của câu trả lời |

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

Bộ kiểm thử có 507 ca (506 đạt, 1 bỏ qua), độ phủ dòng 96,6 %, gồm ba lớp:

- **Đơn vị** — xử lý chuỗi, nhận diện tiêu đề, phân loại khối, BM25, dựng HTML,
  trạng thái phiên, độ tương phản màu theo WCAG.
- **Trên PDF thật** — hai tài liệu mẫu tiếng Việt do dự án tự soạn (`samples/`)
  và các PDF dựng ngay trong lúc chạy (mục nhiều cấp, hình có chú thích, khung
  ghi chú, trang mục lục, header/footer). Với sổ tay mẫu: hỏi một quy định ra
  đúng mục, và hỏi điều sổ tay không có thì nhận “Không tìm thấy”.
- **Cả ứng dụng** — `tests/test_app.py` chạy ứng dụng bằng
  `streamlit.testing.v1.AppTest`: mở tài liệu, hỏi, tìm, bấm gợi ý, dòng nguồn,
  tải lại trang theo mã phiên, xoá notebook. Bỏ qua lớp này bằng
  `python -m pytest -m "not ui"`.

AppTest không vẽ CSS và không chạy JavaScript, nên phần giao diện phụ thuộc vào
trình duyệt được kiểm riêng bằng `scripts/ui_check.mjs` (Node 22+ và Chrome): mở
ứng dụng đang chạy ở bề ngang máy tính (1280×800) và điện thoại cảm ứng (375×812),
rồi đo 43 điều — chữ tiếng Việt của ô tải tệp và lỗi của nó, thẻ gợi ý rộng vừa
chữ, thẻ kết quả rộng bằng hàng tìm kiếm, nút cao ≥ 44 px trên màn hình cảm ứng,
dòng nguồn, không tràn ngang, tải lại trang không mất notebook. Chạy trên máy:

```powershell
.\scripts\check.ps1 -Ui
```

Ca bị bỏ qua thuộc cặp kiểm thử `chromadb` loại trừ nhau: một ca chỉ chạy khi
`chromadb` dùng được, ca kia chỉ chạy khi không, nên lần chạy nào cũng có đúng
một ca của cặp này bị bỏ qua.

Tài liệu mẫu được dựng lại bằng `python scripts/make_sample_pdf.py` (bài giảng)
và `python scripts/make_handbook_pdf.py` (sổ tay); cùng phông và cùng bản
PyMuPDF thì ra đúng từng byte như tệp trong kho. Hai script cần
năm tệp phông DejaVu: `DejaVuSerif.ttf`, `DejaVuSerif-Bold.ttf`,
`DejaVuSerif-Italic.ttf`, `DejaVuSans.ttf` và `DejaVuSansMono.ttf`. Mỗi tệp được
tìm riêng: trước hết trong thư mục `--font-dir`, rồi trong matplotlib nếu đã cài
(matplotlib kèm đủ cả năm tệp), rồi trong các thư mục phông thường gặp của
Linux/macOS. Nhiều ca kiểm thử dựa vào nội dung và bố cục của hai tài liệu này,
nên sau khi dựng lại cần chạy lại `python -m pytest`.

| Công cụ | Vai trò | Cấu hình |
| --- | --- | --- |
| [ruff](https://docs.astral.sh/ruff/) | Lint (`E, F, I, B, UP, SIM`) và định dạng | `pyproject.toml` |
| pytest-cov | Kiểm thử thất bại nếu độ phủ dưới 90 % | `pyproject.toml` |
| GitHub Actions | Năm việc chạy song song: lint; kiểm thử trên Linux/Windows × Python 3.10/3.12; kiểm thử với phiên bản thấp nhất; giao diện trên Chrome headless với Streamlit thấp nhất và mới nhất (lưu ảnh chụp từng bước 7 ngày); build ảnh Docker và chờ health check | `.github/workflows/ci.yml` |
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
  "hàm tự gọi lại chính nó"; "cưới vợ" không tìm ra "kết hôn". Câu hỏi kiểu nói
  chuyện chỉ được bỏ từ để hỏi, phần còn lại vẫn phải có chữ trong đoạn cần tìm.
  Tìm theo ý nghĩa cần mô hình tạo vector, chưa có trong bản này.
- **Bộ nhớ đệm nằm trong tiến trình**, không chia sẻ giữa nhiều máy chủ.
- **Chưa có đăng nhập.** Notebook gắn với mã phiên trong đường dẫn; ai có đường
  dẫn đều mở được nó trong 24 giờ. Muốn dùng chung cho cả công ty cần thêm đăng
  nhập và phân quyền.
- **Số đo chất lượng còn nhỏ.** 83 câu hỏi do chính dự án soạn, trên các PDF tự
  dựng; chưa đo trên tài liệu thật của một doanh nghiệp (xem
  [docs/BENCHMARK.md](docs/BENCHMARK.md)).

### Tài liệu thêm

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — các tầng, luồng dữ liệu, cách đọc
  PDF, BM25, bộ nhớ đệm và các quyết định thiết kế.
- [docs/DESIGN_REFERENCES.md](docs/DESIGN_REFERENCES.md) — tài liệu tham khảo về
  thiết kế web/UX và cách từng nguyên tắc được áp dụng vào giao diện.
- [docs/BENCHMARK.md](docs/BENCHMARK.md) — kết quả đo tốc độ và chất lượng tìm kiếm.
- [CHANGELOG.md](CHANGELOG.md) — lịch sử thay đổi.
