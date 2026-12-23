
FROM python:3.13-slim

WORKDIR /app

# Install system library required by FAISS and PyTorch
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .

# Install CPU-only PyTorch to avoid unnecessary CUDA dependencies
RUN pip install --no-cache-dir torch \
    --index-url https://download.pytorch.org/whl/cpu

# Install remaining project dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Download the embedding model during image creation
ENV TRUSTDESK_MODEL_CACHE=/opt/model_cache

RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', cache_folder='/opt/model_cache')"

# Copy application files
COPY api ./api
COPY common ./common
COPY pipeline ./pipeline
COPY services ./services
COPY data/config ./data/config
COPY data/processed ./data/processed

# Create a non-root application user and prepare writable directories
RUN useradd --create-home trustdesk \
    && mkdir -p /app/logs /app/runtime-data \
    && chown -R trustdesk:trustdesk /app /opt/model_cache

# Run application as a non-root user
USER trustdesk

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
