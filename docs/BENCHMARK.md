# Kết quả đo

## Tốc độ

Sinh bởi `python scripts/benchmark.py --pages 200 --repeat 7` ngày 2026-12-26.

- Máy đo: Linux 6.18.44-fc-v5705, x86_64, Intel(R) Xeon(R) Processor @ 2.30GHz, 2 nhân
- Python 3.12.3 · PyMuPDF 2.3 · Streamlit 1.69.0
- Mỗi thao tác chạy 7 lần; thời gian tính bằng mili giây (ms).
- “Lần đầu”: bộ nhớ đệm trống. “Các lần sau”: tài liệu đã được phân tích ở câu hỏi trước.

| Tài liệu | Thao tác | Nhanh nhất | Trung vị | Chậm nhất | Ghi chú |
| --- | --- | ---: | ---: | ---: | --- |
| Mẫu (2 trang) | Mở và phân tích tài liệu | 16,3 | 18,8 | 22,6 | 2 trang |
| Mẫu (2 trang) | — tính trên mỗi trang | 8,13 | 9,39 | 11,3 |  |
| Mẫu (2 trang) | Lập dàn ý — lần đầu | 16,7 | 19,7 | 24,8 | 6 tiêu đề |
| Mẫu (2 trang) | Xem một mục — lần đầu | 32,3 | 38,7 | 66,3 | phân tích + cắt ảnh nếu mục có khung mã |
| Mẫu (2 trang) | Xem một mục — các lần sau | 10,2 | 10,4 | 10,6 | dùng kết quả phân tích đã nhớ |
| Mẫu (2 trang) | Tìm theo nội dung — lần đầu | 30,7 | 31,6 | 32,9 | phân tích + lập chỉ mục + truy vấn |
| Mẫu (2 trang) | Tìm theo nội dung — các lần sau | 0,57 | 0,62 | 0,96 | dùng chỉ mục đã nhớ |
| Mẫu (2 trang) | Lập chỉ mục BM25 | 2,48 | 2,54 | 2,88 | 27 đoạn văn |
| Mẫu (2 trang) | Một truy vấn BM25 | 0,27 | 0,29 | 0,31 | trung bình của 200 truy vấn hai từ |
| Mẫu (2 trang) | Đọc tài liệu theo nghĩa | 418 | 444 | 464 | một lần cho mỗi tài liệu, ở luồng nền |
| Mẫu (2 trang) | Một câu hỏi, chữ + nghĩa — các lần sau | 5,88 | 6,38 | 6,94 | dùng chỉ mục và vectơ đã nhớ |
| Dài (200 trang) | Mở và phân tích tài liệu | 889 | 1 031 | 1 116 | 200 trang |
| Dài (200 trang) | — tính trên mỗi trang | 4,44 | 5,15 | 5,58 |  |
| Dài (200 trang) | Lập dàn ý — lần đầu | 822 | 1 026 | 1 175 | 200 tiêu đề |
| Dài (200 trang) | Xem một mục — lần đầu | 1 042 | 1 070 | 1 160 | phân tích + cắt ảnh nếu mục có khung mã |
| Dài (200 trang) | Xem một mục — các lần sau | 0,80 | 0,82 | 1,37 | dùng kết quả phân tích đã nhớ |
| Dài (200 trang) | Tìm theo nội dung — lần đầu | 1 095 | 1 136 | 1 488 | phân tích + lập chỉ mục + truy vấn |
| Dài (200 trang) | Tìm theo nội dung — các lần sau | 3,53 | 3,67 | 4,36 | dùng chỉ mục đã nhớ |
| Dài (200 trang) | Lập chỉ mục BM25 | 99,3 | 108 | 125 | 840 đoạn văn |
| Dài (200 trang) | Một truy vấn BM25 | 2,80 | 2,92 | 3,26 | trung bình của 200 truy vấn hai từ |
| Dài (200 trang) | Đọc tài liệu theo nghĩa | 16 333 | 20 352 | 24 844 | một lần cho mỗi tài liệu, ở luồng nền |
| Dài (200 trang) | Một câu hỏi, chữ + nghĩa — các lần sau | 25,7 | 27,3 | 33,4 | dùng chỉ mục và vectơ đã nhớ |

Số liệu phụ thuộc máy và những gì máy đang chạy cùng lúc; cột “Nhanh nhất” ít bị nhiễu nhất.
Hãy chạy lại lệnh trên để có con số của máy bạn.

