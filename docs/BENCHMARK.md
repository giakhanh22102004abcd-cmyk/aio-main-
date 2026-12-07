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

Sinh bởi `python scripts/evaluate.py --output docs/BENCHMARK.md` ngày 2026-12-07, trên 83 câu hỏi có nhãn trong `scripts/evaluate_questions.json`.

| Phép đo | Số câu | Kết quả |
| --- | ---: | ---: |
| Mở đúng mục (top-1), câu hỏi theo tên mục | 26 | 25/26 = 96,2 % |
| Recall@5, tìm theo nội dung (gõ “tìm:”) | 27 | 0,660 |
| MRR, tìm theo nội dung (gõ “tìm:”) | 27 | 0,796 |
| Recall@5, hỏi như khi nói chuyện | 20 | 0,562 |
| MRR, hỏi như khi nói chuyện | 20 | 0,504 |
| Hỏi như khi nói chuyện: có kết quả liên quan trong 5 kết quả đầu | 20 | 12/20 = 60,0 % |
| Tên mục không có trong tài liệu: không mở nhầm mục | 3 | 3/3 = 100,0 % |
| Nội dung không có trong tài liệu: không trả về đoạn nào | 4 | 3/4 = 75,0 % |
| Hỏi như khi nói chuyện, tài liệu không có đáp án: không trả về đoạn nào | 3 | 0/3 = 0,0 % |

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
| Từ khoá đúng như trong văn bản | 11 | 0,758 | 1,000 | 0 |
| Không dấu | 5 | 0,800 | 1,000 | 0 |
| Sai dấu thanh | 1 | 1,000 | 1,000 | 0 |
| Gõ sai một chữ cái | 4 | 0,125 | 0,250 | 3 |
| Mã nguồn, ký hiệu | 4 | 1,000 | 0,875 | 0 |
| Diễn đạt khác văn bản | 2 | 0,000 | 0,000 | 2 |
| Hỏi như khi nói chuyện | 20 | 0,562 | 0,504 | 5 |

### Các câu chưa đạt

Câu theo tên mục: mở sai mục. Câu theo nội dung: thiếu đoạn liên quan trong 5 kết quả đầu, hoặc kết quả đầu tiên không liên quan. Trong 26 câu theo nội dung chưa đạt, 10 câu không nhận được kết quả nào, 9 câu có kết quả đầu tiên đúng nhưng thiếu đoạn liên quan khác, 7 câu có kết quả đầu tiên không liên quan.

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
| tim-23 | Gõ sai một chữ cái | `embeding` | 0/2 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| tim-24 | Từ khoá đúng như trong văn bản | `two steps` | 1/3 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-27 | Gõ sai một chữ cái | `secnd point` | 0/1 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| tim-28 | Tài liệu không có đáp án | `cây nhị phân cân bằng` | cần: không có kết quả; ứng dụng trả về 2 đoạn |
| hoi-01 | Hỏi như khi nói chuyện | `được nghỉ phép bao nhiêu ngày` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 4 |
| hoi-03 | Hỏi như khi nói chuyện | `xin nghỉ phép như thế nào` | 1/4 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| hoi-07 | Hỏi như khi nói chuyện | `mấy giờ bắt đầu làm việc` | 1/1 đoạn liên quan trong 3 kết quả; kết quả liên quan đầu tiên ở hạng 3 |
| hoi-09 | Hỏi như khi nói chuyện | `cưới vợ được nghỉ mấy ngày` | 0/1 đoạn liên quan trong 1 kết quả; không có kết quả liên quan |
| hoi-10 | Hỏi như khi nói chuyện | `có được làm ở nhà không` | 0/1 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| hoi-11 | Hỏi như khi nói chuyện | `một tuần được làm từ xa mấy ngày` | 1/1 đoạn liên quan trong 2 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hoi-12 | Hỏi như khi nói chuyện | `đi công tác ở khách sạn được bao nhiêu tiền một đêm` | 0/1 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| hoi-13 | Hỏi như khi nói chuyện | `tiền ăn khi đi công tác là bao nhiêu` | 0/1 đoạn liên quan trong 1 kết quả; không có kết quả liên quan |
| hoi-14 | Hỏi như khi nói chuyện | `hoàn ứng cần những giấy tờ gì` | 0/2 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| hoi-15 | Hỏi như khi nói chuyện | `bao lâu thì được thanh toán hoàn ứng` | 0/1 đoạn liên quan trong 1 kết quả; không có kết quả liên quan |
| hoi-17 | Hỏi như khi nói chuyện | `mất laptop thì làm gì` | 0/2 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| hoi-20 | Hỏi như khi nói chuyện | `hỏi về hợp đồng thì gửi email cho ai` | 0/1 đoạn liên quan trong 0 kết quả; không có kết quả liên quan |
| hoi-21 | Tài liệu không có đáp án | `có được làm thêm giờ không` | cần: không có kết quả; ứng dụng trả về 3 đoạn |
| hoi-22 | Tài liệu không có đáp án | `lương tháng 13 được bao nhiêu` | cần: không có kết quả; ứng dụng trả về 3 đoạn |
| hoi-23 | Tài liệu không có đáp án | `công ty có chỗ gửi xe miễn phí không` | cần: không có kết quả; ứng dụng trả về 1 đoạn |

