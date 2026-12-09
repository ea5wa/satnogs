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

GitHub no garantiza la puntualidad de las tareas programadas, así que la estación avisa a GitHub al terminar cada observación con `station/notify_github.py`. El script consulta SatNOGS cada 30 segundos hasta que el audio y el waterfall de ese pase están subidos, y entonces lanza el workflow, que publica la web en 1 o 2 minutos. Solo avisa en los pases FM y FMN (variable `NOTIFY_MODES`). Solo usa Python estándar, que ya está en la imagen de satnogs-client.

### 1. Crear el token

En GitHub: **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
- *Repository access*: **Only select repositories** → `ea5wa/satnogs`.
- *Permissions → Repository permissions → Contents*: **Read and write**.

### 2. Copiar el script y el token a la estación

```
sudo curl -fsSLo /usr/local/bin/notify_github.py https://raw.githubusercontent.com/ea5wa/satnogs/main/station/notify_github.py
sudo chmod 755 /usr/local/bin/notify_github.py
echo 'github_pat_...' | sudo tee /etc/satnogs-github-token >/dev/null
sudo chmod 644 /etc/satnogs-github-token
```

### 3. Configurarlo en satnogs-setup

`sudo satnogs-setup` → **Advanced** → `SATNOGS_POST_OBSERVATION_SCRIPT`:

```
env GITHUB_TOKEN_FILE=/etc/satnogs-github-token /usr/local/bin/notify_github.py {{ID}}
```

Guarda y aplica la configuración. Si ya tenías un script de post-observación, llama a este desde el tuyo.

### 4. Probarlo

Sin esperar a un pase (lanza una actualización en unos segundos):

```
NOTIFY_DELAY=0 GITHUB_TOKEN_FILE=/etc/satnogs-github-token /usr/local/bin/notify_github.py prueba
```

Debe mostrar `aviso enviado (HTTP 204)`. Tras el siguiente pase, en la pestaña **Actions** del repositorio debe aparecer una ejecución `repository_dispatch` unos 3 minutos después del final.

**Con satnogs-client en Docker:** el script se ejecuta dentro del contenedor, así que `/usr/local/bin/notify_github.py` y `/etc/satnogs-github-token` tienen que existir también ahí. Si tras un pase no aparece ninguna ejecución en Actions, compruébalo con `docker ps` (nombre del contenedor del cliente) y `docker exec NOMBRE ls -l /usr/local/bin/notify_github.py /etc/satnogs-github-token`. Si no están, copia los dos archivos a una carpeta que el contenedor vea y usa esas rutas en `SATNOGS_POST_OBSERVATION_SCRIPT`.

## Licencia de los datos

Los datos, audios y waterfalls son de SatNOGS Network (Libre Space Foundation), con licencia CC BY-SA 4.0. La web ya incluye la atribución en el pie.