<!-- evaluate:start -->
## Chất lượng tìm kiếm

Sinh bởi `python scripts/evaluate.py --output docs/BENCHMARK.md` ngày 2026-12-27.

- **Chỉ so chữ**: BM25 trên chữ đã trả dấu và sửa lỗi gõ, tính cả tên mục. Luôn có, không cần cài thêm gì.
- **Chữ + nghĩa**: cộng thêm mô hình multilingual-e5-small chạy trên máy (`requirements-semantic.txt`).

### Bộ kiểm tra: 57 câu

Câu hỏi như khi nói chuyện trên một tài liệu có thật: hướng dẫn sử dụng của phần mềm TTS Manager, viết cho nhân sự đọc. Câu hỏi và nhãn được viết và khoá lại (commit riêng) trước khi viết phần tìm theo nghĩa, không dùng để chỉnh con số nào. Đây là bộ đáng tin nhất trong hai bộ. (`scripts/evaluate_questions_kiem_tra.json`)

| Phép đo | Số câu | Bản trước | Chỉ so chữ | Chữ + nghĩa |
| --- | ---: | ---: | ---: | ---: |
| Câu hỏi: đoạn đứng đầu là đoạn đúng | 45 | 22/45 = 48,9 % | 30/45 = 66,7 % | 30/45 = 66,7 % |
| Câu hỏi: có đoạn đúng trong 5 kết quả đầu | 45 | 24/45 = 53,3 % | 42/45 = 93,3 % | 45/45 = 100,0 % |
| Câu hỏi: Recall@5 | 45 | 0,489 | 0,870 | 0,959 |
| Câu hỏi: MRR | 45 | 0,507 | 0,750 | 0,803 |
| Tài liệu không có đáp án: nhận ra | 12 | 8/12 = 66,7 % | 8/12 = 66,7 % | 8/12 = 66,7 % |
| Có đáp án nhưng báo không chắc (càng ít càng tốt) | 45 | — | 9/45 = 20,0 % | 2/45 = 4,4 % |

Theo kiểu câu hỏi, cách “Chữ + nghĩa”:

| Kiểu | Số câu | Có đoạn đúng trong 5 kết quả đầu | Recall@5 | MRR |
| --- | ---: | ---: | ---: | ---: |
| Hỏi như khi nói chuyện | 38 | 38/38 | 0,952 | 0,814 |
| Hỏi không dấu | 4 | 4/4 | 1,000 | 0,708 |
| Hỏi có lỗi gõ | 3 | 3/3 | 1,000 | 0,778 |

<details><summary>20 câu chưa đạt trọn vẹn với cách “Chữ + nghĩa”</summary>

Câu theo tên mục: mở sai mục. Câu theo nội dung: thiếu một đoạn liên quan, đoạn đứng đầu không phải đoạn đúng, hoặc tài liệu không có đáp án mà ứng dụng không nhận ra.

| Mã | Kiểu | Câu hỏi | Kết quả |
| --- | --- | --- | --- |
| hd-01 | Hỏi như khi nói chuyện | `thực tập sinh phải đi đủ bao nhiêu buổi` | 2/3 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 4 |
| hd-05 | Hỏi như khi nói chuyện | `app có nhắc khi sắp có người mới vào không` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 3 |
| hd-07 | Hỏi như khi nói chuyện | `làm sao biết sắp tới có thiếu người không` | 1/2 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 5 |
| hd-10 | Hỏi như khi nói chuyện | `màu đỏ trên danh sách nghĩa là gì` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 3 |
| hd-11 | Hỏi như khi nói chuyện | `cập nhật bản mới có bị mất dữ liệu cũ không` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hd-12 | Hỏi như khi nói chuyện | `tắt cửa sổ rồi mà phần mềm cũ vẫn còn chạy` | 1/2 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| hd-14 | Hỏi như khi nói chuyện | `windows cảnh báo không cho mở file` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hd-21 | Hỏi như khi nói chuyện | `vào bằng điện thoại có cần mật khẩu không` | 1/2 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hd-22 | Hỏi như khi nói chuyện | `điện thoại quét mã mà không lên gì` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hd-24 | Hỏi như khi nói chuyện | `sửa ở bảng tính bao lâu thì app cập nhật` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hd-30 | Hỏi như khi nói chuyện | `bạn nào nghỉ giữa chừng thì tính số buổi đến ngày nào` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hd-31 | Hỏi như khi nói chuyện | `báo trước mấy ngày khi có người sắp kết thúc` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 3 |
| hd-32 | Hỏi như khi nói chuyện | `vì sao hồ sơ bị báo thiếu thông tin` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hd-39 | Hỏi không dấu | `dien thoai khong vao duoc app` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 3 |
| hd-42 | Hỏi không dấu | `doi ma thuc tap sinh duoc khong` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hd-43 | Hỏi có lỗi gõ | `phím tăt để thêm thực tập sinh` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 3 |
| hd-47 | Tài liệu không có đáp án | `có tính tiền lương cho thực tập sinh không` | tài liệu không có đáp án; ứng dụng trả về 3 đoạn |
| hd-54 | Tài liệu không có đáp án | `làm sao in giấy chứng nhận thực tập` | tài liệu không có đáp án; ứng dụng trả về 5 đoạn |
| hd-55 | Tài liệu không có đáp án | `thực tập sinh mặc đồng phục gì` | tài liệu không có đáp án; ứng dụng trả về 3 đoạn |
| hd-57 | Tài liệu không có đáp án | `nhắn tin cho thực tập sinh ngay trong app được không` | tài liệu không có đáp án; ứng dụng trả về 5 đoạn |

