# Kết quả đo

## Tốc độ

Sinh bởi `python scripts/benchmark.py --pages 200 --repeat 7` ngày 2026-12-05.

- Máy đo: Windows 11, AMD64, AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD
- Python 3.11.9 · PyMuPDF 1.24.0 · Streamlit 1.35.0
- Mỗi thao tác chạy 7 lần; thời gian tính bằng mili giây (ms).
- “Lần đầu”: bộ nhớ đệm trống. “Các lần sau”: tài liệu đã được phân tích ở câu hỏi trước.

| Tài liệu | Thao tác | Nhanh nhất | Trung vị | Chậm nhất | Ghi chú |
| --- | --- | ---: | ---: | ---: | --- |
| Mẫu (2 trang) | Mở và phân tích tài liệu | 21,5 | 22,1 | 30,3 | 2 trang |
| Mẫu (2 trang) | — tính trên mỗi trang | 10,7 | 11,1 | 15,1 |  |
| Mẫu (2 trang) | Lập dàn ý — lần đầu | 21,6 | 22,1 | 23,4 | 6 tiêu đề |
| Mẫu (2 trang) | Xem một mục — lần đầu | 31,7 | 33,6 | 41,6 | phân tích + cắt ảnh nếu mục có khung mã |
| Mẫu (2 trang) | Xem một mục — các lần sau | 13,9 | 14,1 | 14,7 | dùng kết quả phân tích đã nhớ |
| Mẫu (2 trang) | Tìm theo nội dung — lần đầu | 23,8 | 24,4 | 29,0 | phân tích + lập chỉ mục + truy vấn |
| Mẫu (2 trang) | Tìm theo nội dung — các lần sau | 0,75 | 0,80 | 1,11 | dùng chỉ mục đã nhớ |
| Mẫu (2 trang) | Lập chỉ mục BM25 | 1,59 | 2,77 | 3,05 | 27 đoạn văn |
| Mẫu (2 trang) | Một truy vấn BM25 | 0,06 | 0,06 | 0,10 | trung bình của 200 truy vấn hai từ |
| Dài (200 trang) | Mở và phân tích tài liệu | 899 | 959 | 1 100 | 200 trang |
| Dài (200 trang) | — tính trên mỗi trang | 4,49 | 4,79 | 5,50 |  |
| Dài (200 trang) | Lập dàn ý — lần đầu | 1 083 | 1 117 | 1 205 | 200 tiêu đề |
| Dài (200 trang) | Xem một mục — lần đầu | 1 052 | 1 095 | 1 118 | phân tích + cắt ảnh nếu mục có khung mã |
| Dài (200 trang) | Xem một mục — các lần sau | 1,99 | 2,08 | 2,36 | dùng kết quả phân tích đã nhớ |
| Dài (200 trang) | Tìm theo nội dung — lần đầu | 1 149 | 1 226 | 1 312 | phân tích + lập chỉ mục + truy vấn |
| Dài (200 trang) | Tìm theo nội dung — các lần sau | 3,74 | 4,04 | 6,63 | dùng chỉ mục đã nhớ |
| Dài (200 trang) | Lập chỉ mục BM25 | 108 | 116 | 131 | 840 đoạn văn |
| Dài (200 trang) | Một truy vấn BM25 | 1,95 | 2,07 | 2,56 | trung bình của 200 truy vấn hai từ |

Số liệu phụ thuộc máy và những gì máy đang chạy cùng lúc; cột “Nhanh nhất” ít bị nhiễu nhất.
Hãy chạy lại lệnh trên để có con số của máy bạn.

<!-- evaluate:start -->
## Chất lượng tìm kiếm

Sinh bởi `python scripts/evaluate.py --output docs/BENCHMARK.md` ngày 2026-12-07, trên 60 câu hỏi có nhãn trong `scripts/evaluate_questions.json`.

| Phép đo | Số câu | Kết quả |
| --- | ---: | ---: |
| Mở đúng mục (top-1), câu hỏi theo tên mục | 26 | 25/26 = 96,2 % |
| Recall@5, tìm theo nội dung | 27 | 0,642 |
| MRR, tìm theo nội dung | 27 | 0,796 |
| Tên mục không có trong tài liệu: không mở nhầm mục | 3 | 3/3 = 100,0 % |
| Nội dung không có trong tài liệu: không trả về đoạn nào | 4 | 3/4 = 75,0 % |

### Theo kiểu câu hỏi

