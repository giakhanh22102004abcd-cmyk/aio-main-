"""Lưới an toàn cho lỗi dính chữ tiếng Việt.

Từ bản 2.0, lỗi dính chữ được sửa tận gốc bằng hình học: ``document.py`` chèn
khoảng trắng dựa vào khoảng hở thực tế giữa các ký tự trên trang. Bảng dưới đây
chỉ còn là lớp dự phòng cho các cụm từng gặp ở bản cũ — mỗi mục là một phép
thay thế chính xác nên không thể làm hỏng văn bản vốn đã đúng.

Các quy tắc regex "đoán từ" của bản cũ đã được loại bỏ vì cho kết quả sai
("kiểm tra" → "kiểm t ra", "app.py" → "app. py", "OpenAI" → "Open AI").
"""

from __future__ import annotations

#: cụm bị dính → cụm đúng
KNOWN_GLUED_PHRASES: dict[str, str] = {
    "trang vềmột": "trang về một",
    "trangvề": "trang về",
    "vềmột": "về một",
    "chủđềphức": "chủ đề phức",
    "chủđề": "chủ đề",
    "đềphức": "đề phức",
    "cụ thểmà": "cụ thể mà",
    "toàn bộtài liệu": "toàn bộ tài liệu",
    "bộtài": "bộ tài",
    "tàiliệu": "tài liệu",
    "sẽgiải": "sẽ giải",
    "khảnăng": "khả năng",
    "thểtrả": "thể trả",
    "vềtài": "về tài",
    "luồng xửlý": "luồng xử lý",
    "xửlý": "xử lý",
    "kỹthuật": "kỹ thuật",
    "kỹ thuậtgiúp": "kỹ thuật giúp",
    "hạn chếnày": "hạn chế này",
    "hạn chếlớn": "hạn chế lớn",
    "đểLLM": "để LLM",
    "trảlời": "trả lời",
    "câuhỏi": "câu hỏi",
    "câu hỏi liênquan": "câu hỏi liên quan",
    "văn bản liênquan": "văn bản liên quan",
    "liênquan": "liên quan",
    "có thểtrả": "có thể trả",
    "dựatrên": "dựa trên",
    "bài viếtnày": "bài viết này",
    "tài liệuPDF": "tài liệu PDF",
    "cần hỏiđáp": "cần hỏi đáp",
    "hỏiđáp": "hỏi đáp",
    "trả lời dựatrên": "trả lời dựa trên",
    "nhiệm vụcụthể": "nhiệm vụ cụ thể",
    "cụthể": "cụ thể",
    "phân tíchý": "phân tích ý",
    "cửa sổngữcảnh": "cửa sổ ngữ cảnh",
    "ngữcảnh": "ngữ cảnh",
    "sẽxây": "sẽ xây",
    "sẽđóng": "sẽ đóng",
    "sẽdùng": "sẽ dùng",
    "đểthuận": "để thuận",
    "Ởđây": "Ở đây",
    "không cầnbiết": "không cần biết",
    "bộfile": "bộ file",
    "có thểvượt": "có thể vượt",
    "độchính": "độ chính",
    "câu trảlời": "câu trả lời",
    "cắt nhỏvăn": "cắt nhỏ văn",
    "ta tựviết": "ta tự viết",
    "nhỏcó": "nhỏ có",
    "độdài": "độ dài",
    "tựtrùng": "tự trùng",
    "Sốchunks": "Số chunks",
    "giữngữcảnh": "giữ ngữ cảnh",
    "ởranh": "ở ranh",
    "từngữ": "từ ngữ",
    "bảnđồ": "bản đồ",
    "giá trị1000": "giá trị 1000",
    "sẽlẫn": "sẽ lẫn",
    "sẽlàm": "sẽ làm",
    "sẽchia": "sẽ chia",
    "mởđầu": "mở đầu",
    "bịcắt": "bị cắt",
    "tất cảchunks": "tất cả chunks",
    "thành một dãy số(gọi": "thành một dãy số (gọi",
    "nhỏvăn": "nhỏ văn",
}

# Cụm dài thay trước để cụm ngắn không "ăn" mất một phần của nó.
_ORDERED_FIXES = sorted(KNOWN_GLUED_PHRASES.items(), key=lambda item: len(item[0]), reverse=True)


def repair_known_glued_phrases(text: str) -> str:
    """Tách các cụm dính đã biết. Văn bản đã đúng được trả về nguyên vẹn."""
    text = str(text or "")
    for _ in range(2):  # hai lượt: một phép thay có thể lộ ra cụm dính kế bên
        changed = False
        for glued, fixed in _ORDERED_FIXES:
            if glued in text:
                text = text.replace(glued, fixed)
                changed = True
        if not changed:
            break
    return text
