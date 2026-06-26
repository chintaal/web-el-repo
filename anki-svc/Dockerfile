# anki-svc — the `anki` wheel ships a manylinux abi3 build, so no Rust toolchain
# is needed at build time.
FROM python:3.13-slim

WORKDIR /app

# anki needs a few shared libs at runtime for the bundled Rust extension.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV ENVIRONMENT=production \
    DATA_DIR=/data
VOLUME ["/data"]

EXPOSE 8060
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8060"]
