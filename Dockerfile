FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY app ./app
COPY configs ./configs

RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -e .

EXPOSE 8000 8501
CMD ["uvicorn", "resqfraud.serve.api:app", "--host", "0.0.0.0", "--port", "8000"]
