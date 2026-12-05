# syntax=docker/dockerfile:1
# One image, two Fly process groups (see fly.toml):
#   bot    - tiny, always on: Telegram long polling + scheduler
#   worker - 2GB, started on demand: Agent SDK + Playwright/Chromium
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=America/New_York \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# git: worker clones/commits/pushes the repo. tini: proper signal handling.
RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates tzdata tini \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencies first so code changes don't bust this layer.
COPY requirements.txt .
RUN pip install -r requirements.txt \
 && playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*

# Non-root user. The Claude Code CLI behind the Agent SDK should not run as root.
RUN useradd --create-home --uid 1000 agent \
 && mkdir -p /data && chown agent:agent /data

COPY --chown=agent:agent runtime/ runtime/
COPY --chown=agent:agent tools/ tools/
COPY --chown=agent:agent docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/docker-entrypoint.sh"]
# Default process; fly.toml [processes] overrides per group.
CMD ["python", "-m", "runtime.app"]
