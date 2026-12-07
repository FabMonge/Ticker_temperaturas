# Ticker de temperaturas · ECData (El Comercio)

Franja para la portada de elcomercio.pe con la temperatura actual de 10 regiones del Perú, con datos de SENAMHI. El script trae el horario incorporado: una vez arrancado, captura solo cada 20 minutos y guarda todo lo que recolecta.

## Archivos

| Archivo | Qué es |
|---|---|
| `captura_ticker.py` | El script: consulta a SENAMHI y genera `ticker.json` |
| `ticker.html` | El ticker (HTML, CSS y JavaScript): lee `ticker.json` y lo muestra |
| `ejemplo/` | El ticker funcionando con datos reales del 7 de diciembre de 2026, 01:22 h |
| `ticker-en-portada-elcomercio.html` | Vista previa del ticker sobre la portada del 3 de diciembre (escritorio y celular) |

## Cómo funciona

```
SENAMHI (archivo del mapa de temperatura)
   │  1 consulta cada 20 minutos
   ▼
captura_ticker.py  (servidor de El Comercio)
   │  escribe ticker.json + historico/AAAA-MM-DD.csv + captura.log
   ▼
ticker.json  (publicado en una ruta pública)
   │  el ticker lo relee cada 5 minutos
   ▼
Ticker en la portada, debajo del menú
```

La página del lector nunca consulta a SENAMHI: solo lee `ticker.json`. Si el script falla, la portada sigue mostrando el último dato con su hora.

## Instalación

Requisitos: Python 3.8 o superior (solo biblioteca estándar, no hay que instalar paquetes) y salida HTTPS a `www.senamhi.gob.pe`. No necesita clave ni IP fija.

1. Copiar `captura_ticker.py` al servidor.
2. Probar una captura: `python3 captura_ticker.py --una-vez --salida /ruta/de/salida`
   - Debe terminar con código 0 y dejar `ticker.json` en esa carpeta.
   - En `captura.log` debe aparecer `OK: 2xx estaciones`, sin regiones "sin dato".
3. Dejarlo corriendo: `python3 captura_ticker.py --salida /ruta/de/salida`
   - Queda activo y captura solo a las hh:02, hh:22 y hh:42, todo el día.
   - Si una captura falla, lo anota en el log y sigue con la siguiente.
   - Para que vuelva a arrancar si el servidor se reinicia, conviene dejarlo como servicio (systemd en Linux, o una tarea "al iniciar el sistema" en Windows).
4. Publicar la carpeta de salida donde el sitio pueda leerla y poner esa ruta en la variable `RAIZ` de `ticker.html`.
5. Insertar el `<style>`, el `<div class="ec-temp">` y el `<script>` de `ticker.html` en la plantilla de la portada, debajo del menú. Las clases empiezan con `ec-temp` para no chocar con las del sitio.

Prueba realizada el 7 de diciembre de 2026 desde una PC de ECData (Windows, Python 3.14): 235 estaciones leídas, las 10 regiones con dato, código de salida 0, en 2 segundos. Falta confirmar que la red del servidor llega a SENAMHI; el paso 2 lo comprueba.

## Opciones del script

| Opción | Uso |
|---|---|
| (sin opciones) | Queda corriendo y captura cada 20 minutos (`INTERVALO_MINUTOS` en el script) |
| `--salida /ruta` | Carpeta donde escribe los archivos (por defecto, la del script) |
| `--cada 30` | Cambia la frecuencia (en minutos). No conviene bajar de 20: cada estación cambia como máximo una vez por hora |
| `--una-vez` | Una sola captura y termina: código de salida `0` si salió bien, `1` si falló |

Para revisar que está vivo: en `captura.log` debe aparecer una línea cada 20 minutos. Más de 1 hora sin línea nueva o con 3 `ERROR` seguidos = revisar.

## Archivos que genera

| Archivo | Contenido |
|---|---|
| `ticker.json` | Lo que lee el ticker. Se reemplaza completo en cada corrida (escritura atómica) |
| `ticker_data.js` | Lo mismo, para abrir `ticker.html` sin servidor |
| `historico/AAAA-MM-DD.csv` | Todas las estaciones en cada captura (~1,7 MB al día) |
| `captura.log` | Una línea por corrida: OK o ERROR |

Ejemplo de `ticker.json`:

```json
{
 "actualizado": "2026-12-07T01:22-05:00",
 "fuente": "SENAMHI",
 "regiones": [
  {"region": "Tumbes", "temp": 27.1, "estacion": "CAMPAMENTO SEDE"},
  {"region": "Lima", "temp": 25.7, "estacion": "CAMPO DE MARTE"}
 ]
}
```

`temp` es `null` si la estación no apareció o la lectura estaba fuera de −30 a 50 °C; el ticker no muestra esa región.

## Regiones y estaciones

Cada región usa la estación de SENAMHI más cercana a la Plaza de Armas de su capital. Se identifican por nombre y departamento (lista `TICKER` en el script).

| Región | Estación | Departamento | Distancia al centro |
|---|---|---|---|
| Tumbes | CAMPAMENTO SEDE | TUMBES | 3 km |
| Piura | PIURA | PIURA | 1,3 km |
| La Libertad | CASAGRANDE | LA LIBERTAD | 44 km |
| Lambayeque | CHICLAYO | LAMBAYEQUE | 2,1 km |
| Lima | CAMPO DE MARTE | LIMA | 2,7 km |
| Ica | BETA SANTIAGO | ICA | 20 km |
| Arequipa | AREQUIPA UV | AREQUIPA | 1,7 km |
| Cusco | CALCA | CUSCO | 20,5 km |
| Loreto | AMAZONAS | LORETO | 1,7 km |
| Cajamarca | UNC CAJAMARCA | CAJAMARCA | 2,9 km |

## La fuente y sus límites

`POST https://www.senamhi.gob.pe/mapas/mapa-monitoreo-temp/include/puntos-temperatura-actual-ms.php` con `dpto=` vacío. Es el archivo que alimenta el [mapa de monitoreo de temperatura de SENAMHI](https://www.senamhi.gob.pe/?p=monitoreo-de-temperatura).

- No es un servicio de datos publicado: SENAMHI puede cambiarlo sin aviso. Se consulta con moderación (una vez cada 20 minutos) y el script se identifica con un nombre propio.
- No trae código de estación ni hora de medición. La hora del ticker es la de nuestra captura.
- Cada estación se actualiza como máximo una vez por hora.

## Qué pasa si algo falla

| Caso | Script | Lo que ve el lector |
|---|---|---|
| SENAMHI no responde o cambia el formato | No toca `ticker.json`, anota ERROR, código 1 | El último ticker, con su hora |
| Falta una estación o la lectura es imposible | `temp: null`, anota "sin dato" | El ticker sin esa región |
| Ninguna región con dato | Todas en `null` | El ticker se oculta |
