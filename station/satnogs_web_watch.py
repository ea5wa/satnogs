#!/usr/bin/env python3
"""Vigilante para la Raspberry de la estación (fuera de Docker, lanzado por cron cada 2 minutos).

Consulta SatNOGS y, si hay un pase nuevo de la estación en los modos indicados (FM y FMN por
defecto) con el audio y el waterfall ya subidos, pide a GitHub que actualice la web.
No depende de satnogs-client ni de su contenedor. Solo usa la biblioteca estándar de Python.

/etc/cron.d/satnogs-web:
    */2 * * * * root /usr/bin/python3 /usr/local/bin/satnogs_web_watch.py

Variables opcionales:
    GITHUB_TOKEN_FILE  token de GitHub (por defecto /etc/satnogs-github-token)
    WATCH_STATE        archivo con los pases ya avisados (por defecto /var/lib/satnogs-web-watch.json)
    WATCH_LOG          registro (por defecto /var/log/satnogs-web-watch.log)
    WATCH_MODES        modos, separados por comas (por defecto FM,FMN; vacío = todos)
    WATCH_STATION      estación (por defecto 342)
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

REPO = "ea5wa/satnogs"
STATION = os.environ.get("WATCH_STATION", "342")
TOKEN_FILE = os.environ.get("GITHUB_TOKEN_FILE", "/etc/satnogs-github-token")
STATE = os.environ.get("WATCH_STATE", "/var/lib/satnogs-web-watch.json")
LOG = os.environ.get("WATCH_LOG", "/var/log/satnogs-web-watch.log")
MODES = {m.strip().upper() for m in os.environ.get("WATCH_MODES", "FM,FMN").split(",") if m.strip()}
RECENT = 6 * 3600  # solo se miran pases terminados en las últimas 6 horas
UA = "satnogs-web-watch"


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())} UTC {msg}"
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    print(line, file=sys.stderr)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def ready_passes():
    """IDs de pases recientes, en los modos elegidos, con audio y waterfall ya subidos."""
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - RECENT))
    ids = {}
    for status in ("good", "unknown"):  # recién terminados pueden estar aún sin validar
        url = "https://network.satnogs.org/api/observations/?" + urllib.parse.urlencode(
            {"ground_station": STATION, "status": status, "format": "json"})
        for o in get(url):
            mode = (o.get("transmitter_mode") or "").upper()
            if o["end"] >= since and o.get("payload") and o.get("waterfall") and (not MODES or mode in MODES):
                ids[str(o["id"])] = f"{(o.get('tle0') or '')[2:].strip()} {mode}"
    return ids


def notify(new_ids, token):
    body = json.dumps({"event_type": "observacion", "client_payload": {"id": ",".join(new_ids)}}).encode()
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/dispatches", data=body, method="POST",
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status


def main():
    try:
        with open(STATE, encoding="utf-8") as f:
            seen = json.load(f)
    except (OSError, ValueError):
        seen = []
    try:
        ready = ready_passes()
    except Exception as e:
        log(f"error consultando SatNOGS: {e}")
        return 1
    new = [i for i in ready if i not in seen]
    if not new:
        return 0
    try:
        with open(TOKEN_FILE, encoding="utf-8") as f:
            token = f.read().strip()
        status = notify(new, token)
    except Exception as e:
        log(f"error avisando a GitHub ({', '.join(new)}): {e}")
        return 1  # no se guarda el estado: se reintenta en la siguiente ejecución
    log(f"aviso enviado (HTTP {status}): " + "; ".join(f"{i} {ready[i]}" for i in new))
    seen = (seen + new)[-200:]
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(seen, f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
