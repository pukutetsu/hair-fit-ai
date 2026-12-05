# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 HF_HUB_DISABLE_TELEMETRY=1
WORKDIR /app
COPY local local
COPY docs docs
COPY deploy/oci/start.sh /usr/local/bin/start-hair-cloud
RUN --mount=type=secret,id=build_ca \
    apt-get update && apt-get install -y --no-install-recommends ca-certificates libgomp1 && rm -rf /var/lib/apt/lists/* && \
    groupadd -g 10001 hair && useradd -r -u 10001 -g 10001 -d /app hair && \
    mkdir -p /app/local/models && chown hair:hair /app/local/models && \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi && \
    pip install --no-compile torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-compile -r local/requirements.txt
USER hair
CMD ["sh", "/usr/local/bin/start-hair-cloud"]