### Cách đo

- Mỗi câu hỏi đi qua `NotebookService.answer`, như khi người dùng gõ trong ô hỏi. Câu theo nội dung được gửi kèm tiền tố “tìm:”; câu hỏi như khi nói chuyện được gửi nguyên văn, và nếu ứng dụng mở một mục thay vì đưa ra đoạn văn thì câu đó tính là không có kết quả.
- Theo tên mục: đúng khi ứng dụng mở đúng mục ghi trong nhãn (ứng dụng chỉ mở một mục, nên đây là top-1).
- Theo nội dung: nhãn là các đoạn văn liên quan. Recall@5 là tỉ lệ đoạn liên quan nằm trong 5 kết quả đầu (ứng dụng trả về tối đa 5); MRR là trung bình của 1/hạng của kết quả liên quan đầu tiên, 0 nếu không có. Cả hai lấy trung bình trên các câu có đáp án.
- Đoạn liên quan là đoạn nêu trực tiếp điều câu hỏi cần, kể cả khi không lặp lại từ khoá; với bài tập và khung ghi chú, tính cả dòng tên bài/tên khung lẫn đoạn đề bài, không tính ví dụ.
- Tài liệu:
  - Tài liệu mẫu `samples/binary-search-algorithm.pdf` (tiếng Việt): 2 trang, 6 mục, 27 đoạn văn.
  - `build_synthetic_pdf` trong `tests/conftest.py` (tiếng Anh, mục cấp I/I.1, hình, khung mã, ghi chú): 3 trang, 6 mục, 16 đoạn văn.
  - `build_toc_pdf` trong `tests/conftest.py` (có trang mục lục): 2 trang, 2 mục, 2 đoạn văn.
  - Tài liệu mẫu `samples/so-tay-nhan-vien-mau.pdf` (sổ tay nhân viên của một công ty hư cấu, tiếng Việt): 3 trang, 10 mục, 38 đoạn văn.

### Giới hạn

- Bộ câu hỏi nhỏ (83 câu): với 26 câu theo tên mục, mỗi câu sai làm độ chính xác giảm 3,8 điểm phần trăm. Con số chỉ cho thấy xu hướng, chưa đủ để so sánh hai phiên bản chênh nhau ít.
- Các PDF đều do dự án tự dựng, ngắn và bố cục sạch; chưa đo trên tài liệu thật đa dạng (giáo trình dài, bản quét, nhiều cột, bảng biểu).
- Nhãn do chính phía phát triển ứng dụng soạn, một lượt, không có người chấm độc lập. Câu hỏi được viết khi đã biết nội dung tài liệu nên phần lớn dùng đúng từ ngữ của văn bản. Các kiểu “gõ sai một chữ cái” và “diễn đạt khác văn bản” được đưa vào dù biết trước là điểm yếu của so khớp theo từ.
- Nhóm “hỏi như khi nói chuyện” (trên sổ tay nhân viên mẫu) được thêm ngày 2026-12-07, sau khi dùng thử thấy câu hỏi dài không ra kết quả. Câu hỏi và nhãn được viết một lượt trước khi sửa phần tìm kiếm và giữ nguyên sau đó; người viết đã biết nội dung sổ tay.

Chạy lại: `python scripts/evaluate.py --details` để xem kết quả từng câu; thêm `--output docs/BENCHMARK.md` để ghi lại phần này.
<!-- evaluate:end -->

### Đọc kết quả

Phần này viết tay theo lần chạy ngày 2026-12-07; script không sinh ra nó và cả hai script đều giữ nguyên nó.
Nhãn được ghi trước lần chạy đầu tiên và không sửa theo kết quả.

