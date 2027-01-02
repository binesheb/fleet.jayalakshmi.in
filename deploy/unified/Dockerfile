FROM jspl-fleet-garage:build-base
WORKDIR /app
COPY app.py .
COPY drive.py .
COPY static ./static
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
