#!/bin/sh
# Runs on corral-pi in the `widget-relay` container (host network). Every INTERVAL seconds it reads
# each app's widget feed locally and pushes it to the Cloudflare relay. Outbound only.
# Env: RELAY_URL, PUSH_KEY, HOOPS_KEY, INTERVAL (default 300).
INTERVAL=${INTERVAL:-300}
push() {  # push <feed> <local url>
  body=$(curl -fsS -m 60 "$2") || { echo "$(date -u +%FT%TZ) $1: local feed failed"; return; }
  printf '%s' "$body" | curl -fsS -m 30 -X POST -H "X-Push-Key: $PUSH_KEY" -H "content-type: application/json" \
    --data-binary @- "$RELAY_URL/push/$1" >/dev/null || echo "$(date -u +%FT%TZ) $1: relay push failed"
}
while true; do
  push hoops "http://127.0.0.1:4810/api/widget?key=$HOOPS_KEY"
  push pd "http://127.0.0.1:4816/api/widget"
  sleep "$INTERVAL"
done
