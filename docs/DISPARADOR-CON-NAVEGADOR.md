# Disparador externo del motor con ayuda de Claude en el navegador (desde un PC)

Objetivo: que cron-job.org lance `motor.yml` cada hora, porque la programación de GitHub no dispara en este repositorio. Con esto, los datos, el widget, los avisos y el calendario iCal se mantienen al día aunque no abras la app.

Tiempo estimado: 10-15 minutos.

## Antes de empezar

- Un PC con la app de escritorio de Claude y la extensión **Claude in Chrome** instalada en tu Chrome, o el navegador integrado de la app de escritorio.
- Haber iniciado sesión en github.com en ese navegador.
- Una cuenta en cron-job.org (gratuita). Si no la tienes, la crearás tú durante el proceso: Claude no crea cuentas ni escribe contraseñas.

## Reparto de tareas

Por seguridad, Claude no escribe tokens ni contraseñas en ningún formulario. Él navega y rellena todo lo demás. Tú haces tres cosas:

1. Pulsar «Generate token» y copiar el token.
2. Pegar el token en la cabecera `Authorization` de cron-job.org.
3. Iniciar sesión o registrarte en cron-job.org.

## Mensaje para pegar en Claude (app de escritorio, con el navegador activado)

```text
Ayúdame a configurar un disparador externo para el flujo motor.yml de mi repositorio
público fleizar/agenda-deportiva, usando mi navegador. Sigue estos pasos, y para
y avísame en cada punto marcado [YO]:

1. En github.com abre Settings › Developer settings › Personal access tokens ›
   Fine-grained tokens › Generate new token. Rellena:
   - Token name: cron-agenda
   - Expiration: la más larga disponible (o Custom a 1 año)
   - Repository access: Only select repositories › fleizar/agenda-deportiva
   - Repository permissions: Actions = Read and write. Nada más (Metadata queda
     en solo lectura de forma automática).
   [YO] Yo pulso «Generate token» y copio el token. Tú no lo leas ni lo copies.

2. Abre https://console.cron-job.org. [YO] Yo inicio sesión o me registro.

3. Crea un cronjob (Create cronjob) con:
   - Title: Motor agenda
   - URL: https://api.github.com/repos/fleizar/agenda-deportiva/actions/workflows/motor.yml/dispatches
   - Execution schedule: cada hora, en el minuto 23
   - Pestaña Advanced:
     - Request method: POST
     - Headers:
       Accept: application/vnd.github+json
       X-GitHub-Api-Version: 2022-11-28
       Content-Type: application/json
       Authorization: (déjalo para mí)
     - Request body: {"ref":"main"}
     - Notificaciones de fallo: activadas a mi correo, si la opción existe.
   [YO] Yo añado la cabecera Authorization con el valor «Bearer <mi token>».
   Antes de guardar, enséñame un resumen de lo que vas a guardar y espera mi OK.

4. Tras mi OK, guarda y pulsa «Test run». La respuesta correcta es 204.
   Si sale 401 o 403, revisa conmigo el token y sus permisos; si sale 404,
   revisa la URL y la rama.

5. Abre https://github.com/fleizar/agenda-deportiva/actions y comprueba que hay
   una ejecución nueva de «Motor de la agenda» lanzada por workflow_dispatch y
   que termina en verde. Dime la hora a la que se lanzó.

Trabaja en español y no cambies nada más de mi cuenta de GitHub ni del repositorio.
```

## Comprobación al día siguiente

En el repositorio, Actions › «Motor de la agenda» debería mostrar una ejecución por hora, todas en verde. En la app, Ajustes › Estado de las fuentes indica la hora del último dato bueno.

## Si algo deja de funcionar

- **cron-job.org da error 401:** el token ha caducado. Crea otro con los mismos permisos (paso 1) y sustitúyelo en la cabecera `Authorization`.
- **Ejecuciones en rojo en GitHub:** abre la ejecución y lee el resumen. Si el fallo es de una fuente, el motor sigue publicando con lo último bueno de esa fuente.
- **Para no lanzar el motor cada hora:** desactiva el cronjob en cron-job.org. La app con token sigue pudiendo lanzarlo al abrirla.

## Relación con el token de la app

Son dos tokens distintos y se pueden tener los dos:

- **El de la app** (Actions de lectura y escritura, y Contents de solo lectura) actualiza al abrir la app o al tirar para recargar.
- **El de cron-job.org** (solo Actions de lectura y escritura) mantiene los datos al día aunque no abras la app.

Si uno caduca o se borra, el otro sigue funcionando.
