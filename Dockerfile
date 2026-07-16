FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GHOSTFIELD_HOME=/data \
    GHOSTFIELD_HOST=0.0.0.0 \
    GHOSTFIELD_SOURCE=synthetic

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python -m pip install --no-cache-dir .

RUN useradd --create-home --uid 10001 ghostfield && mkdir -p /data && chown -R ghostfield:ghostfield /data /app
USER ghostfield
EXPOSE 8765
VOLUME ["/data"]
CMD ["ghostfield", "serve", "--home", "/data", "--host", "0.0.0.0", "--port", "8765", "--no-open"]
