[![Khánh AI Notebook · Tra cứu PDF · Đặng Gia Khánh](docs/images/portfolio-cover.jpg)](https://giakhanh22102004abcd-cmyk.github.io/#du-an-pdf)

# Khánh AI Notebook · Tra cứu PDF theo mục và từ khóa

[Portfolio](https://giakhanh22102004abcd-cmyk.github.io/) · [Dự án trên website](https://giakhanh22102004abcd-cmyk.github.io/#du-an-pdf) · [Nhật ký dự án](https://app.notion.com/p/Kh-nh-AI-Notebook-2759a2d4506982cca336811d545effdb) · [CV PDF](https://giakhanh22102004abcd-cmyk.github.io/assets/Dang-Gia-Khanh-CV.pdf)

**Quy định hoàn ứng nằm ở trang nào trong sổ tay nhân viên?** Khánh AI Notebook mở mục theo tên hoặc xếp hạng các đoạn liên quan bằng BM25. Mỗi kết quả kèm tên tệp, số trang và tên mục để người đọc đối chiếu với PDF gốc.

**Đặng Gia Khánh** · Trưởng nhóm · Python, Streamlit, PyMuPDF, BM25

## Kết quả và phạm vi

Ngày 07/12/2026, nhóm đánh giá 83 câu hỏi tự gán nhãn trên các PDF mẫu. Bảng dưới đây tách kết quả theo cách người đọc đặt câu hỏi.

| Truy vấn | Phép đo | Kết quả |
| --- | --- | ---: |
| Theo tên mục | Đúng ở vị trí đầu | **25/26** |
| Theo nội dung | Recall@5 | 0,660 |
| Theo nội dung | MRR | 0,796 |
| Câu tự nhiên | Có đoạn đúng ở top 5 | 12/20 |
| Không có đáp án | Xử lý đúng | 6/10 |

Nhóm dùng cùng 27 câu hỏi theo nội dung để tính Recall@5 và MRR. Recall@5 đo tỉ lệ các đoạn liên quan trong tài liệu xuất hiện ở năm kết quả đầu, lấy trung bình theo truy vấn. MRR là trung bình nghịch đảo thứ hạng của kết quả đúng đầu tiên.

Ở 4 trong 10 câu không có đáp án, ứng dụng vẫn trả về đoạn trùng từ. Người đọc cần kiểm tra lại trang gốc.

### Tốc độ trên một PDF mẫu 200 trang

| Lượt tra cứu | Trung vị | Khoảng đo |
| --- | ---: | ---: |
| Lần đầu | 1.226 ms | 1.149–1.312 ms |
| Dùng lại chỉ mục | **4,04 ms** | 3,74–6,63 ms |

Lần đầu bao gồm cả phân tích PDF, lập chỉ mục và truy vấn. Những lần sau dùng lại chỉ mục của cùng tệp.

[Báo cáo ngày 05/12/2026](docs/BENCHMARK.md) ghi 7 lượt đo cho mỗi thao tác trên Windows 11, Python 3.11.9, PyMuPDF 1.24.0 và Streamlit 1.35.0. Tài liệu sinh tự động có 840 đoạn văn. Tốc độ trên thiết bị khác hoặc PDF có bố cục khác có thể thay đổi.

## Cách kiểm chứng

**Một truy vấn trả sai kết quả.** Với câu “bao lâu thì được thanh toán hoàn ứng”, tài liệu có một đoạn trả lời đúng. Hệ thống trả về một đoạn khác, nên cả Recall@5 và thứ hạng nghịch đảo của câu này đều bằng 0. Mở [ca hoi-15](docs/BENCHMARK.md#L108), xem [cách BM25 xếp hạng đoạn](ai_notebook/pdf/search.py#L184-L260) và [cách tính hai chỉ số](scripts/evaluate.py#L283-L309).

Trong 20 câu hỏi tự nhiên, **12/20** đo số câu có ít nhất một đoạn đúng trong năm kết quả đầu. **Recall@5 là 0,562** vì một câu có thể cần nhiều đoạn và hệ thống chỉ tìm được một phần. Hai chỉ số này dùng nhóm câu hỏi khác với 27 truy vấn theo từ khóa.

1. So sánh [câu hỏi và đáp án đã gán nhãn](scripts/evaluate_questions.json) với [kết quả theo từng nhóm câu hỏi](docs/BENCHMARK.md). Xem riêng các câu không có đáp án để đánh giá kết quả khớp sai.
2. Đọc [mã xếp hạng BM25](ai_notebook/pdf/search.py), [chương trình đánh giá](scripts/evaluate.py) và [phép đo tốc độ](scripts/benchmark.py). Sau khi cài đặt, chạy hai lệnh ở mục **Đo lại**.
3. [Nhật ký thay đổi](CHANGELOG.md) ghi **506 kiểm thử đạt, 1 bỏ qua và độ phủ dòng mã 96,6%**. Hai ca về ChromaDB áp dụng cho hai điều kiện cài đặt loại trừ nhau. Độ phủ dòng cho biết phần mã được chạy khi kiểm thử. Chất lượng tìm kiếm được đo riêng bằng bộ câu hỏi ở trên.

<details>
<summary>Xem giao diện tra cứu theo mục và theo nội dung</summary>

![Một mục có khung mã](docs/images/02-xem-mot-muc.jpg)

![Kết quả tìm theo nội dung](docs/images/03-tim-theo-noi-dung.jpg)

</details>

## Một lượt tra cứu

Chọn **Sổ tay nhân viên** của công ty hư cấu trên màn hình đầu, sau đó thử lần lượt ba cụm từ.

| Nội dung nhập | Kết quả cần đối chiếu |
| --- | --- |
| `nghỉ phép` | Mục 3, trang 1 |
| `hoàn ứng` | Mục 6, trang 2 |
| `tìm: hoàn ứng` | Các đoạn được xếp hạng |

Hai lượt đầu mở mục “Nghỉ phép năm” và “Công tác phí và hoàn ứng chi phí”. Lượt cuối tô sáng từ khóa trong các đoạn liên quan.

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

Mỗi tên biến trong bảng có tiền tố `AI_NOTEBOOK_`. Ví dụ, biến đặt thư mục lưu dữ liệu là `AI_NOTEBOOK_RUNTIME_DIR`.

| Tên sau tiền tố | Công dụng | Mặc định |
| --- | --- | --- |
| `RUNTIME_DIR` | Lưu tệp và ảnh | `runtime/` |
| `PDF_ZOOM` | Phóng ảnh | `2.0` |
| `REFLOW` | Nối dòng | `true` |
| `SHOW_COPY_TEXT` | Hiện bản chữ | `false` |
| `DEV` | Xem dữ liệu thô | `false` |

Ứng dụng lưu tệp tải lên và ảnh đã cắt trong thư mục dự án. Mức phóng ảnh mặc định tương ứng 144 dpi. Bật `AI_NOTEBOOK_SHOW_COPY_TEXT` để sao chép văn bản của cả mục. Chế độ phát triển cho phép xem dữ liệu thô của câu trả lời.

Nếu thay đổi giới hạn tải tệp, cập nhật cả `max_upload_mb` và `server.maxUploadSize` trong [cấu hình Streamlit](.streamlit/config.toml).

</details>

### Đo lại

Dừng Streamlit bằng Ctrl+C hoặc mở cửa sổ dòng lệnh khác ở thư mục gốc. Trên Linux và macOS, thay `.\.venv\Scripts\python.exe` bằng `.venv/bin/python`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts/benchmark.py --pages 200 --repeat 7
.\.venv\Scripts\python.exe scripts/evaluate.py
.\.venv\Scripts\python.exe -m pytest --cov=ai_notebook --cov-report=term-missing
```

Cài thư viện phát triển trước vì chương trình đánh giá dùng pytest để dựng tài liệu mẫu. Hai lệnh chạy tập lệnh Python in kết quả ra màn hình. Ghi lại cấu hình máy và phiên bản thư viện nếu muốn so sánh với [báo cáo gốc](docs/BENCHMARK.md). Dùng `.\scripts\check.ps1` để kiểm tra thêm định dạng và quy tắc mã.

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
