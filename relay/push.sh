#!/bin/sh
# Runs on corral-pi in the `widget-relay` container (host network). Every INTERVAL seconds it reads
# each app's widget feed locally and pushes it to the Cloudflare relay. Outbound only.
# Env: RELAY_URL, PUSH_KEY, HOOPS_KEY, INTERVAL (default 300), ONCE=1 to push once and stop (tests).
# BAMBU_INTERVAL (default 60): the printer feed goes up this often; the other feeds every INTERVAL.
# Bambu printer (optional, skipped until HA_TOKEN is set): HA_TOKEN = a Home Assistant long-lived access
# token, HA_URL (default http://127.0.0.1:8123), BAMBU_TEMPLATE (default bambu.jinja next to this script).
# Lights (also needs HA_TOKEN): every LIGHTS_POLL seconds (default 3) it picks up light taps queued at the relay
# by the lights widget and carries them out in Home Assistant, then pushes fresh light states. The states also
# go up every LIGHTS_INTERVAL seconds (default 60). The room list is in lights.jinja, downloaded from GitHub
# (LIGHTS_TEMPLATE_URL) every 10 minutes, so editing it on GitHub needs nothing on the Pi.
INTERVAL=${INTERVAL:-300}
BAMBU_INTERVAL=${BAMBU_INTERVAL:-60}
HA_URL=${HA_URL:-http://127.0.0.1:8123}
BAMBU_TEMPLATE=${BAMBU_TEMPLATE:-$(dirname "$0")/bambu.jinja}
LAST_PIC=""
LIGHTS_POLL=${LIGHTS_POLL:-3}
LIGHTS_INTERVAL=${LIGHTS_INTERVAL:-60}
LIGHTS_TEMPLATE_URL=${LIGHTS_TEMPLATE_URL:-https://raw.githubusercontent.com/hayden1234g/widgets/main/relay/lights.jinja}
LIGHTS_TEMPLATE=${LIGHTS_TEMPLATE:-${TMPDIR:-/tmp}/lights.jinja}
LIGHTS_ALL=""     # every light on the room list (",light.a,light.b,"), from the last feed: taps for others are ignored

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

ha() {  # ha <path>, JSON body on stdin
  curl -fsS -m 15 -X POST -H "Authorization: Bearer $HA_TOKEN" -H "content-type: application/json" \
    --data-binary @- "$HA_URL$1"
}

push_lights() {
  [ -s "$LIGHTS_TEMPLATE" ] || { log "lights: no template"; return; }
  tpl=$(tr '\n\r\t' '   ' < "$LIGHTS_TEMPLATE")
  body=$(printf '{"template":"%s"}' "$tpl" | ha /api/template) || { log "lights: Home Assistant failed"; return; }
  LIGHTS_ALL=$(printf '%s' "$body" | sed -n 's/.*"all": *"\([^"]*\)".*/\1/p')
  printf '%s' "$body" | send lights
}

get_lights_template() {  # newest room list from GitHub; keeps the last good copy if GitHub can't be reached
  curl -fsS -m 20 -o "$LIGHTS_TEMPLATE.new" "$LIGHTS_TEMPLATE_URL" && [ -s "$LIGHTS_TEMPLATE.new" ] \
    && mv "$LIGHTS_TEMPLATE.new" "$LIGHTS_TEMPLATE" || log "lights: template download failed"
}

listed() { case "$LIGHTS_ALL" in *",$1,"*) return 0 ;; esac; log "lights: $1 is not on the room list"; return 1; }

run_light_cmds() {  # returns 0 if it did anything
  cmds=$(curl -fsS -m 10 -H "X-Push-Key: $PUSH_KEY" "$RELAY_URL/cmd/lights") || return 1
  [ -n "$cmds" ] || return 1
  [ -n "$LIGHTS_ALL" ] || push_lights
  for c in $cmds; do
    ids=${c#?:}
    case "$c" in
      t:*) listed "$ids" && printf '{"entity_id":"%s"}' "$ids" | ha /api/services/homeassistant/toggle >/dev/null \
             || log "lights: toggle $ids failed" ;;
      o:*) list=""
           for id in $(printf '%s' "$ids" | tr ',' ' '); do listed "$id" && list="$list\"$id\","; done
           [ -n "$list" ] && printf '{"entity_id":[%s]}' "${list%,}" | ha /api/services/homeassistant/turn_off >/dev/null \
             || log "lights: all off failed" ;;
    esac
  done
  return 0
}

next_all=0; next_bambu=0; next_lights=0; next_tpl=0
while true; do
  now=$(date +%s)
  if [ "$now" -ge "$next_all" ]; then
    push hoops "http://127.0.0.1:4810/api/widget?key=$HOOPS_KEY"
    push pd "http://127.0.0.1:4816/api/widget"
    next_all=$((now + INTERVAL))
  fi
  if [ -n "$HA_TOKEN" ]; then
    [ "$now" -ge "$next_bambu" ] && { push_bambu; next_bambu=$((now + BAMBU_INTERVAL)); }
    [ "$now" -ge "$next_tpl" ] && { get_lights_template; next_tpl=$((now + 600)); }
    if run_light_cmds; then
      sleep 1   # give the lights a moment to report their new state
      next_lights=0
    fi
    [ "$(date +%s)" -ge "$next_lights" ] && { push_lights; next_lights=$(($(date +%s) + LIGHTS_INTERVAL)); }
  fi
  [ -n "$ONCE" ] && break
  # without a Home Assistant token there's no printer or lights feed, so keep the old 5-minute pace
  [ -n "$HA_TOKEN" ] && sleep "$LIGHTS_POLL" || sleep "$INTERVAL"
done
