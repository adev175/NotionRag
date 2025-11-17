# NotionRag Dockerfile - Multi-Stage Build with Parent-Child Retrieval
# Build: docker build -t notionrag:latest .
# Run: docker-compose up -d
# Date: 2025-11-17

# ============================================================================
# Stage 1: Builder - Install dependencies
# ============================================================================
FROM python:3.11-slim as builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (for layer caching)
COPY requirements.txt .

# Install Python dependencies in a virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install dependencies
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir \
    fastapi==0.108.0 \
    uvicorn[standard]==0.25.0 \
    ollama==0.1.6 \
    pyyaml==6.0.1 \
    langchain-ollama \
    langchain-chroma \
    langchain-core \
    langchain-community \
    python-dotenv==1.0.0

# ============================================================================
# Stage 2: Runtime - Minimal production image
# ============================================================================
FROM python:3.11-slim

LABEL maintainer="your-email@example.com"
LABEL version="2.0.0"
LABEL description="NotionRag with Parent-Child Retrieval"

WORKDIR /app

# Install only runtime dependencies
RUN apt-get update && apt-get install -y \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application files
COPY rag_ollama_chatbot.py .
COPY agents.config.yaml .
COPY notion_embedder_ollama.py .
COPY notion_cli.py .
COPY .env.docker .env

# Create necessary directories
RUN mkdir -p /app/chroma_db /app/data /app/logs

# Set proper permissions
RUN chmod 755 /app

# Expose ports
# 8002: Chatbot API
# 8501: Streamlit UI (optional)
EXPOSE 8002 8501

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8002/health || exit 1

# Environment variables with defaults
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    CHATBOT_PORT=8002 \
    AGENTS_CONFIG=agents.config.yaml \
    OLLAMA_BASE_URL=http://host.docker.internal:11434 \
    EMBEDDING_MODEL=nomic-embed-text \
    CHROMA_PERSIST_DIR=/app/chroma_db \
    LOG_LEVEL=INFO \
    TZ=Asia/Ho_Chi_Minh

# Create non-root user for security
RUN useradd -m -u 1000 -s /bin/bash notionrag && \
    chown -R notionrag:notionrag /app
USER notionrag

# Entry point with multiple modes
COPY docker-entrypoint.sh /usr/local/bin/
USER root
RUN chmod +x /usr/local/bin/docker-entrypoint.sh
USER notionrag

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]

# Default command: start chatbot
CMD ["chatbot"]