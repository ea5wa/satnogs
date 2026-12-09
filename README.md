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

GitHub no garantiza la puntualidad de las tareas programadas, así que la estación avisa a GitHub al terminar cada observación con `station/notify_github.py`. El script espera 3 minutos y lanza el workflow, por lo que la web se actualiza unos 5 minutos después del final del pase. Solo usa Python estándar, que ya está en la imagen de satnogs-client.

### 1. Crear el token

En GitHub: **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
- *Repository access*: **Only select repositories** → `ea5wa/satnogs`.
- *Permissions → Repository permissions → Contents*: **Read and write**.

### 2. Instalación con Docker

En la carpeta de la estación (donde están `docker-compose.yml` y `station.env`):

```
curl -fsSLo notify_github.py https://raw.githubusercontent.com/ea5wa/satnogs/main/station/notify_github.py
chmod 755 notify_github.py
echo 'github_pat_...' > github-token
chmod 644 github-token
```

`github-token` necesita permiso de lectura para el usuario del contenedor. Si prefieres `chmod 600`, haz además `sudo chown $(docker compose exec satnogs_client id -u) github-token`.

En `docker-compose.yml`, añade dos volúmenes al servicio de satnogs-client (normalmente `satnogs_client`):

```yaml
    volumes:
      - ./notify_github.py:/usr/local/bin/notify_github.py:ro
      - ./github-token:/run/secrets/github-token:ro
```

En `station.env`:

```
SATNOGS_POST_OBSERVATION_SCRIPT=/usr/local/bin/notify_github.py {{ID}}
```

Si ya tenías un script de post-observación, llama a este desde el tuyo. Aplica los cambios con:

```
docker compose up -d
```

Para probarlo sin esperar a un pase (lanza una actualización en unos segundos):

```
docker compose exec -e NOTIFY_DELAY=0 satnogs_client /usr/local/bin/notify_github.py prueba
```

Debe mostrar `aviso enviado (HTTP 204)`.

### Instalación clásica (sin Docker)

Copia el script a `/usr/local/bin/`, guarda el token en `/etc/satnogs-github-token` (propietario `satnogs`, permisos 600) y en `sudo satnogs-setup` → **Advanced** → `SATNOGS_POST_OBSERVATION_SCRIPT` pon:

```
env GITHUB_TOKEN_FILE=/etc/satnogs-github-token /usr/local/bin/notify_github.py {{ID}}
```

## Licencia de los datos

Los datos, audios y waterfalls son de SatNOGS Network (Libre Space Foundation), con licencia CC BY-SA 4.0. La web ya incluye la atribución en el pie.
