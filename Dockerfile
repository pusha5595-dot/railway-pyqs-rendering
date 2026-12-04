FROM python:3.12-slim

# These packages are intentionally baked into the image so a PDF job does not
# download/install Hindi fonts and rendering libraries on every GitHub run.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       fonts-noto-core \
       fonts-noto-color-emoji \
       libpango-1.0-0 \
       libpangocairo-1.0-0 \
       libcairo2 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

WORKDIR /github/workspace

