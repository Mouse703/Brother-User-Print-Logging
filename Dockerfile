# -----------------------------
# Base image: Python 3.12 slim (Debian-based)
# -----------------------------
FROM python:3.12-slim

# -----------------------------
# Environment variables for locales (needed for Firefox)
# -----------------------------
ENV DEBIAN_FRONTEND=noninteractive
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8

# -----------------------------
# Install system dependencies
# -----------------------------
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    firefox-esr \
    xvfb \
    libgtk-3-0 \
    libdbus-glib-1-2 \
    libxt6 \
    libx11-xcb1 \
    libxcomposite1 \
    libxrender1 \
    libxi6 \
    curl \
    unzip \
    && rm -rf /var/lib/apt/lists/*

# -----------------------------
# Install geckodriver
# -----------------------------
ENV GECKODRIVER_VERSION=v0.33.0
RUN wget https://github.com/mozilla/geckodriver/releases/download/$GECKODRIVER_VERSION/geckodriver-$GECKODRIVER_VERSION-linux64.tar.gz \
    && tar -xvzf geckodriver-$GECKODRIVER_VERSION-linux64.tar.gz \
    && mv geckodriver /usr/local/bin/ \
    && chmod +x /usr/local/bin/geckodriver \
    && rm geckodriver-$GECKODRIVER_VERSION-linux64.tar.gz

# -----------------------------
# Set working directory
# -----------------------------
WORKDIR /app

# -----------------------------
# Copy requirements and install Python packages
# -----------------------------
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# -----------------------------
# Copy application code
# -----------------------------
COPY . .

# -----------------------------
# Create volumes for downloads and logs
# -----------------------------
VOLUME ["/downloads", "/logs"]

# -----------------------------
# Environment variables placeholders
# -----------------------------
ENV MQTT_BROKER=""
ENV MQTT_PORT=1883
ENV MQTT_USERNAME=""
ENV MQTT_PASSWORD=""
ENV MQTT_TOPIC_BASE=""
ENV TRIGGER_TOPIC=""
ENV PRINTER_URL=""
ENV PRINTER_PASSWORD=""
ENV USER_MAPPING_JSON="{}"
ENV DOWNLOAD_DIR="/downloads"
ENV LOG_DIR="/logs"

# -----------------------------
# Run the script
# -----------------------------
CMD ["python", "main.py"]