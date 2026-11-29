#!/usr/bin/env bash
# Generate HTTP load so that the Grafana panels move.
#
#   scripts/last-erzeugen.sh                          # 200 rounds against localhost:8000
#   scripts/last-erzeugen.sh http://localhost:30080 500
#
# Mix: normal requests for all cities (served from the 15-minute cache, so the
# external weather API is called at most once per city), plus deliberate 404s
# and 400s so the request-rate panel shows several status codes.
set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"
ROUNDS="${2:-200}"
CITIES=(chur davos st-moritz zuerich bern basel lugano)

echo "Generating load against ${BASE_URL} for ${ROUNDS} rounds (Ctrl+C to stop)..."
for i in $(seq 1 "${ROUNDS}"); do
  city="${CITIES[$(( i % ${#CITIES[@]} ))]}"
  curl -s -o /dev/null "${BASE_URL}/api/weather?city=${city}"
  curl -s -o /dev/null "${BASE_URL}/api/forecast?city=${city}&days=3"
  curl -s -o /dev/null "${BASE_URL}/health"
  (( i % 5 == 0 ))  && curl -s -o /dev/null "${BASE_URL}/api/weather?city=atlantis"   # 404
  (( i % 7 == 0 ))  && curl -s -o /dev/null "${BASE_URL}/api/forecast?days=99"        # 400
  (( i % 10 == 0 )) && curl -s -o /dev/null "${BASE_URL}/api/history?city=${city}"
  sleep 0.1
done
echo "Done. Prometheus needs one or two scrape intervals (~15-30 s) to catch up."
