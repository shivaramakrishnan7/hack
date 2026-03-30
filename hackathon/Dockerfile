FROM python:3.9-slim

# Install system dependencies for OCR and NLP
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    libtesseract-dev \
    libgl1-mesa-glx \
    poppler-utils \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirement.txt and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install specific clinical models
RUN python -m spacy download en_core_web_sm
# MedSpaCy / SciSpaCy models might be pre-packaged or installed here
# RUN pip install https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4/en_core_sci_sm-0.5.4.tar.gz

# Copy application code
COPY . .

# Set environment variables
ENV PYTHONPATH=/app

# Expose port
EXPOSE 8000
