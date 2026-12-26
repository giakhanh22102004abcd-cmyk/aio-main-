# Khánh AI Notebook — ảnh chạy ứng dụng.
#
#   docker build -t khanh-ai-notebook .
#   docker run --rm -p 8501:8501 khanh-ai-notebook
#
# Rồi mở http://localhost:8501

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    AI_NOTEBOOK_RUNTIME_DIR=/data

WORKDIR /app

# Cài thư viện trước, mã nguồn sau: sửa mã không làm mất lớp cache của bước cài đặt.
COPY requirements.txt requirements-semantic.txt ./
RUN pip install -r requirements.txt -r requirements-semantic.txt

COPY app.py ./
COPY .streamlit ./.streamlit
COPY ai_notebook ./ai_notebook
COPY samples ./samples

# Chạy bằng người dùng thường; /data là nơi duy nhất ứng dụng ghi tệp: PDF tải lên và
# ảnh cắt theo từng phiên, cùng mô hình tìm theo nghĩa (tải một lần khi bấm "Tải và bật",
# hoặc trước đó bằng: docker run --rm -v ... khanh-ai-notebook python -m ai_notebook.semantic).
RUN useradd --create-home --uid 1000 notebook \
    && mkdir /data \
    && chown notebook:notebook /data
USER notebook
VOLUME /data

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)"]

CMD ["streamlit", "run", "app.py", \
     "--server.address=0.0.0.0", \
     "--server.port=8501", \
     "--server.headless=true", \
     "--browser.gatherUsageStats=false"]
