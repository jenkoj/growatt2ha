FROM python:3.12-slim

# Set working directory
WORKDIR /app
# Copy requirements file
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY modbus_to_ha.py .

# Run as non-root user for security
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app
USER appuser

# Run the application
CMD ["python", "-u", "modbus_to_ha.py"]
