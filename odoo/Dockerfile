# syntax=docker/dockerfile:1
FROM odoo:19.0
USER root
# Claude API client for the job chat assistant (optional at runtime: the
# module falls back to a rule-based assistant when no API key is set).
# A corporate proxy CA can be passed with: --secret id=ca,src=/path/ca.crt
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then CERT="--cert /run/secrets/ca"; fi; \
    pip3 install --no-cache-dir --break-system-packages $CERT --ignore-installed typing_extensions "anthropic>=0.70" "sentry-sdk>=2.0"
USER odoo
