FROM mcr.microsoft.com/playwright/python:v1.44.0-jammy

WORKDIR /app

COPY pyproject.toml README.md ./
COPY amelimatch ./amelimatch

RUN pip install --no-cache-dir .

ENV HEADED=false \
    DATA_DIR=/data \
    DOWNLOAD_DIR=/downloads \
    PYTHONUNBUFFERED=1

RUN mkdir -p /data /downloads

EXPOSE 8000

CMD ["uvicorn", "amelimatch.web:app", "--host", "0.0.0.0", "--port", "8000"]
