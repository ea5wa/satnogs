#!/usr/bin/env python3
"""Script de post-observación para satnogs-client (funciona dentro del contenedor Docker).

Al terminar cada pase espera unos minutos (a que el audio y el waterfall se suban a SatNOGS)
y pide a GitHub que actualice la web. Solo usa la biblioteca estándar de Python, que ya
está en la imagen de satnogs-client.

En station.env:
    SATNOGS_POST_OBSERVATION_SCRIPT=/usr/local/bin/notify_github.py {{ID}}

Variables opcionales:
    GITHUB_TOKEN_FILE  ruta del token (por defecto /run/secrets/github-token)
    NOTIFY_DELAY       segundos de espera antes de avisar (por defecto 180)
"""
import json
import os
import sys
import time
import urllib.request

REPO = "ea5wa/satnogs"


def log(msg):
    print(f"notify_github: {msg}", file=sys.stderr, flush=True)


def token():
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"].strip()
    path = os.environ.get("GITHUB_TOKEN_FILE", "/run/secrets/github-token")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError as e:
        log(f"no se puede leer el token ({e})")
        return None


def notify(obs_id, tok):
    body = json.dumps({"event_type": "observacion", "client_payload": {"id": obs_id}}).encode()
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/dispatches", data=body, method="POST",
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {tok}",
                 "User-Agent": "satnogs-notify"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                log(f"obs {obs_id}: aviso enviado (HTTP {r.status})")
                return
        except Exception as e:  # red caída, 5xx...: reintentar
            log(f"obs {obs_id}: error {e}")
            time.sleep(30)


def main():
    obs_id = sys.argv[1] if len(sys.argv) > 1 else ""
    tok = token()
    if not tok:
        return
    delay = int(os.environ.get("NOTIFY_DELAY", "180"))
    # Continuar en segundo plano para no retrasar a satnogs-client
    if delay > 0 and os.fork() > 0:
        return
    if delay > 0:
        os.setsid()
        time.sleep(delay)
    notify(obs_id, tok)


if __name__ == "__main__":
    main()
