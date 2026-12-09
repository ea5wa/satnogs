# Web de observaciones SatNOGS (estación 342)

Web estática que muestra los pases en FM y FMN de una estación SatNOGS, con el waterfall y el audio de cada uno.

## Cómo funciona

- `fetch_observations.py` descarga las observaciones de la API de SatNOGS Network y genera `data/observations.json`.
  La API no permite peticiones desde otros dominios (no envía CORS), por eso los datos se descargan con un script y no desde el navegador.
- `index.html` lee ese JSON. El audio (.ogg) y los waterfalls (.png) se cargan directamente desde los servidores de SatNOGS.
- `.github/workflows/update.yml` vuelve a ejecutar el script cada hora y publica la web en GitHub Pages.

## Probar en local

```
python fetch_observations.py --station 342 --max 200
python -m http.server 8000
```

Abre http://localhost:8000

Opciones del script: `--station`, `--max` (pases por estado), `--status good,bad,failed`, `--modes` (por defecto `FM,FMN`; vacío = todos) y `--max-pages`.

## Publicar en GitHub Pages

1. Sube esta carpeta a un repositorio nuevo de GitHub (rama `main`).
2. En **Settings → Pages**, en *Source*, elige **GitHub Actions**.
3. En **Actions**, ejecuta el workflow *Actualizar observaciones y publicar* (o espera a la siguiente hora).

## Licencia de los datos

Los datos, audios y waterfalls son de SatNOGS Network (Libre Space Foundation), con licencia CC BY-SA 4.0. La web ya incluye la atribución en el pie.
