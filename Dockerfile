# Use official python slim image
FROM python:3.12-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Set work directory
WORKDIR /app

# Install system dependencies (curl for health check if needed)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy and install python dependencies
COPY requirements.txt /app/
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY app /app/app
COPY migrations /app/migrations
COPY alembic.ini /app/
COPY start.sh /app/

# Make start script executable
RUN chmod +x /app/start.sh

# Expose port
EXPOSE 8000

# Run start script
CMD ["/app/start.sh"]
