FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends unixodbc \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "prometheus_client>=0.20,<1" "python-dotenv>=1.0,<2" "pyodbc>=5.2,<6"
WORKDIR /lab
COPY labs/lab07_monitoreo/exporter.py /lab/exporter.py
COPY src/services /app/services
ENV CHAMBAYA_SRC=/app EXPORTER_PORT=8000
EXPOSE 8000
CMD ["python", "/lab/exporter.py"]
