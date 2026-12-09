package es.gonzalo.agenda.tareas

import android.Manifest
import android.annotation.SuppressLint
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.core.graphics.drawable.toBitmap
import es.gonzalo.agenda.MainActivity
import es.gonzalo.agenda.R
import es.gonzalo.agenda.datos.Agenda
import es.gonzalo.agenda.datos.Ajustes
import es.gonzalo.agenda.datos.Evento
import es.gonzalo.agenda.dominio.EventoUi
import es.gonzalo.agenda.dominio.Reglas
import es.gonzalo.agenda.dominio.eventosUi
import es.gonzalo.agenda.dominio.proximo
import es.gonzalo.agenda.dominio.texto
import es.gonzalo.agenda.ui.competicionTexto
import es.gonzalo.agenda.ui.drawableEntidad
import java.time.Instant

/** Canal de notificación propio y construcción de la notificación de cada aviso. */
object Notificaciones {
    const val CANAL = "avisos_partidos"
    const val EXTRA_EVENTO = "es.gonzalo.agenda.EVENTO_ID"

    fun crearCanal(contexto: Context) {
        if (Build.VERSION.SDK_INT < 26) return
        val canal = NotificationChannel(CANAL, "Avisos de partidos", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "Aviso antes de cada partido con el canal y la hora vigentes"
        }
        contexto.getSystemService(NotificationManager::class.java).createNotificationChannel(canal)
    }

    /** Android 13+ exige el permiso; antes basta con que las notificaciones no estén bloqueadas. */
    fun hayPermiso(contexto: Context): Boolean {
        val permiso = Build.VERSION.SDK_INT < 33 ||
            ContextCompat.checkSelfPermission(contexto, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        return permiso && NotificationManagerCompat.from(contexto).areNotificationsEnabled()
    }

    /** «En abierto: La 1 · También: Movistar Champions». Primero los canales en abierto, luego los que puedes ver. */
    fun textoCanales(e: EventoUi): String {
        val casa = e.emisionesCasa
        if (casa.isEmpty()) return "Canal por confirmar"
        val abiertos = casa.filter { it.isFreeToAir }.map { it.channelName }.distinct()
        val resto = casa.filter { !it.isFreeToAir }.sortedBy { if (e.reglas.puedeVer(it)) 0 else 1 }.map { it.channelName }.distinct()
        return when {
            abiertos.isNotEmpty() && resto.isNotEmpty() -> "En abierto: ${abiertos.joinToString(", ")} · También: ${resto.joinToString(", ")}"
            abiertos.isNotEmpty() -> "En abierto: ${abiertos.joinToString(", ")}"
            else -> resto.joinToString(", ")
        }
    }

    fun titulo(e: EventoUi): String = "${e.titulo} · " + if (e.tbd) "hora por confirmar" else e.hora.texto()

    private fun intentAbrir(contexto: Context, id: String): PendingIntent {
        val intent = Intent(contexto, MainActivity::class.java)
            .putExtra(EXTRA_EVENTO, id)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        return PendingIntent.getActivity(contexto, id.hashCode(), intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    }

    /** Muestra el aviso. Devuelve false si no hay permiso (no se pierde nada: la app seguirá funcionando). */
    @SuppressLint("MissingPermission")
    fun mostrar(contexto: Context, e: EventoUi, prueba: Boolean = false): Boolean {
        if (!hayPermiso(contexto)) return false
        crearCanal(contexto)
        val canales = textoCanales(e)
        val extra = listOfNotNull(
            if (e.estimado) (e.ev.timeNote ?: "Hora estimada") else null,
            if (e.tbd) "Hora por confirmar" else null,
        )
        val grande = e.ev.entityId.let(::drawableEntidad)?.let { ContextCompat.getDrawable(contexto, it)?.toBitmap(128, 128) }
        val abrir = intentAbrir(contexto, e.ev.id)
        val n = NotificationCompat.Builder(contexto, CANAL)
            .setSmallIcon(R.drawable.ic_notificacion)
            .setContentTitle(titulo(e))
            .setContentText(canales)
            .setStyle(NotificationCompat.BigTextStyle().bigText((listOf(canales) + extra).joinToString("\n")))
            .setSubText(if (prueba) "Aviso de prueba" else e.competicionTexto())
            .setLargeIcon(grande)
            .setContentIntent(abrir)
            .addAction(0, "Ver detalle", abrir)
            .setAutoCancel(true)
            .setCategory(NotificationCompat.CATEGORY_EVENT)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .build()
        return try {
            NotificationManagerCompat.from(contexto).notify(if (prueba) 1 else e.ev.id.hashCode(), n)
            true
        } catch (ex: SecurityException) {
            false
        }
    }

    /** «Probar aviso»: el próximo partido real si lo hay; si no, uno de ejemplo. */
    fun mostrarPrueba(contexto: Context, agenda: Agenda?, a: Ajustes): Boolean {
        val ahora = Instant.now()
        val real = agenda?.eventosUi(Reglas.de(a))?.let { proximo(it, ahora) }
        val e = real ?: EventoUi(
            Evento(
                id = "prueba", entityId = "real_madrid", entityIds = listOf("real_madrid"), sport = "football",
                competition = "Aviso de prueba", homeTeam = "Arsenal", awayTeam = "Real Madrid",
                startTimeUtc = ahora.plusSeconds(3600).toString(),
            ),
            ahora.plusSeconds(3600), Reglas.de(a),
        )
        return mostrar(contexto, e, prueba = true)
    }
}
