FROM python:3.13-alpine
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && adduser -D -u 10001 app
COPY kb ./kb
COPY data ./data
USER app
EXPOSE 8000
CMD ["uvicorn", "kb.api:app", "--host", "0.0.0.0", "--port", "8000"]