- **Mở mục theo tên** đúng 25/26 câu, kể cả không dấu, sai dấu hay sai một chữ cái: tên mục được so khớp gần
  đúng trên chữ đã bỏ dấu, và số mục được ưu tiên hơn tên. Câu sai duy nhất, `mục 4` trên tài liệu đánh số
  La Mã, cho thấy số Ả Rập và số La Mã chưa được coi là một (`4` khác `IV`).
- **Tìm theo nội dung** (gõ “tìm:”) có MRR 0,796 nhưng Recall@5 chỉ 0,660. Trong 14 câu chưa đạt:
  - 5 câu không nhận được kết quả nào: gõ sai một chữ cái (`đệ qui`, `embeding`, `secnd point`) và diễn đạt
    khác văn bản. BM25 ở đây so khớp nguyên từ sau khi bỏ dấu, nên sai dấu thanh vẫn khớp (`đê quỳ`), còn
    sai một chữ cái hay đổi sang từ khác thì không.
  - 8 câu có kết quả đầu tiên đúng nhưng thiếu đoạn liên quan khác. Mỗi đoạn được chấm riêng và phải chứa
    quá nửa số từ của câu hỏi; dòng tên bài (“Bài 3: Căn bậc hai nguyên…”) và đoạn đề bài bên dưới là hai
    đoạn khác nhau, mà đề bài thường không lặp lại từ khoá.
  - 1 câu có kết quả đầu tiên không liên quan: `binary_search` được tách thành “binary” và “search” ở dấu
    `_`, nên tên tài liệu “Binary Search” đứng trên định nghĩa hàm.
- **Hỏi như khi nói chuyện** (20 câu trên sổ tay nhân viên mẫu, viết và gắn nhãn trước khi sửa). Trước khi
  sửa, chỉ 6/20 câu có đoạn liên quan trong 5 kết quả đầu (Recall@5 0,300, MRR 0,300): từ để hỏi (“được”,
  “bao nhiêu”, “thì”, “gì”) hiếm khi có trong văn bản nhưng vẫn tính vào quy tắc phải khớp quá nửa số từ. Sau
  khi bỏ từ để hỏi (chỉ khi gõ đúng dạng có dấu, để “là” không lẫn với “lá”): 12/20 câu, Recall@5 0,562, MRR
  0,504. Không câu nào trong 60 câu cũ kém đi; `embedding la gi` đạt thêm vì cụm “la gi” được bỏ.
  - 8 câu còn lại hỏi bằng chữ không có trong đoạn cần tìm: từ đồng nghĩa (“cưới vợ” và “kết hôn”, “làm ở
    nhà” và “làm việc từ xa”, “laptop” và “máy tính xách tay”, “tiền ăn” và “phụ cấp ăn uống”, “giấy tờ” và
    “hoá đơn, chứng từ”), hoặc chữ chỉ có ở tên mục: dòng “Khách sạn: tối đa 900.000 đồng/đêm” không có chữ
    “công tác”, chữ đó nằm ở tên mục 6. So khớp theo từ không giải quyết được nhóm thứ nhất; nhóm thứ hai
    có thể đỡ hơn nếu tính cả tên mục chứa đoạn văn.
  - Đổi lại, cả 3 câu sổ tay không có đáp án giờ đều nhận vài đoạn gần giống (trước khi sửa: 2/3 câu không
    nhận đoạn nào). Bỏ từ để hỏi thì câu còn ít từ, dễ khớp quá nửa hơn: “làm thêm giờ” khớp “Giờ làm việc”.
    Màn hình nói rõ ứng dụng so theo chữ, chưa hiểu nghĩa câu hỏi, và nhắc đọc kỹ trước khi dùng.
- **Câu không có đáp án:** `cây nhị phân cân bằng` vẫn nhận 2 đoạn vì trùng “nhị phân”, “bằng”, và sau khi
  bỏ dấu “cân” trùng “cần”. Ngoài quy tắc phải khớp quá nửa số từ, tìm kiếm chỉ có ngưỡng tương đối (35 %
  điểm của kết quả đứng đầu), không có ngưỡng điểm tuyệt đối.
- Các dòng của bảng theo kiểu câu hỏi gồm những câu khác nhau nên không so trực tiếp được với nhau. Mỗi câu
  không dấu trong phần tìm theo nội dung đều có một câu có dấu tương ứng (`de quy` và `đệ quy`…), và hai câu
  cho cùng kết quả.
