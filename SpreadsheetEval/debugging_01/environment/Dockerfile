FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip libreoffice-calc fonts-liberation2 && rm -rf /var/lib/apt/lists/*
RUN python3 -m pip install --no-cache-dir openpyxl
RUN useradd --create-home --shell /bin/bash agent && mkdir -p /app /logs/verifier && chown -R agent:agent /app /logs
COPY input.xlsx /app/input.xlsx
WORKDIR /app
