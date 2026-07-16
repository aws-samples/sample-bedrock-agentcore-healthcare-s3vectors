FROM python:3.11-slim

WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY lambda_handler.py .
COPY strands_agentcore/ ./strands_agentcore/
COPY tools/ ./tools/
COPY gateway/ ./gateway/
COPY config.yaml .

# Expose port for HTTP server
EXPOSE 8080

# Set entrypoint
CMD ["python", "lambda_handler.py"]
