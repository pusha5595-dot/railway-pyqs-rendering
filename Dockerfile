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
       nodejs \
       npm \
       tesseract-ocr \
       tesseract-ocr-eng \
       tesseract-ocr-hin \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
ENV NODE_PATH=/usr/local/lib/node_modules
RUN npm install --global --prefix /usr/local --no-audit --no-fund mathjax-full@3.2.2

WORKDIR /github/workspace
