# Kết quả đo tốc độ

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
