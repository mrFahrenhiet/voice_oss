FROM python:3.11-slim-bookworm

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_SYSTEM_PYTHON=1

# Install system dependencies for audio processing, WebRTC, and compilation
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    ffmpeg \
    libsndfile1 \
    libopus-dev \
    libopus0 \
    pkg-config \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install uv and uvx from official binary distribution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Install poetry as an option alongside uv
RUN pip install --no-cache-dir poetry

# Set working directory
WORKDIR /workspace

# Keep container alive for interactive development
CMD ["sleep", "infinity"]