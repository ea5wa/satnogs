#!/usr/bin/env python3
"""Script de post-observación para satnogs-client (funciona dentro del contenedor Docker).

Al terminar cada pase, consulta SatNOGS cada 30 s hasta que el audio y el waterfall de ese
pase estén subidos y, entonces, pide a GitHub que actualice la web. Solo avisa en los modos
indicados (por defecto FM y FMN). Solo usa la biblioteca estándar de Python.

En satnogs-setup → Advanced → SATNOGS_POST_OBSERVATION_SCRIPT:
    env GITHUB_TOKEN_FILE=/opt/satnogs-non-free/ea5wa/github-token python3 /opt/satnogs-non-free/ea5wa/notify_github.py {{ID}}

Variables opcionales:
    GITHUB_TOKEN_FILE  ruta del token (por defecto /run/secrets/github-token)
    NOTIFY_MODES       modos que generan aviso, separados por comas (por defecto FM,FMN; vacío = todos)
    NOTIFY_MAX_WAIT    segundos máximos esperando al audio y al waterfall (por defecto 1200)
    NOTIFY_EXTRA       segundos extra tras estar subidos, antes de avisar (por defecto 20)
    NOTIFY_DELAY=0     avisar ya, sin consultar SatNOGS (para pruebas)
"""
import json
import os
import sys
import time
import urllib.request

REPO = "ea5wa/satnogs"
API = "https://network.satnogs.org/api/observations/{}/?format=json"
UA = "satnogs-notify"


LOG_PATHS = [os.environ.get("NOTIFY_LOG", ""),
             os.path.join(os.path.dirname(os.path.abspath(__file__)), "notify.log"),
             "/tmp/notify_github.log"]


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())} UTC notify_github: {msg}"
    print(line, file=sys.stderr, flush=True)
    for path in LOG_PATHS:  # registro en archivo: lo que se escribe en pantalla satnogs-client lo descarta
        if not path:
            continue
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            return
        except OSError:
            continue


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


def observation(obs_id):
    req = urllib.request.Request(API.format(obs_id), headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def wait_until_uploaded(obs_id, modes, max_wait):
    """Devuelve True cuando el pase tiene audio y waterfall; False si no interesa o se agota el tiempo."""
    deadline = time.time() + max_wait
    while time.time() < deadline:
        try:
            o = observation(obs_id)
            mode = (o.get("transmitter_mode") or "").upper()
            if modes and mode not in modes:
                log(f"obs {obs_id}: modo {mode or '?'}, no se publica")
                return False
            if o.get("payload") and o.get("waterfall"):
                log(f"obs {obs_id}: audio y waterfall subidos")
                return True
        except Exception as e:  # red caída, 404 mientras se registra...: seguir intentando
            log(f"obs {obs_id}: consultando SatNOGS ({e})")
        time.sleep(30)
    log(f"obs {obs_id}: el audio o el waterfall no llegaron en {max_wait} s; aviso igualmente")
    return True


def notify(obs_id, tok):
    body = json.dumps({"event_type": "observacion", "client_payload": {"id": obs_id}}).encode()
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/dispatches", data=body, method="POST",
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {tok}", "User-Agent": UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                log(f"obs {obs_id}: aviso enviado (HTTP {r.status})")
                return
        except Exception as e:
            log(f"obs {obs_id}: error {e}")
            time.sleep(30)


def main():
    obs_id = sys.argv[1] if len(sys.argv) > 1 else ""
    log(f"obs {obs_id}: inicio (argumentos: {sys.argv[1:]})")
    tok = token()
    if not tok:
        return
    if os.environ.get("NOTIFY_DELAY") == "0":  # prueba: avisar ya
        notify(obs_id, tok)
        return
    modes = {m.strip().upper() for m in os.environ.get("NOTIFY_MODES", "FM,FMN").split(",") if m.strip()}
    max_wait = int(os.environ.get("NOTIFY_MAX_WAIT", "1200"))
    extra = int(os.environ.get("NOTIFY_EXTRA", "20"))
    # Seguir en segundo plano para no retrasar a satnogs-client
    if os.fork() > 0:
        return
    os.setsid()
    if wait_until_uploaded(obs_id, modes, max_wait):
        time.sleep(extra)
        notify(obs_id, tok)


if __name__ == "__main__":
    main()
