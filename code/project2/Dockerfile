FROM python:3.13-alpine
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DB_PATH=/data/support.db
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && adduser -D -u 10001 app && mkdir /data && chown app /data
COPY support ./support
COPY policies ./policies
USER app
EXPOSE 8000
CMD ["uvicorn", "support.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