</details>

### Bộ phát triển: 83 câu

Câu hỏi trên các tài liệu do dự án tự soạn. Bộ này đã được dùng để chọn trọng số và quy tắc, nên kết quả đẹp hơn thực tế; nó còn ở đây để thấy không có gì kém đi so với bản trước. (`scripts/evaluate_questions.json`)

| Phép đo | Số câu | Bản trước | Chỉ so chữ | Chữ + nghĩa |
| --- | ---: | ---: | ---: | ---: |
| Theo tên mục: mở đúng mục | 26 | 25/26 = 96,2 % | 26/26 = 100,0 % | 26/26 = 100,0 % |
| Từ khoá: đoạn đứng đầu là đoạn đúng | 27 | 21/27 = 77,8 % | 25/27 = 92,6 % | 25/27 = 92,6 % |
| Từ khoá: có đoạn đúng trong 5 kết quả đầu | 27 | 22/27 = 81,5 % | 27/27 = 100,0 % | 27/27 = 100,0 % |
| Từ khoá: Recall@5 | 27 | 0,660 | 0,938 | 0,938 |
| Từ khoá: MRR | 27 | 0,796 | 0,963 | 0,963 |
| Câu hỏi: đoạn đứng đầu là đoạn đúng | 20 | 9/20 = 45,0 % | 13/20 = 65,0 % | 16/20 = 80,0 % |
| Câu hỏi: có đoạn đúng trong 5 kết quả đầu | 20 | 12/20 = 60,0 % | 20/20 = 100,0 % | 20/20 = 100,0 % |
| Câu hỏi: Recall@5 | 20 | 0,562 | 0,975 | 1,000 |
| Câu hỏi: MRR | 20 | 0,504 | 0,785 | 0,900 |
| Tên mục không có: không mở nhầm | 3 | 3/3 = 100,0 % | 3/3 = 100,0 % | 3/3 = 100,0 % |
| Tài liệu không có đáp án: nhận ra | 7 | 3/7 = 42,9 % | 4/7 = 57,1 % | 4/7 = 57,1 % |
| Có đáp án nhưng báo không chắc (càng ít càng tốt) | 47 | — | 5/47 = 10,6 % | 2/47 = 4,3 % |

Theo kiểu câu hỏi, cách “Chữ + nghĩa”:

| Kiểu | Số câu | Có đoạn đúng trong 5 kết quả đầu | Recall@5 | MRR |
| --- | ---: | ---: | ---: | ---: |
| Từ khoá đúng như trong văn bản | 11 | 11/11 | 0,894 | 1,000 |
| Không dấu | 5 | 5/5 | 0,900 | 1,000 |
| Sai dấu thanh | 1 | 1/1 | 1,000 | 1,000 |
| Gõ sai một chữ cái | 4 | 4/4 | 1,000 | 1,000 |
| Mã nguồn, ký hiệu | 4 | 4/4 | 1,000 | 0,875 |
| Diễn đạt khác văn bản | 2 | 2/2 | 1,000 | 0,750 |
| Hỏi như khi nói chuyện | 20 | 20/20 | 1,000 | 0,900 |

