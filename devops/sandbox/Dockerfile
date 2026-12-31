FROM python:3.11.11-slim-bookworm

RUN addgroup --gid 10001 sandbox \
    && adduser --uid 10001 --ingroup sandbox --disabled-password --gecos "" sandbox \
    && pip install --no-cache-dir pytest==8.3.5 coverage==7.8.0 semgrep==1.189.0

RUN install -d -o 10001 -g 10001 -m 0700 /work
WORKDIR /work
USER 10001:10001
