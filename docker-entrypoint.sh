#!/bin/sh
set -e

# The agent works in a copy of agents/ on the volume so what it learns survives deploys.
# AGENT.md, CLAUDE.md and shared/ are yours: refreshed from the image every boot.
# knowledge/, log/ and proposals.md are the agent's: only seeded when missing.
seed_workspace() {
  seed=${SEED_DIR:-/app/seed}
  ws=${AGENT_WORKSPACE:-/data/workspace}
  [ -d "$seed" ] || return 0
  mkdir -p "$ws"
  cp "$seed/CLAUDE.md" "$ws/"
  rm -rf "$ws/shared" && cp -r "$seed/shared" "$ws/shared"
  for dir in "$seed"/agents/*/; do
    name=$(basename "$dir")
    mkdir -p "$ws/agents/$name/knowledge" "$ws/agents/$name/log"
    cp "$dir/AGENT.md" "$ws/agents/$name/AGENT.md"
    cp -rn "$dir/knowledge/." "$ws/agents/$name/knowledge/"
    [ -f "$ws/agents/$name/proposals.md" ] || cp "$dir/proposals.md" "$ws/agents/$name/proposals.md"
  done
}

if [ "$(id -u)" = "0" ]; then
  seed_workspace
  # Fly mounts volumes owned by root.
  [ -d /data ] && chown -R 1000:1000 /data 2>/dev/null || true
  exec env HOME=/home/agent setpriv --reuid=1000 --regid=1000 --init-groups "$@"
fi
exec "$@"
