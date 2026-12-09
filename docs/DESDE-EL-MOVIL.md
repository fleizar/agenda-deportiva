# Agenda Deportiva desde el móvil

Guía para usar y mantener todo sin ordenador (salvo la suscripción a Google Calendar, que se hace desde el navegador del ordenador o del móvil en modo escritorio).

## 1. Instalar la app

1. En el móvil, abre <https://github.com/fleizar/agenda-deportiva/releases/tag/apk>.
2. Descarga `AgendaDeportiva.apk` (unos 13 MB).
3. Ábrelo. Android te pedirá permiso para instalar apps desde el navegador (o desde Archivos): concédelo solo para esa app.
4. Para actualizar, descarga el APK nuevo y ábrelo: se instala encima y conserva los ajustes.

Aviso sobre la firma: mientras los secrets `KEYSTORE_B64` y `KEYSTORE_PASS` no estén creados, el APK se firma con la clave de depuración del ejecutor de GitHub. Si más adelante se pasa a una firma fija, Android no dejará actualizar encima: habrá que desinstalar e instalar de nuevo (se pierden los ajustes, que son pocos).

## 2. Primeros pasos

- Al abrirla descarga la agenda sola (si tiene más de 1 h) y también al tirar de la lista hacia abajo. No descarga nada en segundo plano.
- La Lista muestra los partidos por días; «Tablas» las clasificaciones y «Calendario» el mes. Los chips de arriba filtran por entidad (Real Madrid, Alavés, Baskonia, Alcaraz).
- Toca un partido para ver el detalle (canales, hora, posición en la tabla) y añadirlo a tu calendario o compartirlo.
- En Ajustes: entidades activas, «Mis plataformas» (lo que puedes ver se resalta), canales de hostelería, tema y origen de los datos.

## 3. Avisos

- Vienen activados de fábrica para las cuatro entidades, 60 minutos antes. La primera vez, la Lista muestra la tarjeta «Activa los avisos»: pulsa «Activar» y concede el permiso de notificaciones.
- Si lo denegaste del todo, el botón abre los ajustes de notificaciones de la app: activa ahí «Todas las notificaciones de Agenda».
- En Ajustes › Avisos ves «N avisos programados · próximo: …». «Probar aviso» lanza una notificación inmediata (con el próximo partido o uno de ejemplo).
- Sin alarmas exactas: el aviso puede llegar con unos minutos de retraso, sobre todo con el móvil en reposo. Si el fabricante bloquea las tareas en segundo plano (Xiaomi, Huawei, Samsung…), desactiva el ahorro de batería para esta app.
- Al saltar, la app hace una descarga rápida y muestra el canal y la hora vigentes; si el partido se ha movido, reprograma el aviso.

## 4. Widget «Próximo partido»

Mantén pulsado el escritorio › Widgets › Agenda Deportiva › «Próximo partido» (4x2). Muestra los 2-3 siguientes partidos con hora, escudo, equipos y primer canal; al tocar una fila abre el detalle. Se actualiza con la copia local de los datos cada vez que se descarga la agenda y cuando un partido pasa; no descarga por su cuenta.

## 5. Corregir un partido a mano (`excepciones.yaml`)

1. Abre <https://github.com/fleizar/agenda-deportiva/blob/main/motor/config/excepciones.yaml> (en el navegador; necesitas haber iniciado sesión en GitHub).
2. Pulsa el lápiz («Edit this file»). Hay tres listas: `emisiones` (canal de un partido), `correcciones` (cambiar la hora) y `partidos_manuales` (partidos que ninguna fuente trae). Los ejemplos están comentados en el propio fichero; copia uno, quita el `#` y adáptalo. Las horas son de Madrid.
3. Pulsa «Commit changes…» y confirma sobre `main`.
4. Lanza el motor a mano (siguiente apartado) para no esperar a la hora siguiente. En la app, tira de la lista hacia abajo.

## 6. Lanzar el motor a mano

1. En el navegador: <https://github.com/fleizar/agenda-deportiva/actions/workflows/motor.yml>.
2. «Run workflow» › elige la rama `main` › marca «forzar» si quieres ignorar el intervalo mínimo entre descargas › «Run workflow».
3. En 2-3 minutos la rama `datos` tiene el `agenda.json` y el `agenda.ics` nuevos. Si la ejecución sale en rojo, abre el resumen del panel: indica qué fuente ha fallado.

El motor se ejecuta solo cada hora (minuto 23 UTC). Si el repositorio pasa 60 días sin actividad, GitHub desactiva los flujos programados; `reactivar.yml` los vuelve a activar una vez al mes.

## 7. Suscribirse en Google Calendar (iCal)

El motor publica el calendario en <https://raw.githubusercontent.com/fleizar/agenda-deportiva/datos/agenda.ics>.

