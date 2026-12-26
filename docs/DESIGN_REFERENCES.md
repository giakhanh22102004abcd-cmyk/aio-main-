# Tài liệu tham khảo thiết kế

Giao diện của Khánh AI Notebook không được vẽ theo cảm tính. Mỗi lựa chọn dưới
đây đi kèm nguồn đã tham khảo và **chỗ nó được áp dụng trong mã**, để người đọc
kiểm tra lại được.

Các đường dẫn được kiểm tra lần cuối ngày 2026-12-04. Giao diện được làm lại
ngày 2026-12-07 (nền trắng – màu nhấn xanh mực, ô tải tệp tiếng Việt, nút sang
mục trước/tiếp), và thêm thẻ trả lời ngày 2026-12-26; các bảng dưới đây đã cập
nhật theo bản đó.

1. [Nguyên tắc dùng được (usability)](#1-nguyên-tắc-dùng-được-usability)
2. [Màn hình trống](#2-màn-hình-trống)
3. [Khả năng tiếp cận (WCAG 2.2)](#3-khả-năng-tiếp-cận-wcag-22)
4. [Chữ và độ dài dòng](#4-chữ-và-độ-dài-dòng)
5. [Giải thích kết quả và sự tin cậy](#5-giải-thích-kết-quả-và-sự-tin-cậy)
6. [Bố cục của ứng dụng sổ tay tài liệu](#6-bố-cục-của-ứng-dụng-sổ-tay-tài-liệu)
7. [Streamlit](#7-streamlit)
8. [Bộ hướng dẫn thiết kế giao diện](#8-bộ-hướng-dẫn-thiết-kế-giao-diện)
9. [Bảng tóm tắt](#9-bảng-tóm-tắt)

## 1. Nguyên tắc dùng được (usability)

**Nguồn:** Jakob Nielsen, *10 Usability Heuristics for User Interface Design*,
Nielsen Norman Group —
<https://www.nngroup.com/articles/ten-usability-heuristics/>

| Nguyên tắc | Áp dụng trong ứng dụng | Nơi cài đặt |
| --- | --- | --- |
| 1. Cho thấy trạng thái hệ thống | Dòng thông tin trên mỗi câu trả lời (tệp, trang, số khối) và dòng *Nguồn* (tệp, trang, mục) ở cuối; tên tài liệu và số trang/mục ở đầu trang; thông báo ngay sau khi thêm tệp; vòng chờ "Đang đọc tài liệu…"; mục đang đọc được tô nền trong dàn ý | `ui/components.py` (`meta_html`, `doc_header_html`, `citation_html`), `ui/uploads.py`, `ui/reader.py`, `ui/sidebar.py` |
| 2. Nói ngôn ngữ của người dùng | Mọi nhãn bằng tiếng Việt, dùng từ của tài liệu: *mục*, *trang*, *hình*, *mục lục*. Ô tải tệp của Streamlit chỉ có chữ tiếng Anh nên chữ được thay ngay trong trang (không che bằng CSS, để trình đọc màn hình cũng đọc tiếng Việt): "Kéo thả tệp PDF vào đây", "Tối đa 50 MB mỗi tệp", "Chọn tệp", "Chỉ nhận tệp PDF.", "Nhấn Enter để tìm" | mọi tệp trong `ui/`; chữ thay cho Streamlit ở `ui/i18n.py` + `ui/i18n.js` |
| 3. Người dùng nắm quyền điều khiển | "Đã xem gần đây" để quay lại câu hỏi trước; nút "Mục trước" / "Mục tiếp" cuối mỗi mục; xoá notebook có bước xác nhận và nút "Giữ lại" | `ui/sidebar.py`, `ui/reader.py` (`_pager`) |
| 4. Nhất quán | Một bảng màu, một thang cỡ chữ, một kiểu nút cho cả ứng dụng | `ui/theme.py`, `ui/styles.css` |
| 5. Ngăn lỗi trước khi xảy ra | Tệp được thêm ngay khi thả, không có bước "bấm thêm" dễ quên; ô tải tệp chỉ nhận PDF; tệp được kiểm tra chữ ký, kích thước trước khi lưu; một tệp hỏng được báo đúng tên và không chặn các tệp còn lại | `ui/uploads.py`, `services/storage.py` |
| 6. Nhận ra thay vì phải nhớ | Gợi ý câu hỏi và dàn ý lấy từ chính tài liệu — người dùng bấm chứ không phải nhớ tên mục | `ui/reader.py` (`_start_panel`), `ui/sidebar.py` |
| 7. Linh hoạt cho người thạo | Nhấn Enter để gửi; tiền tố `tìm:` để ép tìm theo nội dung; hỏi tắt `mục 4`, `Hình 2` | `ui/reader.py`, `services/query.py` |
| 8. Tối giản | Việc ít dùng (đổi tên notebook, xoá notebook) gom vào khung "Thiết lập" đóng sẵn; nút xem dữ liệu thô chỉ có khi bật `AI_NOTEBOOK_DEV`; vùng chính chỉ có ô tìm và nội dung | `ui/sidebar.py` |
| 9. Giúp nhận ra và sửa lỗi | Không có mục khớp → nói rõ, kèm các đoạn có nội dung khớp hoặc các mục gần giống để bấm; PDF chỉ gồm ảnh quét → hướng dẫn chạy OCR | `services/query.py` |
| 10. Trợ giúp | Ba bước ở màn hình chào; bảng "Các cách hỏi" (gõ gì → được gì) ngay dưới ô tìm trước câu hỏi đầu tiên; chữ gợi ý trong ô | `ui/reader.py` (`TIPS`) |

## 2. Màn hình trống

**Nguồn:** Nielsen Norman Group, *Designing Empty States in Complex
Applications: 3 Guidelines* —
<https://www.nngroup.com/articles/empty-state-interface-design>

Bài viết nêu ba việc một màn hình trống nên làm: cho biết trạng thái, giúp người
dùng học cách dùng, và đưa lối tắt tới việc chính.

**Áp dụng** (`ui/reader.py`, hàm `_empty_state`): khi chưa có tài liệu, vùng
chính không để trắng mà hiện

- một câu nói rõ ứng dụng làm gì;
- ô thả tệp PDF ngay giữa trang — việc đầu tiên cần làm nằm ở chỗ dễ thấy nhất,
  không phải tìm trong thanh bên;
- hai nút tài liệu mẫu, **"Sổ tay nhân viên (công ty hư cấu)"** đứng trước
  **"Bài giảng tìm kiếm nhị phân"** — lối tắt để thấy kết quả ngay mà không cần
  có sẵn PDF, với tình huống dùng chính là tra quy định trong doanh nghiệp;
- khối **"Dùng để làm gì"**: bài toán, đầu vào, đầu ra, dùng vào việc gì — người
  mới mở trang biết ngay ứng dụng giải quyết việc gì và nhận lại cái gì;
- ba bước đánh số (tải lên → hỏi → đọc).

Thanh bên cũng không trống: nó ghi "Tài liệu bạn tải lên sẽ hiện ở đây. Mỗi
notebook chứa được nhiều tệp PDF." Khi đã có tài liệu, ô tải tệp chuyển sang
thanh bên (mỗi lượt vẽ chỉ có một ô tải tệp).

![Màn hình chào](images/01-man-hinh-chao.jpg)

## 3. Khả năng tiếp cận (WCAG 2.2)

**Nguồn:** W3C, *Understanding WCAG 2.2*.

| Tiêu chí | Yêu cầu | Áp dụng |
| --- | --- | --- |
| [1.4.3 Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) — AA | Chữ thường đạt tương phản ít nhất 4,5:1 | Mọi cặp chữ/nền trong bảng màu đều đạt; xem bảng dưới. `tests/test_ui_units.py` tính lại tỉ lệ cho từng cặp ở mỗi lần chạy kiểm thử |
| [1.4.12 Text Spacing](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing) — AA | Nội dung không bị mất khi người dùng tăng giãn dòng, giãn chữ | Các khối chữ không có chiều cao cố định; thân bài đã giãn dòng 1,7 |
| [1.4.11 Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html) — AA | Viền của thành phần cần nhận ra (ô nhập) đạt ít nhất 3:1 | Viền ô nhập và vùng thả tệp dùng màu `control` `#7D879A`: 3,62:1 trên nền trắng, 3,34:1 trên nền thanh bên; có kiểm thử |
| [2.5.8 Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) — AA | Vùng bấm ít nhất 24 × 24 px | Nút chính và ô nhập cao 44 px, nút gợi ý 40 px, dòng dàn ý và lịch sử ở thanh bên 36 px; trên màn hình cảm ứng (`@media (pointer: coarse)`) mọi nút cao ít nhất 44 px, theo khuyến nghị 2.5.5 (AAA). `scripts/ui_check.mjs` đo lại trên Chrome giả lập điện thoại (`ui/styles.css`) |
| 1.1.1 Non-text Content — A | Nội dung không phải chữ cần có bản thay thế | Mỗi ảnh khung mã/khung ghi chú kèm bản văn bản trong phần mở rộng ngay bên dưới (`ui/components.py`, `_render_image`) |
| 1.4.1 Use of Color — A | Không truyền tin chỉ bằng màu | Từ khớp trong kết quả tìm kiếm vừa có nền vàng dạ quang, vừa **đậm** (`.nb-hit mark`); mục đang đọc trong dàn ý vừa có nền, vừa đổi màu chữ |
| 2.4.7 Focus Visible — AA | Thấy rõ phần tử đang được chọn bằng bàn phím | Viền focus 3 px màu nhấn cho nút, ô nhập, lựa chọn |
| 2.3.3 Animation from Interactions — AAA | Tắt được chuyển động | `@media (prefers-reduced-motion: reduce)` rút mọi hiệu ứng về gần 0 |

Tỉ lệ tương phản thực tế của bảng màu (`ui/theme.py`, `PALETTE`):

| Chữ | Nền | Tỉ lệ |
| --- | --- | ---: |
| Chữ chính `#18202E` | Nền trang `#FFFFFF` | 16,34 : 1 |
| Chữ chính `#18202E` | Nền thanh bên, thẻ `#F4F6F9` | 15,10 : 1 |
| Chữ chính `#18202E` | Dòng đang rê chuột `#E8ECF2` | 13,78 : 1 |
| Chữ chính `#18202E` | Dòng đang chọn `#E9EEFB` | 14,08 : 1 |
| Chữ chính `#18202E` | Bút dạ quang `#FFE27A` | 12,77 : 1 |
| Chữ phụ `#566173` | Nền trang `#FFFFFF` | 6,26 : 1 |
| Chữ phụ `#566173` | Nền thanh bên, thẻ `#F4F6F9` | 5,78 : 1 |
| Chữ phụ `#566173` | Dòng đang chọn `#E9EEFB` | 5,39 : 1 |
| Màu nhấn `#2549B8` | Nền trang `#FFFFFF` | 7,71 : 1 |
| Màu nhấn `#2549B8` | Nền thanh bên, thẻ `#F4F6F9` | 7,12 : 1 |
| Màu nhấn `#2549B8` | Dòng đang chọn `#E9EEFB` | 6,64 : 1 |
| Chữ trắng `#FFFFFF` | Màu nhấn `#2549B8` | 7,71 : 1 |
| Chữ trắng `#FFFFFF` | Nút "Xoá hết" `#B42318` | 6,57 : 1 |

Đây là tự đánh giá theo từng tiêu chí, chưa phải một đợt kiểm định WCAG đầy đủ;
ứng dụng chưa được thử với trình đọc màn hình.

## 4. Chữ và độ dài dòng

**Nguồn:**

- Baymard Institute, *Readability: The Optimal Line Length* —
  <https://baymard.com/blog/line-length-readability> (khuyến nghị 50–75 ký tự
  mỗi dòng).
- Material Design 3, *Typography – type scale* —
  <https://m3.material.io/styles/typography/type-scale-tokens> (thang cỡ chữ
  theo vai trò: tiêu đề, thân bài, nhãn).

**Áp dụng** (`ui/styles.css`):

- Thân bài rộng tối đa `68ch`, câu dẫn `60ch` — trong khoảng 50–75 ký tự. Vùng
  đọc rộng `48rem`, vừa đủ cho ảnh khung mã mà không kéo dài dòng chữ.
- Một thang cỡ chữ ít bậc, mỗi bậc một vai trò:

  | Vai trò | Cỡ | Giãn dòng |
  | --- | ---: | ---: |
  | Tên ứng dụng ở màn hình chào | 2,25rem | 1,2 |
  | Tên tài liệu | 1,875rem | 1,2 |
  | Tiêu đề mục | 1,5rem | 1,3 |
  | Tiêu đề con | 1,125rem | 1,4 |
  | Thân bài | 1,0625rem | 1,7 |
  | Nhãn nhóm ("Gợi ý từ tài liệu này"), nút | 0,9375rem | 1,5 |
  | Chú thích, dòng nguồn | 0,875rem | 1,5 |

  Nhãn nhóm viết thường, đậm vừa — không dùng chữ in hoa nhỏ giãn rộng, vốn khó
  đọc với tiếng Việt có dấu.
- Nền trắng tinh, trùng nền của ảnh cắt từ PDF: hình và khung mã hoà vào trang
  thay vì nổi thành từng ô. Thanh bên và thẻ kết quả dùng xám xanh rất nhạt để
  tách vùng mà không cần thêm viền đậm.

![Một mục có khung mã](images/02-xem-mot-muc.jpg)

## 5. Giải thích kết quả và sự tin cậy

**Nguồn:**

- Google PAIR, *People + AI Guidebook*, chương *Explainability + Trust* —
  <https://pair.withgoogle.com/chapter/explainability-trust/>
- Microsoft, *Guidelines for Human-AI Interaction* (18 hướng dẫn) —
  <https://www.microsoft.com/en-us/haxtoolkit/ai-guidelines/>

Ứng dụng không để mô hình ngôn ngữ viết câu trả lời, nhưng vẫn là hệ thống **tự
suy đoán**: nó đoán đâu là tiêu đề, mục kết thúc ở đâu, người dùng định gõ chữ gì,
đoạn nào trả lời câu hỏi. Các hướng dẫn trên vì thế vẫn đúng chỗ.

| Hướng dẫn | Áp dụng |
| --- | --- |
| HAX 1 — nói rõ hệ thống làm được gì | Màn hình chào nêu các kiểu câu hỏi được hỗ trợ (tên mục, "Mục lục", "Hình N", từ khoá, hỏi như khi nói chuyện) và dòng "Chưa làm được"; chữ gợi ý trong ô hỏi nhắc hai kiểu chính |
| HAX 2 — nói rõ hệ thống làm tốt đến đâu | README có mục "Giới hạn"; PDF chỉ gồm ảnh quét được báo ngay khi mở; chưa có mô hình tìm theo nghĩa thì câu trả lời nhắc rằng ứng dụng đang so theo chữ |
| HAX 9 — sửa sai dễ dàng | Câu hỏi không khớp → các mục gần giống thành nút bấm; mỗi nhóm kết quả tìm kiếm có nút "Đọc mục …" |
| HAX 10 — thu hẹp phạm vi khi không chắc | Không có mục nào khớp thì **không** đoán bừa một mục: ứng dụng liệt kê các đoạn khớp. Đoạn gần nhất vẫn quá xa câu hỏi thì bỏ thẻ trả lời, và nói "Có thể tài liệu này không nói về…" |
| HAX 11 — cho biết vì sao có kết quả này | Từ khớp được tô sáng trong từng trích đoạn; dòng "Đã tìm: …" cho thấy câu gõ được hiểu thành gì; nhãn "Mục", "Tìm theo chữ", "Tìm theo nghĩa" cho biết kết quả đến từ đường nào |
| PAIR — giúp người dùng đặt niềm tin đúng mức | Mọi câu trả lời là nguyên văn và ghi số trang, nên đối chiếu được với bản gốc; ảnh được cắt thẳng từ PDF |

![Thẻ trả lời cho một câu hỏi gõ không dấu](images/03-tim-theo-noi-dung.jpg)

![Nói rõ khi không chắc](images/05-noi-ro-khi-khong-chac.jpg)

## 6. Bố cục của ứng dụng sổ tay tài liệu

**Nguồn:** Google, *NotebookLM gets a new look, audio interactivity and a
premium version* (13/12/2024) —
<https://blog.google/technology/google-labs/notebooklm-new-features-december-2024/>

NotebookLM chia màn hình thành ba bảng: *Sources* (nguồn), *Chat* (hỏi đáp có
trích dẫn) và *Studio* (tạo sản phẩm mới từ nguồn).

**Áp dụng:** giữ nguyên tắc "nguồn bên trái — nội dung ở giữa". Thanh bên chứa
mọi thứ dùng để *chọn cái sẽ đọc* (tệp, dàn ý, lịch sử); vùng chính chỉ để đọc.
Bảng *Studio* không có tương ứng vì ứng dụng không sinh nội dung mới.

**Chỗ cố ý làm khác:** vùng chính là trang đọc, không phải khung hội thoại. Lý
do ở mục 7.

## 7. Streamlit

**Nguồn:**

- *Theming* — <https://docs.streamlit.io/develop/concepts/configuration/theming>
- *config.toml* —
  <https://docs.streamlit.io/develop/api-reference/configuration/config.toml>
- *Best practices for building Streamlit apps* —
  <https://docs.streamlit.io/develop/concepts/design/best-practices>
- *Chat elements* — <https://docs.streamlit.io/develop/api-reference/chat>
- *Build a basic LLM chat app* —
  <https://docs.streamlit.io/develop/tutorials/chat-and-llm-apps/build-conversational-apps>

**Áp dụng:**

- **Chủ đề qua cấu hình trước, CSS sau.** Bốn màu nền tảng khai báo trong
  `.streamlit/config.toml` để mọi thành phần gốc của Streamlit (nút, ô nhập,
  thanh bên) tự theo. CSS riêng chỉ lo phần chủ đề không với tới: kiểu chữ của
  nội dung đọc, các thẻ kết quả, hàng nút gợi ý và nhãn tiếng Việt của ô tải tệp.
- **Thiết lập chính thức thay cho mẹo CSS.** Thanh công cụ thu gọn bằng
  `client.toolbarMode = "minimal"`; giới hạn tệp bằng `server.maxUploadSize`;
  tắt gửi số liệu sử dụng bằng `browser.gatherUsageStats = false`.
- **Bộ nhớ đệm và trạng thái phiên** dùng đúng công cụ của Streamlit
  (`st.cache_data` trong `ui/data.py`, `st.session_state` bọc trong
  `ui/state.py`).

**Chỗ cố ý làm khác, và lý do:**

- *Dùng HTML riêng cho nội dung đọc.* Tài liệu của Streamlit khuyên ưu tiên lệnh
  gốc hơn HTML/CSS tự viết. Ở đây nội dung PDF được vẽ bằng HTML riêng vì cần
  kiểm soát độ dài dòng, giãn dòng và phân cấp tiêu đề cho việc đọc lâu — những
  thứ `st.markdown` thuần không chỉnh được. Đổi lại, mọi chuỗi đều đi qua
  `html.escape`, phần dựng HTML là hàm thuần có kiểm thử, và phần lớn quy tắc CSS
  bám vào lớp do ứng dụng tự đặt (`nb-*`). Phần chỉnh thành phần gốc của
  Streamlit dùng vài `data-testid` cùng các lớp `.stApp`, `.stButton`,
  `.block-container` và thuộc tính `kind` của nút — những tên ổn định từ bản
  1.35 tới nay nhưng vẫn có thể đổi khi nâng cấp Streamlit, nên được gom lại và
  ghi chú ở đầu `ui/styles.css`. Để định kiểu riêng một khối của Streamlit
  (hàng nút gợi ý, hàng nút mục trước/tiếp), mã đặt ngay trước khối đó một phần
  tử rỗng `nb-marker-*` và CSS chọn khối bằng `:has()`; bộ chọn này cần trình
  duyệt từ năm 2023 trở đi (Chrome 105, Safari 15.4, Firefox 121). Trên trình
  duyệt cũ hơn các khối đó vẫn dùng được, chỉ mất phần trình bày riêng.
- *Không dùng `st.chat_message` / `st.chat_input`.* Các thành phần chat hợp với
  câu trả lời ngắn nối tiếp nhau. Câu trả lời ở đây là cả một mục tài liệu:
  khung chat sẽ cuộn người đọc xuống *cuối* mục, và các mục dài chồng lên nhau
  rất nhanh. Vì vậy mỗi câu trả lời thay câu trước và mở từ đầu trang; lịch sử
  nằm ở thanh bên.

## 8. Bộ hướng dẫn thiết kế giao diện

**Nguồn:**

- *Impeccable* (giấy phép Apache 2.0) — <https://github.com/pbakaus/impeccable>
- *Taste Skill* (giấy phép MIT) — <https://github.com/Leonxlnx/taste-skill>

Hai bộ hướng dẫn này dành cho việc dựng giao diện với trợ lý lập trình AI. Bản
làm lại ngày 2026-12-07 lấy từ đó các nguyên tắc chung chứ không chép mã hay
mẫu giao diện nào:

| Nguyên tắc | Áp dụng |
| --- | --- |
| Một màu nhấn, dùng có chủ đích | Chỉ màu xanh mực cho thao tác chính và vùng đang chọn; vàng dạ quang chỉ cho từ khớp |
| Không trang trí thừa | Không gradient, không bóng đổ lớn, không thẻ lồng thẻ; ghi chú dùng viền đủ bốn phía và biểu tượng "i" thay cho thanh màu một bên |
| Phân cấp bằng cỡ chữ và khoảng trắng | Tiêu đề, nhãn nhóm và thân bài khác nhau rõ về cỡ; các nhóm cách nhau bằng khoảng trắng thay vì khung |
| Trạng thái đủ và rõ | Rê chuột, đang chọn, đang bấm (nút lún 1 px), focus bàn phím, vô hiệu |
| Chuyển động ngắn và có lý do | 150 ms cho đổi màu; tắt hẳn khi hệ điều hành bật "giảm chuyển động" |
| Chăm cả những chỗ nhỏ của trình duyệt | Màu vùng bôi đen, con trỏ nhập, thanh cuộn mảnh theo cùng bảng màu |
| Dùng được trên màn hình hẹp | Dưới 640 px: tiêu đề nhỏ lại, các bước và bảng gợi ý thành một cột, bỏ cột trống khi các nút xếp chồng |

## 9. Bảng tóm tắt

| Nguồn | Dùng để quyết định |
| --- | --- |
| NN/g — 10 heuristics | Trạng thái, gợi ý, xác nhận, thông báo lỗi |
| NN/g — Empty states | Màn hình chào ba bước + tài liệu mẫu |
| WCAG 2.2 | Bảng màu, viền focus, cỡ vùng bấm, bản văn bản của ảnh |
| Baymard — Line length | Bề rộng cột chữ 60–68 ký tự |
| Material Design 3 — Type scale | Thang cỡ chữ theo vai trò |
| Google PAIR — Explainability + Trust | Dòng nguồn, số trang, nguyên văn |
| Microsoft HAX | Tô sáng từ khớp, chuyển sang tìm nội dung khi không chắc |
| NotebookLM | Nguồn bên trái, nội dung ở giữa |
| Streamlit docs | Chủ đề qua `config.toml`, bộ nhớ đệm, lý do không dùng khung chat |
| Impeccable, Taste Skill | Một màu nhấn, bỏ trang trí thừa, trạng thái tương tác, màn hình hẹp |
