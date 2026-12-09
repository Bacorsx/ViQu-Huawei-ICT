FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Huawei Cloud (opcional): Redis de DCS y copia a IoTDA. Sin VIQU_REDIS_URL ni IoTDA no se usan.
ARG HUAWEI=1
RUN if [ "$HUAWEI" = "1" ]; then pip install --no-cache-dir "redis>=5.0" "paho-mqtt>=2.0"; fi
COPY . .
RUN cmake -S firmware -B firmware/build && cmake --build firmware/build -j
ENV PYTHONUNBUFFERED=1
