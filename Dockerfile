FROM python:3.12-slim

LABEL org.opencontainers.image.title="Cedar Keys" \
      org.opencontainers.image.description="A Lebanese-themed typing speed game" \
      org.opencontainers.image.source="https://github.com/husseinelsaadii/cedar-keys-typing-game" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CEDAR_KEYS_HOST=0.0.0.0 \
    CEDAR_KEYS_PORT=8000 \
    CEDAR_KEYS_DATA=/data

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY cedar_keys ./cedar_keys
RUN pip install --no-cache-dir . \
    && useradd --create-home --uid 10001 player \
    && mkdir -p /data && chown player /data

USER player
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"

CMD ["cedar-keys", "--no-browser"]
