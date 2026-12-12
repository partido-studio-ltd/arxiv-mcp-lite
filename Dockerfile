FROM python:3.12.8-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir . && useradd --system --uid 10001 mcp
USER 10001
ENTRYPOINT ["arxiv-mcp-lite"]
CMD ["--transport", "stdio"]
