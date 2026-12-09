package es.gonzalo.agenda.widget

import android.content.Context
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.updateAll
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import es.gonzalo.agenda.AgendaApp
import es.gonzalo.agenda.datos.Agenda
import es.gonzalo.agenda.datos.JsonAgenda
import es.gonzalo.agenda.dominio.EventoUi
import es.gonzalo.agenda.dominio.MADRID
import es.gonzalo.agenda.dominio.Reglas
import es.gonzalo.agenda.dominio.aplicar
import es.gonzalo.agenda.dominio.eventosUi
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withContext
import java.io.File
import java.time.Duration
import java.time.Instant
import java.util.concurrent.TimeUnit

/**
 * Repinta el widget con la copia local de la agenda (nunca descarga). Se llama después de cada descarga o cambio de
 * ajustes y, mientras haya algún widget en la pantalla, cuando un partido deja de estar «próximo» (un trabajo único).
 */
object ActualizadorWidget {
    private const val TRABAJO = "widget_proximo"
    private const val MAXIMO = 3

    fun hayAgenda(contexto: Context): Boolean = File(contexto.filesDir, "agenda.json").exists()

    /** Los próximos partidos (los que no han terminado), según los ajustes: entidades activas y plataformas. */
    suspend fun proximos(contexto: Context, ahora: Instant): List<EventoUi> = withContext(Dispatchers.IO) {
        val fichero = File(contexto.filesDir, "agenda.json")
        if (!fichero.exists()) return@withContext emptyList()
        val agenda = try {
            JsonAgenda.decodeFromString(Agenda.serializer(), fichero.readText())
        } catch (e: Exception) {
            return@withContext emptyList()
        }
        val ajustes = (contexto.applicationContext as AgendaApp).contenedor.preferencias.ajustes.first()
        agenda.eventosUi(Reglas.de(ajustes)).aplicar(ajustes).filter { !it.terminado(ahora) }.take(MAXIMO)
    }

    suspend fun actualizar(contexto: Context) {
        val ids = GlanceAppWidgetManager(contexto).getGlanceIds(ProximoWidget::class.java)
        val wm = WorkManager.getInstance(contexto)
        if (ids.isEmpty()) {
            wm.cancelUniqueWork(TRABAJO)   // sin widget en pantalla no hace falta despertar nada
            return
        }
        ProximoWidget().updateAll(contexto)
        val ahora = Instant.now()
        val primero = proximos(contexto, ahora).firstOrNull { !it.tbd }
        val medianoche = ahora.atZone(MADRID).toLocalDate().plusDays(1).atStartOfDay(MADRID).toInstant()
        val siguiente = listOfNotNull(primero?.fin, medianoche).min().plusSeconds(60)
        val retraso = Duration.between(ahora, siguiente).toMillis().coerceAtLeast(60_000)
        wm.enqueueUniqueWork(
            TRABAJO, ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<WidgetWorker>().setInitialDelay(retraso, TimeUnit.MILLISECONDS).build(),
        )
    }
}

class WidgetWorker(contexto: Context, parametros: WorkerParameters) : CoroutineWorker(contexto, parametros) {
    override suspend fun doWork(): Result {
        ActualizadorWidget.actualizar(applicationContext)
        return Result.success()
    }
}
