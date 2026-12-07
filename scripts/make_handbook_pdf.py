"""Dựng tài liệu mẫu kiểu doanh nghiệp ``samples/so-tay-nhan-vien-mau.pdf``.

Một sổ tay nhân viên ngắn của **công ty hư cấu** "Công ty Ví Dụ": giờ làm việc,
nghỉ phép, công tác phí, bảo mật… — loại tài liệu mà nhân viên phải lật tìm hằng
ngày, và là tình huống dùng chính của ứng dụng trong doanh nghiệp: hỏi đúng một
quy định, nhận lại nguyên văn kèm trang để kiểm chứng.

Nội dung do dự án tự soạn để minh hoạ, không phải quy định của công ty có thật
(header và footer của mọi trang đều ghi rõ). Địa chỉ email dùng tên miền
``.example``, loại tên miền dành riêng cho ví dụ, không gửi đi đâu được.

Bố cục, phông và cách dựng giống hệt ``make_sample_pdf.py`` (dùng lại mã ở đó):
header/footer lặp lại, tiêu đề mục đánh số, chữ canh đều, và cả lỗi "dính chữ"
của pdfTeX mà ứng dụng phải sửa.

Chạy:  python scripts/make_handbook_pdf.py [--output ĐƯỜNG_DẪN] [--font-dir THƯ_MỤC]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from make_sample_pdf import PROJECT_ROOT, Spec, build, find_fonts

DEFAULT_OUTPUT = PROJECT_ROOT / "samples" / "so-tay-nhan-vien-mau.pdf"

CONTENT: tuple[tuple[str, object], ...] = (
    ("heading", "1. Giới thiệu và phạm vi"),
    (
        "paragraph",
        "Sổ tay này tóm tắt các quy định áp dụng cho nhân viên chính thức của Công ty Ví Dụ. Khi có khác biệt, "
        "hợp đồng lao động và nội quy lao động là văn bản có giá trị cao hơn. Bộ phận Nhân sự cập nhật sổ tay "
        "mỗi năm một lần; bản mới nhất luôn nằm trên trang nội bộ của công ty.",
    ),
    ("heading", "2. Giờ làm việc và chấm công"),
    (
        "bullets",
        (
            "Giờ làm việc: 8:30–17:30 từ thứ Hai đến thứ Sáu, nghỉ trưa từ 12:00 đến 13:00.",
            "Chấm công bằng ứng dụng nội bộ khi bắt đầu và khi kết thúc ngày làm việc.",
            "Đến muộn quá 15 phút: báo cho quản lý trực tiếp trước 9:00 cùng ngày.",
            "Quên chấm công: gửi yêu cầu bổ sung trên ứng dụng trong vòng 3 ngày làm việc.",
        ),
    ),
    ("heading", "3. Nghỉ phép năm"),
    (
        "paragraph",
        "Nhân viên làm đủ 12 tháng được 12 ngày phép năm hưởng nguyên lương; người làm chưa đủ 12 tháng được "
        "tính theo tỉ lệ số tháng đã làm. Cứ đủ 5 năm làm việc tại công ty được cộng thêm 1 ngày phép.",
    ),
    ("subheading", "Cách xin nghỉ phép"),
    (
        "bullets",
        (
            "Gửi đơn trên ứng dụng nội bộ ít nhất 3 ngày làm việc trước ngày nghỉ.",
            "Nghỉ liên tục từ 5 ngày trở lên: báo trước 2 tuần và bàn giao công việc bằng văn bản.",
            "Quản lý trực tiếp duyệt hoặc từ chối trong 2 ngày làm việc; quá hạn, đơn tự chuyển lên trưởng bộ phận.",
        ),
    ),
    ("subheading", "Phép chưa dùng hết"),
    (
        "paragraph",
        "Ngày phép chưa dùng được chuyển sang năm sau và phải dùng trước ngày 31 tháng 3. Sau thời hạn đó, số "
        "ngày còn lại được thanh toán bằng tiền theo mức lương trong hợp đồng.",
    ),
    ("heading", "4. Nghỉ ốm và nghỉ việc riêng"),
    (
        "bullets",
        (
            "Nghỉ ốm: báo quản lý trước 9:00 ngày nghỉ; nghỉ từ 2 ngày trở lên cần giấy của cơ sở y tế.",
            "Bản thân kết hôn: nghỉ 3 ngày hưởng lương. Con kết hôn: nghỉ 1 ngày hưởng lương.",
            "Bố, mẹ, vợ hoặc chồng, con mất: nghỉ 3 ngày hưởng lương.",
        ),
    ),
    ("heading", "5. Làm việc từ xa"),
    (
        "paragraph",
        "Nhân viên đã qua thử việc được làm việc từ xa tối đa 2 ngày mỗi tuần, nếu công việc cho phép và quản "
        "lý trực tiếp đồng ý. Trong giờ làm việc phải liên lạc được qua ứng dụng nhắn tin của công ty và bật "
        "camera khi họp nếu được yêu cầu.",
    ),
    (
        "bullets",
        (
            "Đăng ký lịch làm việc từ xa của tuần sau trước 17:00 thứ Sáu.",
            "Chỉ dùng mạng tin cậy; truy cập hệ thống nội bộ qua VPN của công ty.",
        ),
    ),
    ("heading", "6. Công tác phí và hoàn ứng chi phí"),
    ("subheading", "Định mức công tác phí"),
    (
        "bullets",
        (
            "Khách sạn: tối đa 900.000 đồng/đêm tại Hà Nội và TP. Hồ Chí Minh, 700.000 đồng/đêm tại các tỉnh khác.",
            "Phụ cấp ăn uống: 250.000 đồng cho mỗi ngày công tác.",
            "Đi lại: vé máy bay hạng phổ thông, tàu hoặc xe khách; đi taxi khi không có phương tiện công cộng phù hợp.",
        ),
    ),
    ("subheading", "Quy trình hoàn ứng"),
    (
        "bullets",
        (
            "Nộp đề nghị hoàn ứng kèm hoá đơn, chứng từ hợp lệ trong vòng 10 ngày làm việc kể từ ngày về.",
            "Hoá đơn từ 200.000 đồng trở lên phải là hoá đơn điện tử ghi tên và mã số thuế của công ty.",
            "Kế toán thanh toán vào kỳ lương gần nhất sau khi đề nghị được duyệt.",
        ),
    ),
    ("heading", "7. Bảo mật thông tin"),
    (
        "bullets",
        (
            "Mật khẩu dài ít nhất 12 ký tự, không dùng lại cho dịch vụ khác; bật xác thực hai lớp cho email "
            "và hệ thống nội bộ.",
            "Không gửi dữ liệu khách hàng qua email cá nhân hoặc ứng dụng nhắn tin bên ngoài công ty.",
            "Khoá màn hình mỗi khi rời chỗ ngồi.",
            "Nghi bị lộ dữ liệu hoặc mất thiết bị: báo bộ phận Công nghệ thông tin trong vòng 1 giờ qua "
            "`bao-mat@vidu.example`.",
        ),
    ),
    ("heading", "8. Thiết bị làm việc"),
    (
        "paragraph",
        "Công ty cấp máy tính xách tay và phụ kiện cần cho công việc. Hỏng hóc do sử dụng bình thường được sửa "
        "miễn phí; mất mát do bất cẩn được xem xét bồi thường theo nội quy. Khi nghỉ việc, nhân viên hoàn trả "
        "thiết bị trước ngày làm việc cuối cùng.",
    ),
    ("heading", "9. Đánh giá hiệu quả công việc"),
    (
        "paragraph",
        "Mỗi nhân viên được đánh giá hai lần một năm, vào tháng 6 và tháng 12. Nhân viên tự đánh giá trước, "
        "sau đó trao đổi trực tiếp với quản lý; kết quả là căn cứ xét tăng lương và thưởng cuối năm.",
    ),
    ("heading", "10. Liên hệ và hỗ trợ"),
    (
        "bullets",
        (
            "Nhân sự (phép, chấm công, hợp đồng): `nhan-su@vidu.example`",
            "Kế toán (hoàn ứng, công tác phí): `ke-toan@vidu.example`",
            "Công nghệ thông tin (tài khoản, thiết bị, sự cố bảo mật): `it@vidu.example`",
        ),
    ),
)

HANDBOOK = Spec(
    header=("Công ty Ví Dụ (công ty hư cấu)", "Sổ tay nhân viên"),
    footer=("Tài liệu mẫu — không phải quy định có thật", "Trang {page}/{pages}"),
    title="Sổ tay nhân viên",
    subtitle="Công ty Ví Dụ (hư cấu) — tài liệu mẫu để thử Khánh AI Notebook",
    content=CONTENT,
    meta_title="Sổ tay nhân viên — tài liệu mẫu (công ty hư cấu)",
    creator="scripts/make_handbook_pdf.py",
)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Dựng tài liệu mẫu samples/so-tay-nhan-vien-mau.pdf.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="nơi ghi tệp PDF")
    parser.add_argument("--font-dir", type=Path, help="thư mục chứa phông DejaVu, được tìm trước tiên")
    arguments = parser.parse_args(argv)
    output = build(arguments.output, find_fonts(arguments.font_dir), HANDBOOK)
    print(f"Đã ghi {output} ({output.stat().st_size:,} byte)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
