#!/usr/bin/env bash
# Build a self-contained folder to deploy.  Usage: ./package.sh foundry|bedrock
set -euo pipefail
cd "$(dirname "$0")"
target="${1:?usage: ./package.sh foundry|bedrock}"
[[ "$target" == foundry || "$target" == bedrock ]] || { echo "unknown target" >&2; exit 1; }
out="dist/$target"
mkdir -p "$out/support" "$out/policies"
cp "$target"/* "$out/"
cp core.py "$out/"
cp ../project2/support/{__init__,audit,db,service}.py "$out/support/"
cp ../project2/policies/*.md "$out/policies/"
echo "ready: $out"
