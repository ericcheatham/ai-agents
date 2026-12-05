# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=America/New_York \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# tini: proper signal handling. libatomic1: Playwright's bundled node needs it, slim images lack it.
RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates tzdata tini libatomic1 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencies first so code changes don't bust this layer.
COPY requirements.txt .
RUN pip install -r requirements.txt
# `python -m` so a missing console-script on PATH can't break the build.
RUN python -m playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*

# Non-root user. The Claude Code CLI behind the Agent SDK should not run as root.
RUN useradd --create-home --uid 1000 agent \
 && mkdir -p /data && chown agent:agent /data

COPY --chown=agent:agent runtime/ runtime/
COPY --chown=agent:agent tools/ tools/
# Seed for the agent workspace on the volume (see docker-entrypoint.sh).
COPY CLAUDE.md /app/seed/CLAUDE.md
COPY shared/ /app/seed/shared/
COPY agents/ /app/seed/agents/
COPY --chown=agent:agent docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# -s: Fly's init is PID 1, so tini registers as subreaper to still reap zombies.
ENTRYPOINT ["/usr/bin/tini", "-s", "--", "/usr/local/bin/docker-entrypoint.sh"]
# Default process; fly.toml [processes] overrides per group.
CMD ["python", "-m", "runtime.app"]
