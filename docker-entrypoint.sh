#!/bin/sh
# Fly mounts volumes owned by root. Fix ownership, then drop to the agent user.
set -e
if [ "$(id -u)" = "0" ]; then
  [ -d /data ] && chown -R 1000:1000 /data 2>/dev/null || true
  exec env HOME=/home/agent setpriv --reuid=1000 --regid=1000 --init-groups "$@"
fi
exec "$@"
