# syntax=docker/dockerfile:1
FROM odoo:19.0
USER root
# ffmpeg: videos are compressed to MP4 (plays on every phone, iPhone included) with a thumbnail.
# poppler-utils + tesseract: read the name and email in a CV (PDF text, scans and photos) on this server.
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg poppler-utils tesseract-ocr && \
    rm -rf /var/lib/apt/lists/*
# Claude API client for the job chat assistant (optional at runtime: the
# module falls back to a rule-based assistant when no API key is set), Sentry, and
# HTTP/2 for Apple push notifications.
# A corporate proxy CA can be passed with: --secret id=ca,src=/path/ca.crt
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then CERT="--cert /run/secrets/ca"; fi; \
    pip3 install --no-cache-dir --break-system-packages $CERT --ignore-installed typing_extensions "anthropic>=0.70" "sentry-sdk>=2.0" "httpx[http2]>=0.27"
USER odoo