<details><summary>12 câu chưa đạt trọn vẹn với cách “Chữ + nghĩa”</summary>

Câu theo tên mục: mở sai mục. Câu theo nội dung: thiếu một đoạn liên quan, đoạn đứng đầu không phải đoạn đúng, hoặc tài liệu không có đáp án mà ứng dụng không nhận ra.

| Mã | Kiểu | Câu hỏi | Kết quả |
| --- | --- | --- | --- |
| tim-10 | Từ khoá đúng như trong văn bản | `giá trị trùng nhau` | 1/2 đoạn liên quan trong 2 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-11 | Không dấu | `gia tri trung nhau` | 1/2 đoạn liên quan trong 2 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-15 | Mã nguồn, ký hiệu | `binary_search` | 2/2 đoạn liên quan trong 3 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| tim-20 | Diễn đạt khác văn bản | `điều kiện để dùng` | 2/2 đoạn liên quan trong 3 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| tim-24 | Từ khoá đúng như trong văn bản | `two steps` | 1/3 đoạn liên quan trong 1 kết quả; kết quả liên quan đầu tiên ở hạng 1 |
| tim-28 | Tài liệu không có đáp án | `cây nhị phân cân bằng` | tài liệu không có đáp án; ứng dụng trả về 4 đoạn |
| hoi-01 | Hỏi như khi nói chuyện | `được nghỉ phép bao nhiêu ngày` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hoi-07 | Hỏi như khi nói chuyện | `mấy giờ bắt đầu làm việc` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hoi-09 | Hỏi như khi nói chuyện | `cưới vợ được nghỉ mấy ngày` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2 |
| hoi-10 | Hỏi như khi nói chuyện | `có được làm ở nhà không` | 1/1 đoạn liên quan trong 5 kết quả; kết quả liên quan đầu tiên ở hạng 2, nói rõ là không chắc |
| hoi-21 | Tài liệu không có đáp án | `có được làm thêm giờ không` | tài liệu không có đáp án; ứng dụng trả về 5 đoạn |
| hoi-22 | Tài liệu không có đáp án | `lương tháng 13 được bao nhiêu` | tài liệu không có đáp án; ứng dụng trả về 5 đoạn |

</details>

### Cách đo

- Mỗi câu hỏi đi qua `NotebookService.answer`, như khi người dùng gõ trong ô hỏi. Từ khoá được gửi kèm tiền tố “tìm:”; câu hỏi được gửi nguyên văn, và nếu ứng dụng mở một mục thay vì đưa ra đoạn văn thì câu đó tính là không có kết quả.
- Theo tên mục: đúng khi ứng dụng mở đúng mục ghi trong nhãn (ứng dụng chỉ mở một mục, nên đây là top-1).
- Theo nội dung: nhãn là các đoạn văn liên quan. Recall@5 là tỉ lệ đoạn liên quan nằm trong 5 kết quả đầu (ứng dụng trả về tối đa 5); MRR là trung bình của 1/hạng của kết quả liên quan đầu tiên, 0 nếu không có.
- Tài liệu không có đáp án: đúng khi ứng dụng không trả về đoạn nào, hoặc nói rõ “có thể tài liệu này không nói về…”. Bản trước chưa biết nói không chắc, nên chỉ tính số câu không trả về đoạn nào.
- Đoạn liên quan là đoạn nêu trực tiếp điều câu hỏi cần, kể cả khi không lặp lại từ khoá; với bài tập và khung ghi chú, tính cả dòng tên bài/tên khung lẫn đoạn đề bài, không tính ví dụ.
- Tài liệu:
  - Tài liệu mẫu `samples/binary-search-algorithm.pdf` (tiếng Việt): 2 trang, 6 mục, 27 đoạn văn.
  - `build_synthetic_pdf` trong `tests/conftest.py` (tiếng Anh, mục cấp I/I.1, hình, khung mã, ghi chú): 3 trang, 6 mục, 16 đoạn văn.
  - `build_toc_pdf` trong `tests/conftest.py` (có trang mục lục): 2 trang, 2 mục, 2 đoạn văn.
  - Tài liệu mẫu `samples/so-tay-nhan-vien-mau.pdf` (sổ tay nhân viên của một công ty hư cấu, tiếng Việt): 3 trang, 10 mục, 38 đoạn văn.
  - `samples/huong-dan-tts-manager.pdf` (hướng dẫn sử dụng có thật của một phần mềm khác, tiếng Việt): 5 trang, 10 mục, 69 đoạn văn.

