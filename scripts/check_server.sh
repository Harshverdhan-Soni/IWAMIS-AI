#!/usr/bin/env bash
# IWAMIS-AI — READ-ONLY preflight on the shared server. Changes nothing.
# Run from the repo root:  bash scripts/check_server.sh
echo "== Containers (SAHAYAK must stay untouched) =="; docker ps --format '{{.Names}}\t{{.Ports}}\t{{.Status}}'
echo; echo "== IWAMIS ports 5440 / 8010 / 3010 =="
for p in 5440 8010 3010; do ss -ltn | grep -q ":$p\b" && echo "  $p IN USE  <-- stop, tell the team" || echo "  $p free"; done
echo; echo "== Existing iwamis volumes/containers =="; docker volume ls | grep -i iwamis || echo "  none"; docker ps -a | grep -i iwamis || echo "  none"
echo; echo "== Disk (DB goes on /home; root disk must keep headroom) =="; df -h "$HOME" / 2>/dev/null
echo "Docker root dir: $(docker info --format '{{.DockerRootDir}}' 2>/dev/null)"
echo; echo "== RAM / CPU =="; free -g; nproc
echo; echo "== Ollama models (shared, read-only check) =="; curl -fsS http://localhost:11434/api/tags 2>/dev/null | python3 -c 'import sys,json;[print("  ",m["name"]) for m in json.load(sys.stdin)["models"]]' || echo "  ollama not reachable"
echo; echo "== Dump present? =="; ls -lh "${IWAMIS_DUMP_DIR:-$HOME/iwamis-data}" 2>/dev/null || echo "  not found"
