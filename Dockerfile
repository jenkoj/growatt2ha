FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY modbus_to_ha.py .
RUN useradd -m -u 1000 appuser
USER appuser
CMD ["python", "-u", "modbus_to_ha.py"]
