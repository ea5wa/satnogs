#!/bin/sh
# Script de post-observación para satnogs-client.
# Al terminar cada pase, espera unos minutos (a que el audio y el waterfall se suban a SatNOGS)
# y pide a GitHub que actualice la web.
#
# Configuración en la estación (satnogs-setup → Advanced → POST_OBSERVATION_SCRIPT, o
# SATNOGS_POST_OBSERVATION_SCRIPT en station.env si usas Docker):
#     /ruta/a/notify_github.sh {{ID}}
#
# El token va en un archivo aparte, legible solo por el usuario de satnogs:
#     echo 'github_pat_xxx' | sudo tee /etc/satnogs-github-token >/dev/null
#     sudo chown satnogs /etc/satnogs-github-token && sudo chmod 600 /etc/satnogs-github-token

TOKEN_FILE="${GITHUB_TOKEN_FILE:-/etc/satnogs-github-token}"
REPO="ea5wa/satnogs"
DELAY="${NOTIFY_DELAY:-180}"   # segundos de espera; el workflow tarda ~1-2 min más en publicar
OBS_ID="${1:-}"

[ -r "$TOKEN_FILE" ] || { echo "notify_github: falta $TOKEN_FILE" >&2; exit 0; }

# En segundo plano, para no retrasar a satnogs-client
(
  sleep "$DELAY"
  curl -s -o /dev/null \
    -X POST "https://api.github.com/repos/$REPO/dispatches" \
    -H "Accept: application/vnd.github+json" \
    -H "Authorization: Bearer $(cat "$TOKEN_FILE")" \
    -d "{\"event_type\":\"observacion\",\"client_payload\":{\"id\":\"$OBS_ID\"}}"
) >/dev/null 2>&1 &

exit 0
