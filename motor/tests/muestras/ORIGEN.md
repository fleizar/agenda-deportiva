# Origen de las muestras

Recortes reales de la rama `muestras` (ejecución de Actions 48124247116, 8/12/2026), reducidos para no
guardar ficheros enteros (la página de baloncesto original pesa 2,6 MB):

- `futbolenlatv/`: solo las tablas de día de cada página, sin imágenes. En baloncesto se conservan las
  filas del Baskonia, las filas «PD» y unas pocas del Real Madrid de baloncesto (trampa de nombres).
- `espn/<liga>-<equipo>.json`: los mismos eventos, con los campos que lee el motor (se quitan logos y enlaces).
- `euroliga/games-BAS.json`: los 38 partidos del Baskonia con los campos que lee el motor.

Fecha de referencia de las pruebas: 2026-12-08T17:00:00Z. Para regenerarlas hay que lanzar `sondeo.yml`
y repetir el recorte; los datos reales cambian cada día, por eso las pruebas fijan la fecha de referencia.

## Fase 2: guía de dobleM

- `epg/guiatv.xml.gz`: recorte de la EPG real de dobleM (`guiatv.xml.gz`, generada el 8/12/2026 a las 16:47 de Madrid,
  624 canales y 82 468 programas). Conserva 112 canales y unos 2 150 programas (50 KB comprimido):
  - todos los canales de la lista blanca (`canales.yaml`) con sus programas del 8 al 11/12/2026 más cualquier
    programa que nombre a las entidades (Baskonia, Alavés, Real Madrid, Alcaraz) o a Obradoiro, de cualquier fecha;
  - los programas de canales fuera de la lista blanca que nombran a las entidades (`El Hormiguero`, `Real Madrid TV`,
    `Sky Sports 16`, `FOX SPORTS`, `DAZN Liga F`…), para probar que se descartan.
  - de cada programa solo se conservan `title` (en y es), `sub-title` (en) y `category`; se quitan descripciones, imágenes y valoraciones.
- Para la prueba con la guía entera (no se guarda en el repositorio): `AGENDA_EPG_COMPLETA=ruta/guiatv.xml.gz python -m pytest`.

## clasificaciones/ (fase 4b, recortes del sondeo del 2026-12-09, rama `muestras`)
- `espn-laliga.json`, `espn-champions.json`: `site.api.espn.com/apis/v2/sports/soccer/{esp.1,uefa.champions}/standings`, solo los campos que lee el motor.
- `espn-atp.json`: `site.api.espn.com/apis/site/v2/sports/tennis/atp/rankings` (top 150), sin enlaces ni fotos.
- `euroliga-rondas.json`, `euroliga-ronda-{12,14}.json`: feed `incrowdsports` (`rounds` y `rounds/{n}/standings`); `euroliga-ronda-16.json` es `[]` (ronda aún sin jugar, como devuelve el feed).
- `wikipedia-acb.html`: solo la tabla de clasificación de «Liga ACB 2026-27» en es.wikipedia.org (CC BY-SA).
