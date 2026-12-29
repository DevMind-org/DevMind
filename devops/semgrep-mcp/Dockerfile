FROM python:3.11.11-slim-bookworm

RUN groupadd --gid 10002 semgrep \
    && useradd --uid 10002 --gid semgrep --create-home --home-dir /home/semgrep --shell /usr/sbin/nologin semgrep \
    && mkdir -p /home/semgrep/.semgrep && chown -R semgrep:semgrep /home/semgrep \
    && pip install --no-cache-dir semgrep==1.189.0 "mcp>=1.10,<2"

WORKDIR /app
COPY semgrep_mcp_server.py /app/semgrep_mcp_server.py
COPY rules.yaml /app/rules.yaml
RUN mkdir -p /app/rules && cp /app/rules.yaml /app/rules/rules.yaml \
    && chown -R semgrep:semgrep /app
USER semgrep
ENTRYPOINT ["python", "/app/semgrep_mcp_server.py"]
