FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml .
COPY README.md .
COPY src/ ./src/
RUN pip install --no-cache-dir ".[api]"

RUN useradd --create-home --shell /bin/bash app
USER app

EXPOSE 8945
CMD ["uvicorn", "find.api.main:app", "--host", "0.0.0.0", "--port", "8945"]