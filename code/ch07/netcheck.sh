#!/usr/bin/env bash
# Layer-by-layer check of a connection: name -> port -> TLS/HTTP.  Usage: bash netcheck.sh host
set -uo pipefail
host=${1:-example.com}
echo "1) DNS";  dig +short "$host" A | head -3
echo "2) TCP";  nc -z -w 5 "$host" 443 && echo "port 443 open" || echo "cannot connect"
echo "3) HTTP"; curl -sS -o /dev/null -w 'status=%{http_code} tls_verify=%{ssl_verify_result} total=%{time_total}s\n' "https://$host/"