### Giới hạn

- Hai bộ câu hỏi đều nhỏ: chênh nhau vài câu chưa nói lên điều gì.
- Câu hỏi và nhãn do phía phát triển soạn, không có người chấm độc lập, và người viết đã đọc tài liệu. Vì vậy phần dưới đo thêm trên một bộ câu hỏi công khai do người khác viết.
- Người viết phần tìm kiếm đã thấy bản trước trả lời từng câu của bộ kiểm tra trước khi bắt đầu sửa.
- Chưa đo trên giáo trình dài, bản quét, tài liệu nhiều cột hay nhiều bảng.

Chạy lại: `python scripts/evaluate.py --details` để xem kết quả từng câu; thêm `--output docs/BENCHMARK.md` để ghi lại phần này.
<!-- evaluate:end -->

### Đọc kết quả

Phần này viết tay theo lần chạy ngày 26/12/2026; các script không sinh ra nó và giữ nguyên nó.

**Cái gì tốt lên, và nhờ đâu.** Bản trước chỉ giữ đoạn chứa quá nửa số từ của câu hỏi. Quy tắc đó hợp với từ khoá,
nhưng câu hỏi như khi nói chuyện hay dùng chữ khác tài liệu, nên 21/45 câu của bộ kiểm tra không tìm ra đoạn đúng.
Bản này thay bằng bốn việc:

1. **Trả dấu và sửa chữ gõ sai** theo chữ có trong tài liệu và một danh sách từ thường gặp, trước khi tìm.
2. **Tính cả tên mục và tiêu đề phụ.** Dòng “Khách sạn: tối đa 900.000 đồng/đêm” không có chữ “công tác”; chữ đó
   nằm ở tên mục 6.
3. **Không giấu kết quả.** Câu hỏi nào cũng được xếp hạng; đoạn đứng đầu còn quá xa thì ứng dụng nói rõ là không chắc.
4. **So theo nghĩa** (khi có mô hình), cộng vào điểm chữ.

Ba việc đầu không cần mô hình nào và đưa bộ kiểm tra từ 24 lên 42/45 câu. Mô hình thêm ba câu cuối và giảm số lần
báo nhầm “không chắc” từ 9 xuống 2.

**Trả dấu là phần đáng nhất khi người dùng gõ không dấu.** Mô hình đa ngữ gần như không đọc được tiếng Việt không dấu:
trên XQuAD-vi, chỉ so nghĩa thì đoạn đúng đứng đầu tụt từ 94,5 % xuống 31,1 %. Trả dấu trước khi hỏi mô hình kéo lại
thành 92,4 %, cộng thêm điểm chữ thành 95,2 %, gần bằng câu gõ đủ dấu (bảng “Bỏ từng phần” ở dưới).

**Cái gì chưa tốt.**

- *Đoạn đúng đứng ngay đầu* trên bộ kiểm tra mới đạt 30/45, và mô hình không làm con số này tăng (trên XQuAD-vi thì
  có: 92,6 % lên 96,0 %). Tài liệu hướng dẫn có nhiều đoạn ngắn cùng nói về một việc, nên cả năm kết quả vẫn được
  hiện ra để người đọc chọn.
- *Biết là tài liệu không có câu trả lời* vẫn yếu: 8/12 câu ở cả ba cách, khoảng một nửa trên XQuAD-vi. Bốn câu bị
  nhận nhầm hỏi đúng chủ đề của tài liệu nhưng về một chi tiết không có trong đó, như “có tính tiền lương cho thực tập
  sinh không”. Trên sổ tay mẫu là “lương tháng 13 được bao nhiêu”. Vì vậy ứng dụng luôn hiện nguyên văn kèm số trang,
  không tự viết câu trả lời.
- *Đoán dấu sai* khoảng 3 chữ trong 100: trên tài liệu của bộ kiểm tra, “them cot moi vao bang” thành “thêm cột mỗi vào
  bằng”. Dòng “Đã tìm: …” cho người dùng thấy ứng dụng đã hiểu câu gõ thành gì.

**Để con số đáng tin.**

- Câu hỏi và nhãn của bộ kiểm tra nằm trong một commit riêng, trước mọi thay đổi ở phần tìm kiếm. Sau đó chỉ sửa một
  trích đoạn nhãn (`hd-37`) cho khớp với cách PyMuPDF 1.24 tách dòng; đoạn được gán nhãn vẫn là đoạn đó.
