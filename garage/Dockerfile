FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd -g 10001 garage && useradd -u 10001 -g garage -M garage \
    && mkdir /data && chown garage:garage /data
COPY app.py .
COPY drive.py .
COPY static ./static
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 GARAGE_DB_PATH=/data/garage.sqlite3
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