1. En Ajustes › Datos, pulsa «Suscribirse en Google Calendar»: copia esa dirección al portapapeles.
2. En un navegador, abre Google Calendar web (calendar.google.com; en el móvil, en «Sitio de escritorio»).
3. A la izquierda, en «Otros calendarios», pulsa «+» › «Desde URL».
4. Pega la dirección y pulsa «Añadir calendario».

Cada partido lleva competición, fase y canales en la descripción y un aviso 60 minutos antes. Los partidos sin hora aparecen como evento de todo el día con la nota «Hora por confirmar». Google refresca los calendarios suscritos cada pocas horas (no se puede forzar).

## 7 bis. Actualizar las fuentes desde la propia app (token)

El cron de GitHub puede no dispararse. Con un token de GitHub, la app lanza el motor ella misma y descarga los datos nuevos.

**Crear el token (desde el navegador del móvil):**
1. Entra en github.com con tu cuenta › tu foto › «Settings» › «Developer settings» › «Personal access tokens» › «Fine-grained tokens» › «Generate new token».
2. Nombre: `agenda-movil`. Caducidad: la que prefieras (si caduca, la app dirá «Token no válido o caducado» y habrá que crear otro).
3. «Repository access» › «Only select repositories» › `fleizar/agenda-deportiva`.
4. «Permissions» › «Repository permissions»: **Actions = Read and write** y **Contents = Read-only**. Nada más.
5. «Generate token» y copia el valor (empieza por `github_pat_`; solo se muestra una vez).

**Pegarlo en la app:** Ajustes › «Actualizar desde el móvil» › pega el token › «Comprobar». Debe decir «Token correcto». «Borrar token» lo elimina. Se guarda cifrado con el AndroidKeyStore del móvil, no entra en las copias de seguridad ni en el APK ni en el repositorio.

**Qué hace entonces:**
- «Actualizar ahora» y tirar de la lista hacia abajo: si hay una ejecución de `motor.yml` en cola o en curso, espera a esa; si no, la lanza (como mucho una vez cada 10 min). Sondea cada 10 s (máximo 6 min) mientras la cabecera muestra «Actualizando fuentes… (1-2 min)» con el estado (en cola, ejecutando, descargando). Al terminar bien descarga `agenda.json` con la API de GitHub, saltándose la caché de unos 5 min de `raw.githubusercontent.com`. Si algo falla, conserva los datos actuales y explica el motivo.
- Al abrir la app con datos de más de 3 h hace lo mismo en silencio. Sustituye en la práctica al cron.
- «Forzar todas las fuentes» (apagado de fábrica) envía `forzar=true` y ignora el intervalo de 2 h 45 min de cada fuente.

## 8. Lanzar el motor desde fuera (cron-job.org, opcional)

El cron de GitHub puede retrasarse. Si quieres ejecuciones puntuales, un servicio externo puede llamar a la API de GitHub.

1. Crea un token de acceso fino: GitHub › Settings › Developer settings › Personal access tokens › Fine-grained tokens › «Generate new token». Repositorio: solo `fleizar/agenda-deportiva`. Permisos de repositorio: «Actions: Read and write» (nada más). Caducidad: la más larga que te parezca prudente. Copia el token (solo se muestra una vez); no lo pegues en ningún sitio público.
2. En <https://cron-job.org> crea una cuenta y un «cronjob» nuevo:
   - URL: `https://api.github.com/repos/fleizar/agenda-deportiva/actions/workflows/motor.yml/dispatches`
   - Método: `POST` (en «Advanced»).
   - Cuerpo: `{"ref":"main"}`
   - Cabeceras: `Authorization: Bearer <tu token>`, `Accept: application/vnd.github+json`, `Content-Type: application/json`, `User-Agent: agenda-deportiva`.
   - Frecuencia: la que quieras (por ejemplo cada hora al minuto 5).
3. Pulsa «Test run»: GitHub responde `204 No Content` y en Actions aparece una ejecución nueva.

Si revocas o caduca el token, el trabajo empezará a dar 401: crea otro y cámbialo en cron-job.org. El token nunca va en el repositorio.

## 9. Regenerar la rama `muestras`

La rama `muestras` (volcado de las fuentes, con HTML de terceros) se borra al terminar el proyecto (desde GitHub: pestaña Code › Branches › papelera junto a `muestras`). Solo hace falta para reprogramar un lector cuando una fuente cambia de formato. Para recrearla:

- «Sondeo de fuentes (fase 0)» (`sondeo.yml`): la reconstruye entera (push forzado).
- «Sondeo de clasificaciones» (`sondeo-clasificaciones.yml`) y «Sondeo de escudos» (`sondeo-escudos.yml`) añaden su carpeta; si la rama no existe, la crean.

Cada uno se lanza en Actions › «Run workflow». Los tests del motor no la necesitan: usan los recortes de `motor/tests/muestras/`.
