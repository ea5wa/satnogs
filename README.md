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

GitHub no garantiza la puntualidad de las tareas programadas, así que la Raspberry de la estación vigila SatNOGS con `station/satnogs_web_watch.py`, lanzado por cron cada 2 minutos. Cuando hay un pase FM o FMN nuevo con el audio y el waterfall subidos, avisa a GitHub y el workflow publica la web en 1 o 2 minutos. No depende de satnogs-client ni de su contenedor Docker.

### 1. Token de GitHub

**Settings → Developer settings → Fine-grained tokens**: acceso solo a `ea5wa/satnogs`, permiso **Contents: Read and write**.

### 2. Instalación en la Raspberry (fuera de Docker)

```
sudo curl -fsSLo /usr/local/bin/satnogs_web_watch.py https://raw.githubusercontent.com/ea5wa/satnogs/main/station/satnogs_web_watch.py
sudo nano /etc/satnogs-github-token          # pegar el token, guardar
sudo chmod 600 /etc/satnogs-github-token
echo '*/2 * * * * root /usr/bin/python3 /usr/local/bin/satnogs_web_watch.py' | sudo tee /etc/cron.d/satnogs-web
```

### 3. Probarlo

```
sudo python3 /usr/local/bin/satnogs_web_watch.py; sudo cat /var/log/satnogs-web-watch.log
```

Si hay pases FM/FMN en las últimas 6 horas, avisa de ellos (`aviso enviado (HTTP 204)`); si no, no escribe nada. Cada aviso queda en `/var/log/satnogs-web-watch.log` y en la pestaña **Actions** aparece una ejecución `repository_dispatch`.

## Licencia de los datos

Los datos, audios y waterfalls son de SatNOGS Network (Libre Space Foundation), con licencia CC BY-SA 4.0. La web ya incluye la atribución en el pie.
