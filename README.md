# Khánh AI Notebook · Tra cứu PDF theo mục và từ khóa

[Portfolio](https://giakhanh22102004abcd-cmyk.github.io/) · [Dự án trên website](https://giakhanh22102004abcd-cmyk.github.io/#du-an-pdf) · [Nhật ký dự án](https://app.notion.com/p/Kh-nh-AI-Notebook-2759a2d4506982cca336811d545effdb) · [CV PDF](https://giakhanh22102004abcd-cmyk.github.io/assets/Dang-Gia-Khanh-CV.pdf)

**Quy định hoàn ứng nằm ở trang nào trong sổ tay nhân viên?** Khánh AI Notebook mở mục theo tên hoặc xếp hạng các đoạn liên quan bằng BM25. Mỗi kết quả kèm tên tệp, số trang và tên mục để người đọc đối chiếu với PDF gốc.

**Đặng Gia Khánh** · Trưởng nhóm · Python, Streamlit, PyMuPDF, BM25

## Kết quả và phạm vi

Nhóm tự soạn **83 câu hỏi có nhãn** trên các PDF mẫu. Kết quả ngày 07/12/2026 cho thấy cách người dùng đặt câu hỏi ảnh hưởng rõ đến khả năng tìm đúng đoạn.

| Dạng câu hỏi | Số câu | Kết quả |
| --- | ---: | --- |
| Nhớ tên mục | 26 | Mở đúng mục ngay ở vị trí đầu với **25/26** câu |
| Tìm theo nội dung | 27 | Recall@5 đạt **0,660**, MRR đạt 0,796 |
| Hỏi bằng câu tự nhiên | 20 | **12/20** câu có ít nhất một đoạn liên quan trong 5 kết quả đầu |
| Tài liệu không có đáp án | 10 | 6/10 câu được xử lý đúng, 4 câu vẫn trả về đoạn trùng từ |

Recall@5 đo tỉ lệ các đoạn liên quan xuất hiện trong năm kết quả đầu, lấy trung bình theo truy vấn. MRR phản ánh vị trí của kết quả đúng đầu tiên. Với câu hỏi tự nhiên, hệ thống vẫn có thể trả về đoạn khớp từ nhưng không trả lời được câu hỏi. Người dùng cần kiểm tra trang gốc.

### Tốc độ trên một PDF mẫu 200 trang

| Tìm theo nội dung | Trung vị | Khoảng đo |
| --- | ---: | ---: |
| Chưa có bộ nhớ đệm, gồm phân tích PDF, lập chỉ mục và truy vấn | **1.226 ms** | 1.149–1.312 ms |
| Dùng lại chỉ mục của cùng tệp | **4,04 ms** | 3,74–6,63 ms |

[Báo cáo ngày 05/12/2026](docs/BENCHMARK.md) ghi 7 lượt đo cho mỗi thao tác trên Windows 11, Python 3.11.9, PyMuPDF 1.24.0 và Streamlit 1.35.0. Tài liệu sinh tự động có 840 đoạn văn. Tốc độ trên thiết bị khác hoặc PDF có bố cục khác có thể thay đổi.

## Cách kiểm chứng

1. So sánh [câu hỏi và đáp án đã gán nhãn](scripts/evaluate_questions.json) với [kết quả theo từng nhóm câu hỏi](docs/BENCHMARK.md). Xem riêng các câu không có đáp án để đánh giá kết quả khớp sai.
2. Đọc [mã xếp hạng BM25](ai_notebook/pdf/search.py), [chương trình đánh giá](scripts/evaluate.py) và [phép đo tốc độ](scripts/benchmark.py). Sau khi cài đặt, chạy hai lệnh ở mục **Đo lại**.
3. [Nhật ký thay đổi](CHANGELOG.md) ghi **506 kiểm thử đạt, 1 bỏ qua và độ phủ dòng mã 96,6%**. Hai ca về ChromaDB áp dụng cho hai điều kiện cài đặt loại trừ nhau. Độ phủ dòng cho biết phần mã được chạy khi kiểm thử. Chất lượng tìm kiếm được đo riêng bằng bộ câu hỏi ở trên.

| Xem một mục | Tìm theo nội dung |
| --- | --- |
| ![Một mục có khung mã](docs/images/02-xem-mot-muc.jpg) | ![Kết quả tìm theo nội dung](docs/images/03-tim-theo-noi-dung.jpg) |

## Một lượt tra cứu

Chọn **Sổ tay nhân viên** của công ty hư cấu trên màn hình đầu, sau đó thử lần lượt ba cụm từ.

| Nội dung nhập | Kết quả cần quan sát |
| --- | --- |
| `nghỉ phép` | Mở mục 3 “Nghỉ phép năm” và đối chiếu trang 1 |
| `hoàn ứng` | Mở mục 6 “Công tác phí và hoàn ứng chi phí” ở trang 2 |
| `tìm: hoàn ứng` | Đọc các đoạn được xếp hạng và kiểm tra từ khóa tô sáng |

Có thể thêm nhiều PDF và chuyển tệp ở thanh bên. Mỗi lượt tra cứu áp dụng cho **tài liệu đang chọn**. Hệ thống trích nguyên văn từ PDF và không gọi mô hình ngôn ngữ để viết lại câu trả lời.

## Kiến trúc

```mermaid
flowchart TD
    A["PDF có lớp chữ"] --> B["PyMuPDF phân tích trang và các khối nội dung"]
    B --> C["Dàn ý theo tiêu đề đánh số"]
    B --> D["Chỉ mục BM25 trên các đoạn văn"]
    E["Câu hỏi"] --> F{"Cách tra cứu"}
    F -->|Theo mục| C
    F -->|Theo nội dung| D
    C --> G["Đoạn gốc kèm trang và tên mục"]
    D --> G
```

Ứng dụng lưu kết quả phân tích trong tiến trình theo đường dẫn, thời điểm sửa và kích thước tệp. Cách này giảm thời gian tra cứu lặp lại trong cùng phiên máy chủ. Các máy chủ khác không dùng chung bộ nhớ đệm.

## Cài đặt và chạy thử

Dùng Python 3.10 trở lên. Mở PowerShell tại thư mục gốc. Có thể chạy `.\scripts\start.ps1` hoặc tạo môi trường bằng các lệnh sau.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Trên Linux và macOS, thay `.\.venv\Scripts\python.exe` bằng `.venv/bin/python`. Mở [ứng dụng cục bộ](http://localhost:8501), chọn sổ tay mẫu hoặc bài giảng tìm kiếm nhị phân.

<details>
<summary>Chạy bằng Docker và tùy chỉnh cấu hình</summary>

```sh
docker build -t khanh-ai-notebook .
docker run --rm -p 127.0.0.1:8501:8501 khanh-ai-notebook
```

Ứng dụng đọc các thiết lập trong [config.py](ai_notebook/config.py). Có thể thay đổi bằng biến môi trường.

| Biến môi trường | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `AI_NOTEBOOK_RUNTIME_DIR` | `runtime/` trong dự án | Nơi lưu tệp tải lên và ảnh đã cắt |
| `AI_NOTEBOOK_PDF_ZOOM` | `2.0` | Độ phóng khi cắt ảnh (2.0 = 144 dpi) |
| `AI_NOTEBOOK_REFLOW` | `true` | Nối các dòng bị ngắt mềm thành đoạn văn |
| `AI_NOTEBOOK_SHOW_COPY_TEXT` | `false` | Hiện khung văn bản trích xuất của cả mục |
| `AI_NOTEBOOK_DEV` | `false` | Chế độ phát triển có thêm nút xem dữ liệu thô của câu trả lời |

Nếu thay đổi giới hạn tải tệp, cập nhật cả `max_upload_mb` và `server.maxUploadSize` trong [cấu hình Streamlit](.streamlit/config.toml).

</details>

### Đo lại

Dùng cùng môi trường ở bước cài đặt để chạy phép đo tốc độ, đánh giá chất lượng tìm kiếm và kiểm thử mã.

```powershell
.\.venv\Scripts\python.exe scripts/benchmark.py --pages 200 --repeat 7
.\.venv\Scripts\python.exe scripts/evaluate.py
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest --cov=ai_notebook --cov-report=term-missing
```

Hai lệnh đầu in kết quả ra màn hình. Ghi lại cấu hình máy và phiên bản thư viện nếu muốn so sánh với [báo cáo gốc](docs/BENCHMARK.md). Dùng `.\scripts\check.ps1` để kiểm tra thêm định dạng và quy tắc mã.

## Giới hạn

- Cần PDF có lớp văn bản. Tệp chỉ chứa ảnh quét cần được nhận dạng chữ trước. Dàn ý yêu cầu tiêu đề đánh số, ví dụ `III.2. Tên mục`.
- BM25 phụ thuộc vào từ khóa. Cụm “hàm tự gọi lại chính nó” có thể bị bỏ sót khi người đọc chỉ nhập “đệ quy”. Kho ChromaDB tùy chọn chưa kết nối với giao diện.
- Nhận diện khung mã và ghi chú dựa trên quy tắc về phông chữ, màu nền và bố cục. Cần thử thêm tài liệu thực tế nhiều cột.
- Mỗi tệp tối đa 50 MB theo cấu hình mặc định. Ứng dụng chưa có đăng nhập. Người có đường dẫn phiên có thể mở lại tài liệu trong 24 giờ. Dùng dữ liệu mẫu khi trình diễn.

## Tài liệu kỹ thuật

- [Kiến trúc và quyết định thiết kế](docs/ARCHITECTURE.md)
- [Kết quả đo chi tiết](docs/BENCHMARK.md)
- [Cấu hình kiểm thử và độ phủ](pyproject.toml)
- [Thiết kế giao diện](docs/DESIGN_REFERENCES.md)
- [Cấu trúc thư mục và quy trình CI trong bản trước](https://github.com/giakhanh22102004abcd-cmyk/aio-main-/blob/19892d57ececb566a8671412f6ca800921bee2a5/README.md#cấu-trúc-dự-án)

---

[Đặng Gia Khánh](https://giakhanh22102004abcd-cmyk.github.io/) · [Liên hệ](https://giakhanh22102004abcd-cmyk.github.io/#lien-he) · [GitHub](https://github.com/giakhanh22102004abcd-cmyk)
