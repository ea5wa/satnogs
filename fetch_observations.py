#!/usr/bin/env python3
"""Descarga las observaciones de una estación SatNOGS y genera data/observations.json.

Uso:
    python fetch_observations.py                 # estación 342, últimos ~200 pases FM/FMN buenos
    python fetch_observations.py --station 342 --max 400 --status good,bad --modes FM,FMN,AFSK

Solo usa la biblioteca estándar de Python.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

API = "https://network.satnogs.org/api/observations/"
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
            raise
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--station", type=int, default=342)
    ap.add_argument("--max", type=int, default=200, help="máximo de observaciones a guardar")
    ap.add_argument("--modes", default="FM,FMN", help="modos a incluir, separados por comas; vacío = todos")
    ap.add_argument("--max-pages", type=int, default=60, help="límite de páginas de la API por estado")
    ap.add_argument("--status", default="good", help="estados separados por comas: good,bad,failed,unknown")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "observations.json"))
    args = ap.parse_args()

    modes = {m.strip().upper() for m in args.modes.split(",") if m.strip()}
    obs, station = [], None
    for status in args.status.split(","):
        pages = 0
        url = API + "?" + urllib.parse.urlencode({"ground_station": args.station, "status": status.strip(), "format": "json"})
        while url and pages < args.max_pages and len([o for o in obs if o["status"] == status]) < args.max:
            pages += 1
            page, link = get(url)
            if not page:
                break
            if station is None:
                p = page[0]
                station = {"id": args.station, "name": p.get("station_name"), "lat": p.get("station_lat"),
                           "lng": p.get("station_lng"), "alt": p.get("station_alt")}
            obs.extend(slim(o) for o in page
                       if not modes or (o.get("transmitter_mode") or "").upper() in modes)
            url = next_url(link)
            time.sleep(1.5)  # ser amables con la API

    obs.sort(key=lambda o: o["start"], reverse=True)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    data = {"generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "station": station, "observations": obs}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(obs)} observaciones guardadas en {args.out}")


if __name__ == "__main__":
    main()
