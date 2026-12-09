# Web de observaciones SatNOGS (estación 342)

Web estática que muestra los pases en FM y FMN de una estación SatNOGS, con el waterfall y el audio de cada uno.

## Cómo funciona

- `fetch_observations.py` descarga las observaciones de la API de SatNOGS Network y genera `data/observations.json`.
  La API no permite peticiones desde otros dominios (no envía CORS), por eso los datos se descargan con un script y no desde el navegador.
- `index.html` lee ese JSON. El audio (.ogg) y los waterfalls (.png) se cargan directamente desde los servidores de SatNOGS.
- `.github/workflows/update.yml` ejecuta el script y publica la web en GitHub Pages. Se lanza desde la estación al terminar cada pase (ver abajo) y, como respaldo, cada 30 minutos.
- El script es incremental: solo consulta los últimos 2 días y conserva el resto. Con `--full` vuelve a descargarlo todo.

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

## Actualizar la web al terminar cada pase

GitHub no garantiza la puntualidad de las tareas programadas, así que la estación avisa a GitHub al terminar cada observación con `station/notify_github.sh`. El script espera 3 minutos y lanza el workflow, por lo que la web se actualiza unos 5 minutos después del final del pase.

1. Crea un token en GitHub: **Settings → Developer settings → Fine-grained tokens → Generate new token**.
   - *Repository access*: solo `ea5wa/satnogs`.
   - *Permissions → Contents*: **Read and write** (es lo que exige el aviso `repository_dispatch`).
2. En la estación, copia `station/notify_github.sh` (por ejemplo a `/usr/local/bin/`), dale permisos de ejecución y guarda el token:
   ```
   sudo install -m 755 notify_github.sh /usr/local/bin/notify_github.sh
   echo 'github_pat_...' | sudo tee /etc/satnogs-github-token >/dev/null
   sudo chown satnogs /etc/satnogs-github-token && sudo chmod 600 /etc/satnogs-github-token
   ```
3. En `sudo satnogs-setup` → **Advanced** → `SATNOGS_POST_OBSERVATION_SCRIPT`, pon:
   ```
   /usr/local/bin/notify_github.sh {{ID}}
   ```
   Si ya tienes otro script de post-observación, llama a este desde el tuyo.
   Con la instalación en Docker, el script y el token deben estar dentro del contenedor (montados como volumen) y la variable va en `station.env`.

## Licencia de los datos

Los datos, audios y waterfalls son de SatNOGS Network (Libre Space Foundation), con licencia CC BY-SA 4.0. La web ya incluye la atribución en el pie.