| Câu hỏi theo tên mục | Số câu | Mở đúng mục |
| --- | ---: | ---: |
| Đúng tên đầy đủ, kèm số mục | 4 | 4/4 = 100,0 % |
| Chỉ tên mục, không số | 5 | 5/5 = 100,0 % |
| Không dấu | 3 | 3/3 = 100,0 % |
| Sai dấu thanh | 2 | 2/2 = 100,0 % |
| Gõ sai một chữ cái | 3 | 3/3 = 100,0 % |
| Chỉ số mục | 5 | 4/5 = 80,0 % |
| Số mục đúng, tên viết lệch | 2 | 2/2 = 100,0 % |
| Một phần tên mục | 1 | 1/1 = 100,0 % |
| Viết hoa toàn bộ | 1 | 1/1 = 100,0 % |

| Tìm theo nội dung | Số câu | Recall@5 | MRR | Không có kết quả |
| --- | ---: | ---: | ---: | ---: |
| Từ khoá đúng như trong văn bản | 11 | 0,712 | 1,000 | 0 |
| Không dấu | 5 | 0,800 | 1,000 | 0 |
| Sai dấu thanh | 1 | 1,000 | 1,000 | 0 |
| Gõ sai một chữ cái | 4 | 0,125 | 0,250 | 3 |
| Mã nguồn, ký hiệu | 4 | 1,000 | 0,875 | 0 |
| Diễn đạt khác văn bản | 2 | 0,000 | 0,000 | 2 |

### Các câu chưa đạt

Câu theo tên mục: mở sai mục. Câu theo nội dung: thiếu đoạn liên quan trong 5 kết quả đầu, hoặc kết quả đầu tiên không liên quan. Trong 15 câu theo nội dung chưa đạt, 5 câu không nhận được kết quả nào, 9 câu có kết quả đầu tiên đúng nhưng thiếu đoạn liên quan khác, 1 câu có kết quả đầu tiên không liên quan.

| Mã | Kiểu | Câu hỏi | Kết quả |
| --- | --- | --- | --- |
| muc-23 | Chỉ số mục | `mục 4` | cần “IV. Conclusion”; ứng dụng không mở mục nào |
| tim-04 | Gõ sai một chữ cái | `đệ qui` | 0/4 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| tim-07 | Từ khoá đúng như trong văn bản | `căn bậc hai` | 1/2 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-08 | Không dấu | `can bac hai` | 1/2 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-09 | Gõ sai một chữ cái | `căn bậc hia` | 1/2 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-10 | Từ khoá đúng như trong văn bản | `giá trị trùng nhau` | 1/2 đoạn liên quan trong 2 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-11 | Không dấu | `gia tri trung nhau` | 1/2 đoạn liên quan trong 2 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-15 | Mã nguồn, ký hiệu | `binary_search` | 2/2 đoạn liên quan trong 3 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| tim-18 | Từ khoá đúng như trong văn bản | `lần xuất hiện cuối cùng` | 1/2 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-19 | Diễn đạt khác văn bản | `độ phức tạp thời gian` | 0/2 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| tim-20 | Diễn đạt khác văn bản | `điều kiện để dùng` | 0/2 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| tim-21 | Từ khoá đúng như trong văn bản | `embedding vector` | 1/2 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-22 | Từ khoá đúng như trong văn bản | `embedding la gi` | 1/2 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-23 | Gõ sai một chữ cái | `embeding` | 0/2 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| tim-24 | Từ khoá đúng như trong văn bản | `two steps` | 1/3 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-27 | Gõ sai một chữ cái | `secnd point` | 0/1 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| tim-28 | Tài liệu không có đáp án | `cây nhị phân cân bằng` | cần: không có kết quả; ứng dụng trả về 2 đoạn |

### Cách đo

