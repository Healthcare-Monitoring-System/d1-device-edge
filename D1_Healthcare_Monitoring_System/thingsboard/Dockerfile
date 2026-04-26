FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY tb_bridge.py .

CMD ["python", "tb_bridge.py"]