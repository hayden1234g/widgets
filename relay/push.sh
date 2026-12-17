#!/bin/sh
# Runs on corral-pi in the `widget-relay` container (host network). Every INTERVAL seconds it reads
# each app's widget feed locally and pushes it to the Cloudflare relay. Outbound only.
# Env: RELAY_URL, PUSH_KEY, HOOPS_KEY, INTERVAL (default 300), ONCE=1 to push once and stop (tests).
# BAMBU_INTERVAL (default 60): the printer feed goes up this often; the other feeds every INTERVAL.
# Bambu printer (optional, skipped until HA_TOKEN is set): HA_TOKEN = a Home Assistant long-lived access
# token, HA_URL (default http://127.0.0.1:8123), BAMBU_TEMPLATE (default bambu.jinja next to this script).
INTERVAL=${INTERVAL:-300}
BAMBU_INTERVAL=${BAMBU_INTERVAL:-60}
HA_URL=${HA_URL:-http://127.0.0.1:8123}
BAMBU_TEMPLATE=${BAMBU_TEMPLATE:-$(dirname "$0")/bambu.jinja}
LAST_PIC=""

log() { echo "$(date -u +%FT%TZ) $*"; }

send() {  # send <feed>, body on stdin
  curl -fsS -m 30 -X POST -H "X-Push-Key: $PUSH_KEY" -H "content-type: application/json" \
    --data-binary @- "$RELAY_URL/push/$1" >/dev/null || log "$1: relay push failed"
}

push() {  # push <feed> <local url>
  body=$(curl -fsS -m 60 "$2") || { log "$1: local feed failed"; return; }
  printf '%s' "$body" | send "$1"
}

push_bambu() {
  [ -n "$HA_TOKEN" ] || return
  [ -f "$BAMBU_TEMPLATE" ] || { log "bambu: no $BAMBU_TEMPLATE"; return; }
  # Home Assistant renders the template (relay/bambu.jinja) into the feed JSON. The template has no
  # double quotes or backslashes, so it can go into the JSON string as is once it's on one line.
  tpl=$(tr '\n\r\t' '   ' < "$BAMBU_TEMPLATE")
  body=$(printf '{"template":"%s"}' "$tpl" | curl -fsS -m 30 -X POST -H "Authorization: Bearer $HA_TOKEN" \
    -H "content-type: application/json" --data-binary @- "$HA_URL/api/template") || { log "bambu: Home Assistant failed"; return; }
  printf '%s' "$body" | send bambu
  # The picture only goes up when it changes (new print, or the camera still once it ends).
  pic=$(printf '%s' "$body" | sed -n 's/.*"pic": *"\([^"]*\)".*/\1/p')
  ver=$(printf '%s' "$body" | sed -n 's/.*"pic_v": *"\([0-9]*\)".*/\1/p')
  [ -n "$pic" ] && [ "$pic:$ver" != "$LAST_PIC" ] || return
  curl -fsS -m 30 -H "Authorization: Bearer $HA_TOKEN" -D /tmp/bambu-pic.h -o /tmp/bambu-pic \
    "$HA_URL/api/image_proxy/$pic" || { log "bambu: picture failed"; return; }
  type=$(tr -d '\r' < /tmp/bambu-pic.h | sed -n 's/^[Cc]ontent-[Tt]ype: *\([^;]*\).*/\1/p' | tail -1)
  curl -fsS -m 30 -X POST -H "X-Push-Key: $PUSH_KEY" -H "content-type: ${type:-image/jpeg}" \
    --data-binary @/tmp/bambu-pic "$RELAY_URL/push-img/bambu" >/dev/null && LAST_PIC="$pic:$ver" \
    || log "bambu: picture push failed"
}

next_all=0
while true; do
  now=$(date +%s)
  if [ "$now" -ge "$next_all" ]; then
    push hoops "http://127.0.0.1:4810/api/widget?key=$HOOPS_KEY"
    push pd "http://127.0.0.1:4816/api/widget"
    next_all=$((now + INTERVAL))
  fi
  push_bambu
  [ -n "$ONCE" ] && break
  # without a Home Assistant token there's no printer feed, so keep the old 5-minute pace
  [ -n "$HA_TOKEN" ] && sleep "$BAMBU_INTERVAL" || sleep "$INTERVAL"
done