- Mỗi câu hỏi đi qua `NotebookService.answer`, như khi người dùng gõ trong ô hỏi. Câu theo nội dung được gửi kèm tiền tố “tìm:”.
- Theo tên mục: đúng khi ứng dụng mở đúng mục ghi trong nhãn (ứng dụng chỉ mở một mục, nên đây là top-1).
- Theo nội dung: nhãn là các đoạn văn liên quan. Recall@5 là tỉ lệ đoạn liên quan nằm trong 5 kết quả đầu (ứng dụng trả về tối đa 5); MRR là trung bình của 1/hạng của kết quả liên quan đầu tiên, 0 nếu không có. Cả hai lấy trung bình trên các câu có đáp án.
- Đoạn liên quan là đoạn nêu trực tiếp điều câu hỏi cần, kể cả khi không lặp lại từ khoá; với bài tập và khung ghi chú, tính cả dòng tên bài/tên khung lẫn đoạn đề bài, không tính ví dụ.
- Tài liệu:
  - Tài liệu mẫu `samples/binary-search-algorithm.pdf` (tiếng Việt): 2 trang, 6 mục, 27 đoạn văn.
  - `build_synthetic_pdf` trong `tests/conftest.py` (tiếng Anh, mục cấp I/I.1, hình, khung mã, ghi chú): 3 trang, 6 mục, 16 đoạn văn.
  - `build_toc_pdf` trong `tests/conftest.py` (có trang mục lục): 2 trang, 2 mục, 2 đoạn văn.

### Giới hạn

- Bộ câu hỏi nhỏ (60 câu): với 26 câu theo tên mục, mỗi câu sai làm độ chính xác giảm 3,8 điểm phần trăm. Con số chỉ cho thấy xu hướng, chưa đủ để so sánh hai phiên bản chênh nhau ít.
- Các PDF đều do dự án tự dựng, ngắn và bố cục sạch; chưa đo trên tài liệu thật đa dạng (giáo trình dài, bản quét, nhiều cột, bảng biểu).
- Nhãn do chính phía phát triển ứng dụng soạn, một lượt, không có người chấm độc lập. Câu hỏi được viết khi đã biết nội dung tài liệu nên phần lớn dùng đúng từ ngữ của văn bản. Các kiểu “gõ sai một chữ cái” và “diễn đạt khác văn bản” được đưa vào dù biết trước là điểm yếu của so khớp theo từ.

Chạy lại: `python scripts/evaluate.py --details` để xem kết quả từng câu; thêm `--output docs/BENCHMARK.md` để ghi lại phần này.
<!-- evaluate:end -->

### Đọc kết quả

Phần này viết tay theo lần chạy ngày 2026-12-07; script không sinh ra nó và cả hai script đều giữ nguyên nó.
Nhãn được ghi trước lần chạy đầu tiên và không sửa theo kết quả.

- **Mở mục theo tên** đúng 25/26 câu, kể cả không dấu, sai dấu hay sai một chữ cái: tên mục được so khớp gần
  đúng trên chữ đã bỏ dấu, và số mục được ưu tiên hơn tên. Câu sai duy nhất, `mục 4` trên tài liệu đánh số
  La Mã, cho thấy số Ả Rập và số La Mã chưa được coi là một (`4` khác `IV`).
- **Tìm theo nội dung** có MRR 0,796 nhưng Recall@5 chỉ 0,642. Trong 15 câu chưa đạt:
  - 5 câu không nhận được kết quả nào: gõ sai một chữ cái (`đệ qui`, `embeding`, `secnd point`) và diễn đạt
    khác văn bản. BM25 ở đây so khớp nguyên từ sau khi bỏ dấu, nên sai dấu thanh vẫn khớp (`đê quỳ`), còn
    sai một chữ cái hay đổi sang từ khác thì không.
  - 9 câu có kết quả đầu tiên đúng nhưng thiếu đoạn liên quan khác. Mỗi đoạn được chấm riêng và phải chứa
    quá nửa số từ của câu hỏi; dòng tên bài (“Bài 3: Căn bậc hai nguyên…”) và đoạn đề bài bên dưới là hai
    đoạn khác nhau, mà đề bài thường không lặp lại từ khoá.
  - 1 câu có kết quả đầu tiên không liên quan: `binary_search` được tách thành “binary” và “search” ở dấu
    `_`, nên tên tài liệu “Binary Search” đứng trên định nghĩa hàm.
- **Câu không có đáp án:** `cây nhị phân cân bằng` vẫn nhận 2 đoạn vì trùng “nhị phân”, “bằng”, và sau khi
  bỏ dấu “cân” trùng “cần”. Ngoài quy tắc phải khớp quá nửa số từ, tìm kiếm chỉ có ngưỡng tương đối (35 %
  điểm của kết quả đứng đầu), không có ngưỡng điểm tuyệt đối.
- Các dòng của bảng theo kiểu câu hỏi gồm những câu khác nhau nên không so trực tiếp được với nhau. Mỗi câu
  không dấu trong phần tìm theo nội dung đều có một câu có dấu tương ứng (`de quy` và `đệ quy`…), và hai câu
  cho cùng kết quả.
