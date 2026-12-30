# SUSUKA lab target and webhook sink. Deliberately weak app, synthetic data only.
FROM python:3.14-slim

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends iptables; \
    rm -rf /var/lib/apt/lists/*

COPY app.py sink.py entrypoint.sh /srv/
RUN chmod 0755 /srv/entrypoint.sh

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
