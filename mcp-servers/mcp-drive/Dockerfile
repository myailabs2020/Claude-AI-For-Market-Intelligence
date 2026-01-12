FROM python:3.11-slim
# Install Tesseract OCR (System Level)
RUN apt-get update && apt-get install -y \
    gcc libpq-dev tesseract-ocr libtesseract-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY server.py .
# Expect the user to mount the credentials at runtime
CMD ["python", "server.py"]