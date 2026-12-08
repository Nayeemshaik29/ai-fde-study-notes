#!/usr/bin/env bash
# Build, run, inspect, persist, push and pull. Everything stays on your machine.
# Run from code/ch05:  bash lab.sh
set -euo pipefail
export DB_PASSWORD=${DB_PASSWORD:-$(openssl rand -hex 12)}
say() { echo "--- $*"; }

say "build and start"
docker compose up -d --build --wait >/dev/null 2>&1
docker compose ps --format '{{.Service}}: {{.State}} ({{.Health}})'
say "call the API twice"
curl -s -X POST http://127.0.0.1:8912/visits; echo
curl -s -X POST http://127.0.0.1:8912/visits; echo
say "remove containers, keep the volume, start again"
docker compose down >/dev/null 2>&1
docker compose up -d --wait >/dev/null 2>&1
curl -s -X POST http://127.0.0.1:8912/visits; echo
say "service name resolves inside the network"
docker compose exec -T api python -c 'import socket;print("db ->", "resolved" if socket.gethostbyname("db") else "no")'
say "runs as non-root"
docker compose exec -T api id -u
say "push to and pull from a throwaway local registry"
docker run -d --name fdenotes-registry -p 127.0.0.1:5001:5000 registry:2 >/dev/null
sleep 2
docker tag fdenotes/visits:1.0 localhost:5001/visits:1.0
docker push localhost:5001/visits:1.0 | tail -1 | sed 's/sha256:[0-9a-f]*/sha256:<digest>/'
docker image rm localhost:5001/visits:1.0 >/dev/null
docker pull localhost:5001/visits:1.0 | tail -1
say "cleanup (only what this lab created)"
docker rm -f fdenotes-registry >/dev/null
docker image rm localhost:5001/visits:1.0 >/dev/null
docker compose down -v >/dev/null 2>&1
echo done
