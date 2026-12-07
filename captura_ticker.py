"""
Captura del ticker de temperaturas - ECData (El Comercio)
Fuente: archivo que alimenta el mapa de monitoreo de temperatura de SENAMHI
        https://www.senamhi.gob.pe/?p=monitoreo-de-temperatura

Qué hace en cada vuelta (1 sola consulta para todo el país):
  - Pide la temperatura actual de todas las estaciones.
  - Toma la estación elegida para cada región del ticker.
  - Escribe ticker.json (para el servidor) y ticker_data.js (para abrir ticker.html
    directamente desde la carpeta, sin servidor).
  - Guarda todas las estaciones en historico/AAAA-MM-DD.csv (para el dashboard).
Si la consulta falla, deja el último ticker.json tal cual y lo anota en captura.log.

Uso:
    python captura_ticker.py                      -> una captura (para cron / Programador de tareas)
    python captura_ticker.py --salida /ruta/web   -> escribe los archivos en esa carpeta
    python captura_ticker.py --cada 20            -> captura cada 20 minutos sin parar (pruebas)
Código de salida: 0 si la captura salió bien, 1 si falló (sirve para monitoreo).
No necesita instalar nada (Python 3.8+, solo biblioteca estándar).
"""

import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

URL = "https://www.senamhi.gob.pe/mapas/mapa-monitoreo-temp/include/puntos-temperatura-actual-ms.php"
USER_AGENT = "ECData-ElComercio-ticker-temperaturas/1.0"
CARPETA = Path(__file__).resolve().parent   # se reemplaza con --salida
TEMP_MIN, TEMP_MAX = -30.0, 50.0            # fuera de este rango, la lectura se descarta
HORA_PERU = timezone(timedelta(hours=-5))

# Orden del ticker: (región que se muestra, estación SENAMHI, departamento en SENAMHI)
# La estación se identifica por nombre + departamento (el archivo no trae código).
TICKER = [
    ("Tumbes", "CAMPAMENTO SEDE", "TUMBES"),
    ("Piura", "PIURA", "PIURA"),
    ("La Libertad", "CASAGRANDE", "LA LIBERTAD"),
    ("Lambayeque", "CHICLAYO", "LAMBAYEQUE"),
    ("Lima", "CAMPO DE MARTE", "LIMA"),
    ("Ica", "BETA SANTIAGO", "ICA"),
    ("Arequipa", "AREQUIPA UV", "AREQUIPA"),
    ("Cusco", "CALCA", "CUSCO"),
    ("Loreto", "AMAZONAS", "LORETO"),
    ("Cajamarca", "UNC CAJAMARCA", "CAJAMARCA"),
]


def log(msg):
    linea = f"{datetime.now(HORA_PERU):%Y-%m-%d %H:%M:%S} {msg}"
    print(linea)
    with open(CARPETA / "captura.log", "a", encoding="utf-8") as f:
        f.write(linea + "\n")


def descargar():
    datos = urllib.parse.urlencode({"dpto": ""}).encode()
    req = urllib.request.Request(URL, data=datos, headers={
        "User-Agent": USER_AGENT,
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": "https://www.senamhi.gob.pe/mapas/mapa-monitoreo-temp/index-ms.php",
    })
    with urllib.request.urlopen(req, timeout=60) as r:
        estaciones = json.loads(r.read().decode("utf-8"))
    if not isinstance(estaciones, list) or not estaciones:
        raise ValueError("respuesta vacía o con formato inesperado")
    return estaciones


def armar_ticker(estaciones, capturado):
    indice = {(e.get("nomb_esta"), e.get("dep")): e for e in estaciones}
    regiones = []
    for region, nombre, dep in TICKER:
        e = indice.get((nombre, dep))
        temp = e.get("temp_esta") if e else None
        try:
            temp = round(float(temp), 1)
            if not TEMP_MIN <= temp <= TEMP_MAX:
                temp = None  # lectura imposible: se descarta
        except (TypeError, ValueError):
            temp = None  # sin dato: el ticker no muestra esta región
        regiones.append({"region": region, "temp": temp, "estacion": nombre})
    return {
        "actualizado": capturado.isoformat(timespec="minutes"),
        "fuente": "SENAMHI",
        "nota": "Hora de captura de ECData; el archivo de SENAMHI no trae la hora de medición.",
        "regiones": regiones,
    }


def escribir(ruta, texto):
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(texto, encoding="utf-8")
    tmp.replace(ruta)  # reemplazo atómico: el ticker nunca lee un archivo a medias


def guardar_historico(estaciones, capturado):
    carpeta = CARPETA / "historico"
    carpeta.mkdir(exist_ok=True)
    ruta = carpeta / f"{capturado:%Y-%m-%d}.csv"
    nuevo = not ruta.exists()
    campos = ["capturado", "nomb_esta", "dep", "prov", "dis", "dlat_esta", "dlon_esta", "alti_esta", "temp_esta"]
    with open(ruta, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        if nuevo:
            w.writeheader()
        for e in estaciones:
            w.writerow({**e, "capturado": capturado.isoformat(timespec="minutes")})


def una_captura():
    capturado = datetime.now(HORA_PERU)
    try:
        estaciones = descargar()
    except Exception as e:
        log(f"ERROR al consultar SENAMHI: {e}. Se mantiene el ticker anterior.")
        return False
    ticker = armar_ticker(estaciones, capturado)
    texto = json.dumps(ticker, ensure_ascii=False, indent=1)
    escribir(CARPETA / "ticker.json", texto)
    escribir(CARPETA / "ticker_data.js", "window.TICKER_DATA = " + texto + ";\n")
    guardar_historico(estaciones, capturado)
    faltan = [r["region"] for r in ticker["regiones"] if r["temp"] is None]
    log(f"OK: {len(estaciones)} estaciones" + (f"; sin dato: {', '.join(faltan)}" if faltan else ""))
    return True


def main():
    global CARPETA
    cada = None
    if "--cada" in sys.argv:
        cada = int(sys.argv[sys.argv.index("--cada") + 1])
    if "--salida" in sys.argv:
        CARPETA = Path(sys.argv[sys.argv.index("--salida") + 1]).resolve()
        CARPETA.mkdir(parents=True, exist_ok=True)
    while True:
        ok = una_captura()
        if not cada:
            sys.exit(0 if ok else 1)
        time.sleep(cada * 60)


if __name__ == "__main__":
    main()
