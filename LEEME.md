Rama generada por `.github/workflows/motor.yml`; no editar a mano. Se reescribe en cada ejecución.

- `agenda.json`: el contrato que lee la app.
- `agenda.ics`: el mismo calendario en iCalendar, para suscribirse desde Google Calendar (aviso 60 min antes).
- `estado.json`: estado de cada fuente y de la caché de la última ejecución.
- `cache/`: un JSON compacto por fuente con el último resultado ya procesado (partidos normalizados o,
  en la guía de TV, solo los programas de la lista blanca de los próximos 8 días) y su fecha de
  obtención; la guía guarda además el ETag / Last-Modified para la petición condicional. No se
  republica contenido de terceros entero (ni HTML, ni respuestas de las API, ni la guía completa).
  Sirve para reutilizar la fuente durante 72 h como máximo si falla.
