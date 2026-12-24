FROM python:3.9-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir setuptools==58.2.0 wheel \
    && pip install --no-cache-dir ryu==4.34 eventlet==0.30.2

WORKDIR /app

COPY netcontrol_app.py /app/netcontrol_app.py
COPY entrypoint.sh /app/entrypoint.sh

RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh

EXPOSE 6653 8080

ENTRYPOINT ["/app/entrypoint.sh"]
