package es.gonzalo.agenda.tareas

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import es.gonzalo.agenda.AgendaApp
import es.gonzalo.agenda.datos.Ajustes
import es.gonzalo.agenda.datos.avisoActivo
import es.gonzalo.agenda.dominio.EventoUi
import es.gonzalo.agenda.dominio.Reglas
import kotlinx.coroutines.flow.first
import java.time.Duration
import java.time.Instant
import kotlin.math.abs

/**
 * Salta a la hora del aviso: hace UNA descarga rápida de `agenda.json` (ETag y tiempos cortos; si falla, usa la copia
 * local) para mostrar el canal y la hora vigentes. Si el partido se ha movido, reprograma en vez de avisar.
 */
class AvisoWorker(contexto: Context, parametros: WorkerParameters) : CoroutineWorker(contexto, parametros) {
    override suspend fun doWork(): Result {
        val id = inputData.getString(Avisos.CLAVE_ID) ?: return Result.success()
        val inicioPrevisto = inputData.getLong(Avisos.CLAVE_INICIO, 0L)
        val contenedor = (applicationContext as AgendaApp).contenedor
        val repo = contenedor.repositorio
        repo.asegurarLocal()
        repo.refrescar(rapido = true)   // si falla, sigue la copia local
        val agenda = repo.agenda.value ?: return Result.success()
        try { es.gonzalo.agenda.widget.ActualizadorWidget.actualizar(applicationContext) } catch (e: Exception) { /* el widget no debe impedir el aviso */ }
        val ajustes: Ajustes = contenedor.preferencias.ajustes.first()
        val ahora = Instant.now()

        val ev = agenda.events.firstOrNull { it.id == id }
            ?: return Result.success().also { Avisos.reprogramar(applicationContext, agenda, ajustes, ahora, excluirId = id) }
        if (!avisoActivo(ev, ajustes)) {
            Avisos.reprogramar(applicationContext, agenda, ajustes, ahora, excluirId = id)
            return Result.success()
        }
        val inicio = try { Instant.parse(ev.startTimeUtc) } catch (e: Exception) { return Result.success() }
        val movido = ev.timeStatus == "tbd" || abs(inicio.epochSecond - inicioPrevisto) > 60
        val antelacion = Duration.ofMinutes(ajustes.avisoMinutos.toLong())

        if (movido) {
            // Cambió la hora: se reprograma. Solo si la nueva ventana de aviso ya pasó y el partido no ha empezado, avisa ya.
            val avisarYa = ev.timeStatus != "tbd" && inicio.isAfter(ahora) && !inicio.minus(antelacion).isAfter(ahora)
            if (!avisarYa) {
                Avisos.reprogramar(applicationContext, agenda, ajustes, ahora, excluirId = null)
                return Result.success()
            }
        }
        val limiteTarde = inicio.plus(Duration.ofMinutes(Avisos.graciaMinutos()))
        if (!ahora.isAfter(limiteTarde) && !Avisos.yaAvisado(applicationContext, id, inicio.epochSecond)) {
            val e = EventoUi(ev, inicio, Reglas.de(ajustes))
            if (Notificaciones.mostrar(applicationContext, e)) Avisos.marcarAvisado(applicationContext, id, inicio.epochSecond)
        }
        // La descarga puede haber traído otros cambios: se ajustan los demás avisos (sin tocar este, que se está ejecutando)
        Avisos.reprogramar(applicationContext, agenda, ajustes, ahora, excluirId = id)
        return Result.success()
    }
}