- Mọi trọng số và ngưỡng được chọn trên bộ phát triển và nửa chẵn của XQuAD-vi. Bộ kiểm tra được chạy lần đầu sau khi
  mã tìm kiếm đã chốt. Sau lần chạy đó có hai thay đổi, cả hai chọn trên nửa chẵn của XQuAD-vi: cách tính “không chắc”
  (đoạn dài hay được coi là chắc quá dễ; số câu báo nhầm “không chắc” của cách chỉ so chữ từ 7 thành 9/45), và danh
  sách từ thường gặp cho phần trả dấu. Mọi con số khác của bộ kiểm tra giữ nguyên qua cả hai lần.
- Đã thử mà không giữ lại vì không khá hơn: để mô hình tự chọn giữa nhiều cách trả dấu; ưu tiên những từ hay đứng đầu
  câu hỏi.

<!-- xquad:start -->
## Đối chiếu trên bộ câu hỏi công khai (XQuAD-vi)

Sinh bởi `python scripts/evaluate_xquad.py --output docs/BENCHMARK.md` ngày 2026-12-27.

578 câu hỏi do người khác viết, trên 120 đoạn văn Wikipedia dài (trung bình 176 từ) gộp thành một tài liệu. Đây là nửa lẻ của bộ dữ liệu, không dùng để chọn trọng số hay ngưỡng.

| Câu hỏi | Cách tìm | Đoạn đúng đứng đầu | Trong 5 kết quả đầu | MRR |
| --- | --- | ---: | ---: | ---: |
| Nguyên văn | Bản trước | 91,2 % | 97,1 % | 0,938 |
| Nguyên văn | Chỉ so chữ | 92,6 % | 99,5 % | 0,955 |
| Nguyên văn | Chữ + nghĩa | 96,0 % | 100,0 % | 0,979 |
| Gõ không dấu | Bản trước | 90,5 % | 96,4 % | 0,930 |
| Gõ không dấu | Chỉ so chữ | 92,4 % | 99,5 % | 0,953 |
| Gõ không dấu | Chữ + nghĩa | 95,2 % | 100,0 % | 0,974 |
| Gõ sai một chữ | Bản trước | 87,9 % | 93,9 % | 0,906 |
| Gõ sai một chữ | Chỉ so chữ | 90,3 % | 98,1 % | 0,935 |
| Gõ sai một chữ | Chữ + nghĩa | 95,5 % | 100,0 % | 0,976 |

Bỏ từng phần khỏi cách “Chữ + nghĩa” để thấy phần đó đáng bao nhiêu (tỉ lệ đoạn đúng đứng đầu):

| | Nguyên văn | Gõ không dấu | Gõ sai một chữ |
| --- | ---: | ---: | ---: |
| Đủ các phần | 96,0 % | 95,2 % | 95,5 % |
| Bỏ trả dấu và sửa chữ | 95,8 % | 75,4 % | 94,8 % |
| Bỏ điểm chữ, chỉ so nghĩa | 94,6 % | 92,4 % | 93,4 % |
| Bỏ cả hai | 94,5 % | 31,1 % | 92,0 % |

Trả dấu cho câu hỏi đã bỏ hết dấu: đúng 97,0 % số chữ khi cả 120 đoạn là một tài liệu, 96,7 % khi mỗi bài chỉ có 5 đoạn là một tài liệu riêng.

Nhận ra câu không có đáp án, khi bỏ đoạn chứa đáp án khỏi tài liệu nhưng giữ các đoạn cùng bài:

| Cách tìm | Có đáp án: ứng dụng chắc | Không có đáp án: ứng dụng nói không chắc |
| --- | ---: | ---: |
| Chỉ so chữ | 96,9 % | 50,9 % |
| Chữ + nghĩa | 98,6 % | 58,3 % |

Tốc độ trên máy đo này (Linux x86_64, 2 nhân, không có card đồ hoạ): đọc một đoạn khoảng 200 ký tự mất 10 ms, mỗi câu hỏi mất thêm 5 ms.

Dữ liệu: XQuAD (Artetxe, Ruder và Yogatama, 2020), giấy phép CC BY-SA 4.0. Mô hình: multilingual-e5-small (Wang và cộng sự, 2024), giấy phép MIT.
<!-- xquad:end -->
