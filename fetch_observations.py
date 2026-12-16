#!/usr/bin/env python3
"""Descarga las observaciones de una estación SatNOGS y genera data/observations.json.

Uso:
    python fetch_observations.py                 # estación 342, últimos ~200 pases FM/FMN (incremental)
    python fetch_observations.py --station 342 --max 400 --modes FM,FMN,AFSK
    python fetch_observations.py --full          # volver a descargar todo

Solo usa la biblioteca estándar de Python.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://network.satnogs.org/api/observations/"
DB_API = "https://db.satnogs.org/api/satellites/"
UA = "satnogs-station-gallery/1.0"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                link = r.headers.get("Link", "")
                return json.load(r), link
        except urllib.error.HTTPError as e:
            if e.code == 429:  # límite de peticiones: espera y reintenta
                wait = int(e.headers.get("Retry-After", "30"))
                print(f"429, esperando {wait}s", file=sys.stderr)
                time.sleep(wait)
                continue
            if e.code < 500 or attempt == 4:
                raise
            print(f"HTTP {e.code}, reintentando", file=sys.stderr)
            time.sleep(10 * (attempt + 1))
        except OSError as e:  # red caída o tiempo agotado (incluye URLError)
            if attempt == 4:
                raise
            print(f"Error de red ({e}), reintentando", file=sys.stderr)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("Demasiados reintentos")


def next_url(link_header):
    m = re.search(r'<([^>]+)>;\s*rel="next"', link_header or "")
    return m.group(1) if m else None


def slim(o):
    name = (o.get("tle0") or "").strip()
    if name.startswith("0 "):
        name = name[2:]
    return {
        "id": o["id"],
        "start": o["start"],
        "end": o["end"],
        "sat": name or f"NORAD {o.get('norad_cat_id')}",
        "norad": o.get("norad_cat_id"),
        "mode": o.get("transmitter_mode"),
        "desc": o.get("transmitter_description"),
        "freq": o.get("observation_frequency") or o.get("transmitter_downlink_low"),
        "baud": o.get("transmitter_baud"),
        "elev": round(o["max_altitude"], 1) if o.get("max_altitude") is not None else None,
        "rise_az": round(o["rise_azimuth"]) if o.get("rise_azimuth") is not None else None,
        "set_az": round(o["set_azimuth"]) if o.get("set_azimuth") is not None else None,
        "status": o.get("status"),
        "wf_status": o.get("waterfall_status"),
        "audio": o.get("payload"),
        "waterfall": o.get("waterfall"),
        "demod": [d["payload_demod"] for d in (o.get("demoddata") or []) if d.get("payload_demod")],
        "archived": o.get("archived"),
        "archive_url": o.get("archive_url"),
        "observer": o.get("observer"),
    }


def fetch(args, status, modes, stop_before=None, max_pages=None):
    """Descarga observaciones de un estado. Para al llegar a 'stop_before' (ISO) o al límite."""
    out, station, pages = [], None, 0
    url = API + "?" + urllib.parse.urlencode({"ground_station": args.station, "status": status, "format": "json"})
    while url and pages < (max_pages or args.max_pages) and len(out) < args.max:
        pages += 1
        page, link = get(url)
        if not page:
            break
        if station is None:
            p = page[0]
            station = {"id": args.station, "name": p.get("station_name"), "lat": p.get("station_lat"),
                       "lng": p.get("station_lng"), "alt": p.get("station_alt")}
        out.extend(slim(o) for o in page if not modes or (o.get("transmitter_mode") or "").upper() in modes)
        if stop_before and page[-1]["start"] < stop_before:
            break
        url = next_url(link)
        time.sleep(1)  # ser amables con la API
    return out, station


def official_names(norads, cached):
    """Nombre oficial en SatNOGS DB de cada NORAD. El nombre del TLE puede ser genérico ("OBJECT AY").

    Si la consulta falla se conserva el último nombre conocido.
    """
    names = dict(cached)
    for n in sorted(norads):
        try:
            res, _ = get(DB_API + "?" + urllib.parse.urlencode({"norad_cat_id": n, "format": "json"}))
            if res and res[0].get("name"):
                names[str(n)] = res[0]["name"]
        except Exception as e:
            print(f"SatNOGS DB, NORAD {n}: {e}", file=sys.stderr)
    return names


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--station", type=int, default=342)
    ap.add_argument("--max", type=int, default=200, help="máximo de observaciones a guardar")
    ap.add_argument("--modes", default="FM,FMN", help="modos a incluir, separados por comas; vacío = todos")
    ap.add_argument("--max-pages", type=int, default=60, help="límite de páginas de la API")
    ap.add_argument("--full", action="store_true", help="descarga todo de nuevo en lugar de solo lo reciente")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "observations.json"))
    args = ap.parse_args()
    modes = {m.strip().upper() for m in args.modes.split(",") if m.strip()}

    old = {}
    if not args.full and os.path.exists(args.out):
        with open(args.out, encoding="utf-8") as f:
            old = json.load(f)
    known = {o["id"]: o for o in old.get("observations", [])}
    now = time.time()

    # Pases validados como buenos. En modo incremental basta con los últimos 2 días
    # (por si alguno se valida o se corrige tarde).
    incremental = len(known) >= args.max // 2
    good, station = fetch(args, "good", modes, stop_before=iso(now - 2 * 86400) if incremental else None)
    # Pases recién terminados que la red aún no ha validado (status "unknown"): se muestran ya
    # y se sustituyen por la versión validada en la siguiente actualización.
    recent, st2 = fetch(args, "unknown", modes, stop_before=iso(now - 6 * 3600), max_pages=2)
    recent = [o for o in recent if o["end"] >= iso(now - 6 * 3600) and o["audio"]]

    # Quitar pendientes antiguos que ya no aparecen como "unknown" (se validaron como malos o fallidos)
    recent_ids = {o["id"] for o in recent}
    for i, o in list(known.items()):
        if o["status"] != "good" and i not in recent_ids:
            del known[i]
    for o in recent + good:  # "good" al final: tiene prioridad sobre "unknown"
        known[o["id"]] = o

    obs = sorted(known.values(), key=lambda o: o["start"], reverse=True)[:args.max]
    names = official_names({o["norad"] for o in obs if o["norad"]}, old.get("names", {}))
    for o in obs:
        o["sat"] = names.get(str(o["norad"]), o["sat"])
    station = station or st2 or old.get("station")
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    data = {"generated": iso(time.time()), "station": station, "names": names, "observations": obs}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(obs)} observaciones guardadas ({len(good)} buenas recientes, {len(recent)} pendientes de validar)")


if __name__ == "__main__":
    main()
