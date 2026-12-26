"""Dựng tài liệu dùng để chấm: ``samples/huong-dan-tts-manager.pdf``.

Đây là hướng dẫn sử dụng **có thật** của một dự án khác (TTS Manager, tệp
``docs/HUONG-DAN.md`` trong kho ``D-n-HR-Hoanh-``, cùng tác giả), viết cho nhân
sự đọc chứ không phải để thử ứng dụng này. Hai tài liệu mẫu còn lại do dự án tự
soạn nên câu chữ gọn và đều tay hơn thực tế; tài liệu này có câu dài, từ viết
tắt, tên nút bấm, và cùng một ý nằm rải ở nhiều chỗ.

Nội dung chép nguyên văn từ bản tháng 12/2026. Chỉ đổi phần trình bày cho hợp
trình dựng trang: tiêu đề được đánh số lại, bảng và các bước đánh số thành gạch
đầu dòng, bỏ dấu in đậm, bỏ phần dành cho lập trình viên.

Chạy:  python scripts/make_guide_pdf.py [--output ĐƯỜNG_DẪN] [--font-dir THƯ_MỤC]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from make_sample_pdf import PROJECT_ROOT, Spec, build, find_fonts

DEFAULT_OUTPUT = PROJECT_ROOT / "samples" / "huong-dan-tts-manager.pdf"

CONTENT: tuple[tuple[str, object], ...] = (
    ("heading", "1. TTS Manager làm được gì"),
    (
        "paragraph",
        "Web quản lý thực tập sinh (TTS) chạy trên máy tính Windows (file `.exe`) và MacBook, mở được trên "
        "iPhone/Android qua Wi-Fi, đồng bộ hai chiều với Google Sheet (tuỳ chọn).",
    ),
    (
        "bullets",
        (
            "Tự tính ngày kết thúc theo quy định 88 buổi (sáng 8h–12h hoặc chiều 13h–17h, mỗi buổi tính 1), tự bỏ "
            "qua ngày nghỉ lễ.",
            "TTS diện Trường: nhập tay ngày kết thúc theo lịch của nhà trường.",
            "Số buổi nghỉ / làm bù: mỗi buổi nghỉ lùi ngày kết thúc, mỗi buổi làm bù kéo ngày về sớm. Có nhật ký "
            "theo ngày, tự đếm số buổi theo lịch đăng ký.",
            "Nhắc việc: thông báo trong app và trên máy khi TTS sắp onboard hoặc sắp kết thúc; email hằng ngày từ "
            "Google Sheet.",
            "Thêm, sửa, xoá ở mọi trang (TTS, nhật ký nghỉ, ngày lễ, thông báo, dữ liệu), có hoàn tác khi xoá.",
            "Lịch tuần / 3 tuần / tháng, dự báo số TTS 12 tuần tới (cảnh báo hụt người theo định biên), việc cần làm "
            "khi onboard và kết thúc.",
            "Nhập/xuất CSV (mở bằng Excel), sao lưu/khôi phục, tự sao lưu mỗi ngày.",
        ),
    ),
    ("heading", "2. Bài toán, đầu vào, đầu ra"),
    (
        "paragraph",
        "Phòng nhân sự theo dõi nhiều TTS cùng lúc, mỗi người một lịch đăng ký buổi sáng/chiều khác nhau, phải đủ "
        "số buổi theo quy định, có nghỉ, làm bù và ngày lễ xen giữa. Tính tay trên Google Sheet dễ sai ngày kết "
        "thúc, và dễ quên việc khi có người sắp vào hoặc sắp kết thúc.",
    ),
    (
        "bullets",
        (
            "Đầu vào: hồ sơ TTS (họ tên, liên hệ, trường, team, diện Công ty hoặc Trường), ngày onboard, lịch đăng ký "
            "hoặc số buổi/tuần, số buổi nghỉ và làm bù, danh sách ngày lễ. Nhập trên app, nhập file CSV, hoặc lấy từ "
            "tab master của Google Sheet.",
            "Đầu ra: ngày kết thúc dự kiến, số buổi đã làm và còn lại, trạng thái (đang thực tập, sắp onboard, sắp kết "
            "thúc, thiếu dữ liệu, đã xong, đã dừng), lịch tuần/tháng, dự báo số TTS 12 tuần tới, thông báo và email "
            "nhắc việc, file CSV, và Google Sheet được ghi ngược lại.",
            "Dùng hằng ngày: mở trang Tổng quan, thẻ số liệu và thanh phân bố trạng thái cho biết hôm nay ai vào, ai "
            "kết thúc, hồ sơ nào thiếu dữ liệu; bấm vào một màu để ra đúng danh sách cần xử lý. Làm theo việc cần làm "
            "khi onboard / kết thúc (cấp, thu hồi tài khoản, bàn giao), và xem dự báo 12 tuần để biết khi nào cần "
            "tuyển thêm.",
        ),
    ),
    ("subheading", "Nguồn của quy tắc"),
    (
        "bullets",
        (
            "88 buổi là quy định nội bộ của công ty, không phải quy định pháp luật; đổi được trong app.",
            "Ngày nghỉ lễ: căn cứ Điều 112 Bộ luật Lao động số 45/2019/QH14 và thông báo lịch nghỉ hằng năm. Lịch Tết "
            "cụ thể do doanh nghiệp chọn, nên hãy đối chiếu ở trang Ngày nghỉ lễ.",
            "Dữ liệu TTS lấy từ chính Google Sheet của doanh nghiệp; app không tự tạo dữ liệu.",
        ),
    ),
    ("heading", "3. Giao diện 2.0"),
    (
        "bullets",
        (
            "Bảng màu xanh mực, nền ngà, bỏ tông tím; mỗi trạng thái một màu cố định trên mọi trang: xanh lá đang thực "
            "tập, xanh ngọc sắp onboard, đỏ sắp kết thúc, vàng thiếu dữ liệu, xanh dương đã xong, xám đã dừng.",
            "Trang Tổng quan có thanh phân bố trạng thái: bấm vào màu để lọc danh sách.",
            "Danh sách TTS có ảnh đại diện chữ cái cạnh tên; hồ sơ vẽ 88 buổi thành bảng ô (ô xanh là buổi đã làm).",
        ),
    ),
    ("heading", "4. Cập nhật lên bản 1.14"),
    (
        "paragraph",
        "Nên tạo một bản sao file Google Sheet trước khi cập nhật (Tệp → Tạo bản sao). Dữ liệu đang có trong app được "
        "giữ nguyên.",
    ),
    (
        "bullets",
        (
            "Thoát hẳn app cũ: Cài đặt → kéo xuống → Thoát (chỉ đóng cửa sổ thì bản cũ vẫn chạy ngầm). Sau đó thay "
            "file "
            "TTS Manager cũ bằng file trong thư mục này.",
            "Mở Google Sheet → Tiện ích mở rộng → Apps Script → xoá hết mã cũ, dán toàn bộ `Code.gs` mới → Lưu.",
            "Triển khai → Quản lý các bản triển khai → biểu tượng bút chì → Phiên bản: Phiên bản mới → Triển khai. "
            "Nếu bỏ bước này, Sheet vẫn chạy mã cũ.",
            "Mở app → trang Đồng bộ Google Sheet → Đồng bộ ngay. Ở thẻ Tab master, kiểm tra tab đang chọn có đúng tab "
            "gốc của bạn không; nếu chưa thì chọn lại trong danh sách.",
        ),
    ),
    ("heading", "5. Chạy trên Windows"),
    (
        "bullets",
        (
            "Giải nén `TTS-Manager-Windows.zip`, nháy đúp `TTS-Manager.exe`.",
            "Lần đầu Windows có thể hiện “Windows đã bảo vệ máy tính của bạn” (vì file chưa có chữ ký số): bấm Thông "
            "tin bổ sung → Vẫn chạy.",
            "App mở thành một cửa sổ riêng (dùng Microsoft Edge có sẵn trên Windows 10/11). Đóng cửa sổ là app tự "
            "thoát.",
        ),
    ),
    (
        "paragraph",
        "Dữ liệu lưu tại thư mục TTS Manager trong AppData (Cài đặt → Mở thư mục). Mỗi ngày tự sao lưu 1 bản vào thư "
        "mục `backups`, giữ 30 bản gần nhất.",
    ),
    (
        "paragraph",
        "Muốn mang theo dữ liệu cạnh file `.exe` (chạy từ USB): tạo thư mục `TTS-Data` nằm cùng chỗ với "
        "`TTS-Manager.exe`.",
    ),
    ("subheading", "Phím tắt"),
    ("bullets", ("Alt + N thêm TTS.", "Ctrl + K tìm kiếm.", "Esc đóng cửa sổ hoặc ngăn chi tiết.")),
    ("heading", "6. Chạy trên MacBook"),
    (
        "bullets",
        (
            "Tải `TTS-Manager-Mac.zip`, nháy đúp để giải nén, mở thư mục `TTS-Manager-Mac`.",
            "Nháy đúp TTS Manager. Lần đầu macOS báo không thể mở vì Apple không thể kiểm tra (file chưa có chứng nhận "
            "của Apple): bấm Xong.",
            "Mở Cài đặt hệ thống → Quyền riêng tư & Bảo mật, kéo xuống mục Bảo mật, bấm Vẫn mở → xác nhận bằng mật "
            "khẩu "
            "/ Touch ID → Mở.",
        ),
    ),
    (
        "paragraph",
        "Đóng cửa sổ (hoặc tab Safari) của app là app tự tắt sau vài giây.",
    ),
    ("heading", "7. Dùng trên iPhone và Android"),
    (
        "bullets",
        (
            "Trên máy tính: Cài đặt → Dùng trên điện thoại → bật công tắc. Nếu Windows hỏi về Tường lửa (hoặc "
            "macOS hỏi "
            "cho phép kết nối đến), chọn Cho phép.",
            "Điện thoại kết nối cùng Wi-Fi với máy tính, mở Camera quét mã QR là vào thẳng app, không cần đăng nhập.",
            "iPhone: bấm Chia sẻ → Thêm vào MH chính để có biểu tượng như ứng dụng.",
        ),
    ),
    (
        "paragraph",
        "Điện thoại và máy tính dùng chung một dữ liệu (sửa bên nào cũng thấy bên kia sau vài giây). Khi đang bật, TTS "
        "Manager chạy ngầm sau khi đóng cửa sổ để điện thoại vẫn vào được. Muốn tắt hẳn, vào Cài đặt → Thoát.",
    ),
    (
        "paragraph",
        "App dùng cá nhân, không có đăng nhập. Nên bật khi dùng Wi-Fi ở nhà hoặc công ty, và tắt khi không cần.",
    ),
    ("heading", "8. Kết nối Google Sheet"),
    (
        "bullets",
        (
            "Mở file Google Sheet quản lý TTS → Tiện ích mở rộng → Apps Script. Xoá nội dung mặc định, dán toàn bộ "
            "file "
            "`Code.gs` → Lưu.",
            "Chọn hàm `caiDat` → Chạy → cấp quyền. Sheet có thêm 3 tab Danh sách TTS, TTS - Ngày lễ, TTS - Cấu hình.",
            "Trong app: Đồng bộ Google Sheet → dán URL và mã token (ở tab TTS - Cấu hình) → Lưu & kiểm tra kết nối.",
            "Trong Google Sheet: menu TTS → Bật email nhắc việc hằng ngày, điền email nhận ở tab TTS - Cấu hình "
            "(hoặc ở "
            "trang Cài đặt của app).",
        ),
    ),
    ("subheading", "Sau khi kết nối"),
    (
        "bullets",
        (
            "Thêm, sửa hoặc xoá trên app thì tự lên Sheet (vài giây sau mỗi thao tác và định kỳ 5 phút).",
            "Sửa trực tiếp trên tab Danh sách TTS thì Sheet tự tính lại ngày kết thúc và trạng thái, rồi tự về app sau "
            "khoảng 20 giây khi app đang mở.",
            "Chép một dòng có sẵn rồi sửa tên cũng được: dòng mới tự nhận ID riêng. Không cần gõ cột ID.",
            "Các cột không bị đụng tới: Mã TTS (trừ khi đánh mã cho dòng mới), Số tài khoản, Ngân hàng, Ngày kết thúc "
            "thực tế, Trạng thái thực tập, Khác.",
            "Đừng đổi Mã TTS của người đang có: đổi mã thì app coi như người mới. Dòng mới chưa có mã sẽ được đánh mã "
            "kế tiếp.",
            "An toàn: mỗi dòng bị xoá khỏi tab master được giữ bản sao ở một tab ẩn (Xem → Trang tính ẩn). Nếu tab "
            "master mất hơn nửa danh sách cùng lúc (trên 5 dòng), app không xoá theo mà chép lại các dòng đó.",
        ),
    ),
    ("heading", "9. Quy tắc tính"),
    (
        "bullets",
        (
            "Ngày kết thúc (diện Công ty): đếm các buổi theo lịch đăng ký từ ngày onboard, bỏ qua ngày lễ, tới khi "
            "đủ 88 "
            "+ số buổi nghỉ − số buổi làm bù.",
            "Ngày kết thúc (diện Trường): không quy ước 88 buổi. Trường yêu cầu bao nhiêu ngày thì nhập bấy nhiêu "
            "ngày; "
            "app đếm từ ngày onboard theo ngày làm việc trong lịch đăng ký (bỏ ngày lễ) hoặc theo ngày liên tục "
            "(cả T7, "
            "CN), tuỳ bạn chọn.",
            "Đã làm: số buổi theo lịch tới hôm nay − buổi nghỉ + buổi làm bù (đã dừng thì tính tới ngày dừng).",
            "Sắp onboard / sắp kết thúc: trong vòng 3 / 7 ngày (đổi ở Cài đặt).",
            "Thiếu dữ liệu: chưa có ngày onboard, hoặc chưa có lịch / số buổi mỗi tuần, hoặc diện Trường chưa có ngày "
            "kết thúc.",
        ),
    ),
    (
        "paragraph",
        "Lịch nghỉ lễ mặc định 2026–2027 theo lịch của cán bộ, công chức (Tết Đinh Mùi 04–10/02/2027, Giỗ Tổ "
        "16/04/2027, 30/4–1/5, Quốc khánh 02–03/09/2027, Ngày Văn hoá 24/11…). Doanh nghiệp tự chọn ngày nghỉ Tết và "
        "ngày nghỉ thêm dịp Quốc khánh, nên hãy kiểm tra và sửa ở trang Ngày nghỉ lễ cho khớp lịch công ty.",
    ),
    ("heading", "10. Xử lý sự cố"),
    (
        "bullets",
        (
            "Điện thoại không vào được: kiểm tra cùng Wi-Fi; thử các địa chỉ khác hiện bên dưới mã QR; cho phép TTS "
            "Manager trong Tường lửa của Windows (mạng riêng); Wi-Fi khách ở một số công ty chặn các máy nói "
            "chuyện với "
            "nhau, khi đó hãy dùng Wi-Fi nội bộ.",
            "Đồng bộ báo “yêu cầu đăng nhập”: khi triển khai Web App phải chọn Ai có quyền truy cập: Bất kỳ ai.",
            "Đồng bộ báo sai token: sao chép lại token ở tab TTS - Cấu hình.",
            "Trang Đồng bộ báo “ô hoặc đối tượng được bảo vệ”: mở Google Sheet → Dữ liệu → Bảo vệ trang tính và "
            "dải ô → "
            "bấm từng mục của tab master → Thay đổi quyền → thêm tài khoản đó, hoặc gỡ bảo vệ.",
            "Có người trên Sheet mà app không hiện: kiểm tra dòng đó có Họ và tên, và nằm ở tab Danh sách TTS hoặc "
            "ở tab "
            "master đã chọn. Bấm Đồng bộ ngay rồi xem Nhật ký đồng bộ.",
            "Gõ ngày trên Sheet bị hiểu sai tháng/ngày: đổi Tệp → Cài đặt → Ngôn ngữ: Việt Nam, hoặc gõ dạng "
            "`2026-12-05`.",
            "Mac báo “đã bị hỏng” hoặc không có nút “Vẫn mở”: mở Terminal, gõ `xattr` `-cr` rồi kéo file TTS "
            "Manager vào "
            "cửa sổ Terminal, nhấn Enter, sau đó nháy đúp lại.",
        ),
    ),
)

GUIDE = Spec(
    header=("TTS Manager", "Hướng dẫn sử dụng"),
    footer=("Bản tháng 12/2026", "Trang {page}/{pages}"),
    title="TTS Manager",
    subtitle="Quản lý thực tập sinh — hướng dẫn cho nhân sự",
    content=CONTENT,
    meta_title="TTS Manager — hướng dẫn sử dụng",
    meta_subject="Tài liệu dùng để chấm chất lượng tìm kiếm",
    creator="scripts/make_guide_pdf.py",
)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Dựng tài liệu dùng để chấm samples/huong-dan-tts-manager.pdf.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="nơi ghi tệp PDF")
    parser.add_argument("--font-dir", type=Path, help="thư mục chứa phông DejaVu, được tìm trước tiên")
    arguments = parser.parse_args(argv)
    output = build(arguments.output, find_fonts(arguments.font_dir), GUIDE)
    print(f"Đã ghi {output} ({output.stat().st_size:,} byte)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
