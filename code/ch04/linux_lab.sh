#!/usr/bin/env bash
# Log investigation with standard tools. Works on Linux and macOS.
# Run: bash code/ch04/linux_lab.sh
set -euo pipefail
dir=$(mktemp -d); cd "$dir"
cat > access.log <<'LOG'
10.0.0.5 GET /api/orders 200 35
10.0.0.5 GET /api/orders 200 41
10.0.0.9 POST /token 401 12
10.0.0.9 POST /token 401 11
10.0.0.9 POST /token 401 13
10.0.0.7 GET /api/orders 500 2900
10.0.0.7 GET /api/answer 504 30000
LOG
echo "--- errors";            grep -E ' (4|5)[0-9]{2} ' access.log
echo "--- status counts";     awk '{print $4}' access.log | sort | uniq -c | sort -rn
echo "--- failed logins by IP"; awk '$4==401 {print $1}' access.log | sort | uniq -c
echo "--- slowest";           sort -k5 -n -r access.log | head -2
echo "--- permissions";       touch secret.env; chmod 600 secret.env; ls -l secret.env | awk '{print $1, $NF}'
rm -rf "$dir"
