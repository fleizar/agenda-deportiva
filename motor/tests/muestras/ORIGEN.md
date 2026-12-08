# Origen de las muestras

Recortes reales de la rama `muestras` (ejecución de Actions 48124247116, 8/12/2026), reducidos para no
guardar ficheros enteros (la página de baloncesto original pesa 2,6 MB):

- `futbolenlatv/`: solo las tablas de día de cada página, sin imágenes. En baloncesto se conservan las
  filas del Baskonia, las filas «PD» y unas pocas del Real Madrid de baloncesto (trampa de nombres).
- `espn/<liga>-<equipo>.json`: los mismos eventos, con los campos que lee el motor (se quitan logos y enlaces).
- `euroliga/games-BAS.json`: los 38 partidos del Baskonia con los campos que lee el motor.

Fecha de referencia de las pruebas: 2026-12-08T17:00:00Z. Para regenerarlas hay que lanzar `sondeo.yml`
y repetir el recorte; los datos reales cambian cada día, por eso las pruebas fijan la fecha de referencia.
