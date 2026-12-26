[![Khánh AI Notebook · Tra cứu PDF · Đặng Gia Khánh](docs/images/portfolio-cover.jpg)](https://giakhanh22102004abcd-cmyk.github.io/#du-an-pdf)

# Khánh AI Notebook · Hỏi tài liệu PDF bằng tiếng Việt

[Portfolio](https://giakhanh22102004abcd-cmyk.github.io/) · [Dự án trên website](https://giakhanh22102004abcd-cmyk.github.io/#du-an-pdf) · [Nhật ký dự án](https://app.notion.com/p/Kh-nh-AI-Notebook-2759a2d4506982cca336811d545effdb) · [CV PDF](https://giakhanh22102004abcd-cmyk.github.io/assets/Dang-Gia-Khanh-CV.pdf)

Gõ `tien an khi di cong tac la bao nhieu`, nhận lại **“Phụ cấp ăn uống: 250.000 đồng cho mỗi ngày công tác.”**, trang 2, mục 6 của sổ tay.

Câu hỏi không có dấu, và sổ tay không có chữ “tiền ăn”. Khánh AI Notebook trả dấu cho câu hỏi, tìm cả theo chữ lẫn theo nghĩa, rồi đưa ra **nguyên văn** kèm số trang để đối chiếu với bản gốc. Mọi thứ chạy ngay trên máy: không gửi tài liệu đi đâu, không cần khoá API, không để mô hình ngôn ngữ viết thay tài liệu.

![Hỏi không dấu, dùng từ khác tài liệu, vẫn ra đúng đoạn](docs/images/03-tim-theo-noi-dung.jpg)

**Đặng Gia Khánh** · Trưởng nhóm · Python, Streamlit, PyMuPDF, BM25, multilingual-e5-small (ONNX)

## Kết quả

**57 câu hỏi như khi nói chuyện trên một tài liệu có thật**, viết và khoá lại trong một commit riêng trước khi sửa phần tìm kiếm:

| Phép đo | Bản 2.0 | Chỉ so chữ | Chữ + nghĩa |
| --- | ---: | ---: | ---: |
| Có đoạn đúng trong 5 kết quả đầu | 24/45 | 42/45 | **45/45** |
| Đoạn đúng đứng ngay đầu | 22/45 | 30/45 | 30/45 |
| Recall@5 | 0,489 | 0,870 | **0,959** |
| MRR | 0,507 | 0,750 | **0,803** |
| Tài liệu không có đáp án, ứng dụng nhận ra | 8/12 | 8/12 | 8/12 |

**578 câu hỏi công khai do người khác viết** (nửa lẻ của XQuAD-vi, 120 đoạn Wikipedia gộp làm một tài liệu), tỉ lệ đoạn đúng đứng ngay đầu:

| Cách gõ | Bản 2.0 | Chỉ so chữ | Chữ + nghĩa |
| --- | ---: | ---: | ---: |
| Nguyên văn | 91,2 % | 92,6 % | **96,0 %** |
| Không dấu | 90,5 % | 92,4 % | **95,2 %** |
| Sai một chữ | 87,9 % | 90,3 % | **95,5 %** |

Hai điều đáng nói sau những con số này:

- **Mô hình đa ngữ gần như không đọc được tiếng Việt không dấu.** Chỉ so nghĩa thì đoạn đúng đứng đầu tụt từ 94,5 % xuống 31,1 %. Trả dấu cho câu hỏi trước khi đưa vào mô hình kéo lại thành 92,4 %.
- **Biết là tài liệu không có câu trả lời vẫn là phần yếu nhất**: 8/12 câu ở trên, khoảng một nửa trên XQuAD-vi. Vì vậy ứng dụng luôn hiện nguyên văn và số trang, và nói rõ khi không chắc.

Cách đo, kết quả từng câu và những câu còn sai nằm trong [docs/BENCHMARK.md](docs/BENCHMARK.md).

## Dùng thử trong năm phút

Cần Python 3.10 trở lên. Trên Windows, mở PowerShell tại thư mục gốc:

```powershell
.\scripts\start.ps1
```

Hoặc tự gõ từng lệnh (Linux và macOS thay `.\.venv\Scripts\python.exe` bằng `.venv/bin/python`):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-semantic.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Mở [ứng dụng trên máy](http://localhost:8501), chọn **Sổ tay nhân viên** của công ty hư cấu rồi thử lần lượt:

| Gõ | Nhận lại |
| --- | --- |
| `mat laptop thi lam gi` | Hai đoạn nói về thiết bị bị mất, trang 3 |
| `hoàn ứng cần những giấy tờ gì` | Đoạn nói về hoá đơn, chứng từ, trang 2 |
| `nghỉ phép` | Cả mục 3, đúng thứ tự như bản gốc |
| `tìm: hoàn ứng` | Các đoạn có từ khoá này, xếp theo độ khớp |
| `công ty có chỗ gửi xe miễn phí không` | “Có thể tài liệu này không nói về…”, kèm những đoạn gần nhất |

Tìm theo nghĩa cần một mô hình nặng 135 MB, tải một lần: bấm **Tải và bật** ở thanh bên, hoặc chạy `python -m ai_notebook.semantic`. Chưa tải thì ứng dụng vẫn trả lời, chỉ so theo chữ (cột giữa của hai bảng trên).

<details>
<summary>Xem thêm giao diện</summary>

![Một mục có khung mã, giữ nguyên bố cục](docs/images/02-xem-mot-muc.jpg)

![Cả một mục quy định, kèm nguồn](docs/images/04-tra-quy-dinh.jpg)

![Nói rõ khi không chắc](docs/images/05-noi-ro-khi-khong-chac.jpg)

</details>

## Cách hoạt động

```mermaid
flowchart TD
    A["PDF có lớp chữ"] --> B["PyMuPDF tách trang thành đoạn văn, tiêu đề, hình, khung mã"]
    B --> C["Dàn ý theo tiêu đề đánh số"]
    B --> D["Chỉ mục BM25 trên các đoạn, kèm tên mục"]
    B --> V["Vectơ của từng đoạn và từng câu<br/>(tuỳ chọn, chạy trên máy)"]
    Q["Câu hỏi"] --> S["Trả dấu, sửa chữ gõ sai<br/>theo từ vựng của tài liệu"]
    S --> F{"Hỏi tên mục hay hỏi nội dung?"}
    F -->|Tên mục| C
    F -->|Nội dung| D
    F -->|Nội dung| V
    D --> M["Trộn hai loại điểm, đo độ chắc"]
    V --> M
    C --> G["Nguyên văn kèm trang và tên mục"]
    M --> G
```

- **Trả dấu và sửa chữ** ([spelling.py](ai_notebook/pdf/spelling.py)): mô hình kênh nhiễu trên cặp từ liền nhau, học từ chính tài liệu đang mở. Câu gõ có dấu thì từ đã biết không bao giờ bị sửa.
- **So theo chữ** ([search.py](ai_notebook/pdf/search.py)): BM25 tự cài đặt, so khớp không dấu nhưng ưu tiên đúng dấu, tính cả chữ chỉ có ở tên mục.
- **So theo nghĩa** ([semantic/](ai_notebook/semantic)): multilingual-e5-small bản 8 bit chạy bằng ONNX Runtime trên bộ xử lý, không cần card đồ hoạ. Vectơ chỉ nằm trong bộ nhớ.
- **Đo độ chắc** ([hybrid.py](ai_notebook/semantic/hybrid.py)): ngưỡng chọn trên nửa chẵn của XQuAD-vi, đo trên nửa lẻ.

Lý do của từng lựa chọn nằm trong [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

### Tốc độ

Đo trên tài liệu 200 trang, 840 đoạn văn, máy 2 nhân không có card đồ hoạ (trung vị của 7 lần):

| Việc | Thời gian |
| --- | ---: |
| Mở và phân tích cả tài liệu | 1,0 giây |
| Một lượt tìm theo chữ, các lần sau | 3,7 ms |
| Đọc cả tài liệu theo nghĩa, một lần, ở luồng nền | 20 giây |
| Một câu hỏi tính cả chữ lẫn nghĩa, các lần sau | 27 ms |

Trong lúc tài liệu còn đang được đọc theo nghĩa, người dùng vẫn hỏi được; câu trả lời khi đó so theo chữ và ứng dụng nói rõ điều này.

## Tự kiểm chứng

1. [Câu hỏi và đáp án đã gán nhãn](scripts/evaluate_questions_kiem_tra.json) so với [kết quả từng câu](docs/BENCHMARK.md). Bộ này được khoá trước khi viết phần tìm theo nghĩa.
2. Chạy lại phép đo. Hai lệnh đầu in kết quả ra màn hình; lệnh thứ hai tải XQuAD-vi từ GitHub và kiểm tra mã SHA-256.

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   .\.venv\Scripts\python.exe scripts/evaluate.py --details
   .\.venv\Scripts\python.exe scripts/evaluate_xquad.py
   .\.venv\Scripts\python.exe scripts/benchmark.py --pages 200 --repeat 7
   .\.venv\Scripts\python.exe -m pytest --cov=ai_notebook
   ```

3. Bộ kiểm thử có 636 ca (635 đạt, 1 bỏ qua vì chưa cài ChromaDB), độ phủ dòng 97 %. Ngoài ra [ui_check.mjs](scripts/ui_check.mjs) mở ứng dụng trên Chrome thật và đo 56 điều ở bề ngang máy tính và điện thoại. CI chạy tất cả với cả phiên bản thư viện thấp nhất lẫn mới nhất, và chấm lại hai bộ câu hỏi với mô hình thật: tìm kém đi thì CI báo đỏ.

`.\scripts\check.ps1` chạy đúng những kiểm tra đó trên máy (thêm `-Ui` để kiểm cả giao diện).

<details>
<summary>Chạy bằng Docker và đổi cấu hình</summary>

```sh
docker build -t khanh-ai-notebook .
docker run --rm -p 127.0.0.1:8501:8501 -v khanh-notebook:/data khanh-ai-notebook
```

Mô hình tìm theo nghĩa được giữ trong ổ đĩa `khanh-notebook`, nên chỉ tải một lần.

Các thiết lập nằm trong [config.py](ai_notebook/config.py) và đổi được bằng biến môi trường. Mỗi tên trong bảng có tiền tố `AI_NOTEBOOK_`, ví dụ `AI_NOTEBOOK_RUNTIME_DIR`.

| Tên sau tiền tố | Công dụng | Mặc định |
| --- | --- | --- |
| `RUNTIME_DIR` | Nơi lưu tệp tải lên và ảnh đã cắt | `runtime/` |
| `SEMANTIC` | Cho dùng tìm theo nghĩa | `true` |
| `MODEL_DIR` | Nơi đặt mô hình | `runtime/models/` |
| `MODEL_URL` | Tải mô hình từ máy chủ nội bộ chứa đúng các tệp đó | Hugging Face |
| `PDF_ZOOM` | Độ phóng khi cắt ảnh (2.0 là 144 dpi) | `2.0` |
| `REFLOW` | Nối các dòng bị ngắt thành đoạn văn | `true` |
| `SHOW_COPY_TEXT` | Hiện bản chữ của cả mục để sao chép | `false` |
| `DEV` | Xem dữ liệu thô của câu trả lời | `false` |

Đổi giới hạn dung lượng tệp thì sửa cả `max_upload_mb` và `server.maxUploadSize` trong [cấu hình Streamlit](.streamlit/config.toml).

</details>

## Giới hạn

- Cần PDF có lớp chữ. Tệp chỉ gồm ảnh quét phải được nhận dạng chữ trước. Dàn ý cần tiêu đề đánh số, ví dụ `III.2. Tên mục`.
- Ứng dụng đưa ra đoạn cần đọc, không tổng hợp nhiều đoạn thành một câu trả lời. Mỗi lần hỏi chỉ tìm trong tài liệu đang chọn.
- Câu hỏi đúng chủ đề nhưng hỏi một chi tiết không có trong tài liệu, như “lương tháng 13 được bao nhiêu”, vẫn có thể nhận một đoạn gần giống.
- Hai bộ câu hỏi tự soạn đều nhỏ, và do chính người làm dự án gán nhãn. Chưa đo trên giáo trình dài, tài liệu nhiều cột hay nhiều bảng.
- Mỗi tệp tối đa 50 MB. Ứng dụng chưa có đăng nhập: ai có đường dẫn của một notebook thì mở được nó trong 24 giờ. Hãy dùng dữ liệu mẫu khi trình diễn.

## Tài liệu kỹ thuật

- [Kiến trúc và quyết định thiết kế](docs/ARCHITECTURE.md)
- [Kết quả đo chi tiết](docs/BENCHMARK.md)
- [Thiết kế giao diện](docs/DESIGN_REFERENCES.md)
- [Lịch sử thay đổi](CHANGELOG.md)

Mô hình: [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (Wang và cộng sự, 2024, giấy phép MIT). Dữ liệu đối chiếu: [XQuAD](https://github.com/google-deepmind/xquad) (Artetxe và cộng sự, 2020, CC BY-SA 4.0).

---

[Đặng Gia Khánh](https://giakhanh22102004abcd-cmyk.github.io/) · [Liên hệ](https://giakhanh22102004abcd-cmyk.github.io/#lien-he) · [GitHub](https://github.com/giakhanh22102004abcd-cmyk)
