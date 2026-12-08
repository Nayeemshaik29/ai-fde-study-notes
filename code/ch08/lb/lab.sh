#!/usr/bin/env bash
# Load balancing, failover, rate limiting and a gateway key check.  Run: bash code/ch08/lb/lab.sh
set -euo pipefail
cd "$(dirname "$0")"
url=http://127.0.0.1:8913
docker compose up -d >/dev/null 2>&1; sleep 3
echo "--- round robin"
for i in 1 2 3 4; do curl -s $url/; done
echo "--- stop app1: traffic moves to app2"
docker compose stop app1 >/dev/null 2>&1
for i in 1 2 3; do curl -s $url/; done
docker compose start app1 >/dev/null 2>&1; sleep 11
echo "--- rate limit: 8 quick calls"
for i in $(seq 8); do curl -s -o /dev/null -w '%{http_code} ' $url/limited; done; echo
echo "--- gateway key check"
curl -s -o /dev/null -w 'no key: %{http_code}\n' $url/partner/
curl -s -w 'with key -> ' -o /dev/null -H 'x-api-key: demo-partner-key' $url/partner/; curl -s -H 'x-api-key: demo-partner-key' $url/partner/
docker compose down >/dev/null 2>&1
