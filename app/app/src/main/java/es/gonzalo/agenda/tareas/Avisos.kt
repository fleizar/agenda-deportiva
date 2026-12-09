package es.gonzalo.agenda.tareas

import android.content.Context
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.workDataOf
import es.gonzalo.agenda.datos.Agenda
import es.gonzalo.agenda.datos.Ajustes
import es.gonzalo.agenda.datos.avisoActivo
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext
import java.time.Duration
import java.time.Instant
import java.util.concurrent.TimeUnit

/**
 * Programación de los avisos: un `OneTimeWorkRequest` por partido, con nombre único por `id` de evento.
 * Sin alarmas exactas: Android puede retrasarlo unos minutos. No hay refresco periódico en segundo plano: lo
 * único que se descarga solo es la agenda rápida que hace cada aviso al saltar.
 */
object Avisos {
    private const val ETIQUETA = "aviso"
    const val CLAVE_ID = "evento_id"
    const val CLAVE_INICIO = "inicio_epoch"
    private const val GRACIA_MINUTOS = 15L   // si el aviso llega tarde (Doze), se muestra hasta 15 min después del inicio

    fun nombre(id: String) = "aviso_$id"
    fun graciaMinutos() = GRACIA_MINUTOS

    /**
     * Deja programados exactamente los avisos que toca: sustituye los que cambian de hora o de antelación, cancela
     * los de partidos que han desaparecido o ya no tienen aviso, y no toca los que siguen igual.
     * `excluirId` es el partido cuyo worker está ejecutándose ahora (no se puede sustituir a sí mismo).
     */
    suspend fun reprogramar(contexto: Context, agenda: Agenda, a: Ajustes, ahora: Instant = Instant.now(), excluirId: String? = null) {
        val wm = WorkManager.getInstance(contexto)
        val antelacion = Duration.ofMinutes(a.avisoMinutos.toLong())
        val deseados = HashMap<String, Pair<Long, Instant>>()   // id -> (inicio epoch s, instante del aviso)
        for (ev in agenda.events) {
            if (ev.timeStatus == "tbd" || !avisoActivo(ev, a)) continue
            val inicio = try { Instant.parse(ev.startTimeUtc) } catch (e: Exception) { continue }
            val aviso = inicio.minus(antelacion)
            if (inicio.isAfter(ahora) && aviso.isAfter(ahora) && !yaAvisado(contexto, ev.id, inicio.epochSecond)) {
                deseados[ev.id] = inicio.epochSecond to aviso
            }
        }
        val existentes = withContext(Dispatchers.IO) { wm.getWorkInfosByTagFlow(ETIQUETA).first() }
            .filter { it.state == WorkInfo.State.ENQUEUED || it.state == WorkInfo.State.BLOCKED }
            .associate { info -> (info.tags.firstOrNull { it.startsWith("evt:") }?.removePrefix("evt:") ?: "") to info.tags }
        for ((id, etiquetas) in existentes) {
            if (id.isEmpty() || id == excluirId) continue
            if (id !in deseados) wm.cancelUniqueWork(nombre(id))
        }
        for ((id, par) in deseados) {
            if (id == excluirId) continue
            val etiquetasNuevas = setOf("evt:$id", "ini:${par.first}", "min:${a.avisoMinutos}")
            if (existentes[id]?.containsAll(etiquetasNuevas) == true) continue   // igual que lo ya programado
            val retraso = Duration.between(ahora, par.second).toMillis().coerceAtLeast(0)
            val peticion = OneTimeWorkRequestBuilder<AvisoWorker>()
                .setInitialDelay(retraso, TimeUnit.MILLISECONDS)
                .setInputData(workDataOf(CLAVE_ID to id, CLAVE_INICIO to par.first))
                .addTag(ETIQUETA).apply { etiquetasNuevas.forEach { addTag(it) } }
                .build()
            wm.enqueueUniqueWork(nombre(id), ExistingWorkPolicy.REPLACE, peticion)
        }
    }

    /** Lo que hay programado ahora: cuántos avisos y cuál es el próximo en saltar (instante del aviso, no del partido). */
    data class Resumen(val total: Int = 0, val proximoId: String? = null, val proximoAviso: Instant? = null)

    fun resumen(contexto: Context): Flow<Resumen> =
        WorkManager.getInstance(contexto).getWorkInfosByTagFlow(ETIQUETA).map { infos ->
            val pendientes = infos.filter { it.state == WorkInfo.State.ENQUEUED || it.state == WorkInfo.State.BLOCKED }
            var mejor: Pair<String, Instant>? = null
            for (info in pendientes) {
                val id = info.tags.firstOrNull { it.startsWith("evt:") }?.removePrefix("evt:") ?: continue
                val ini = info.tags.firstOrNull { it.startsWith("ini:") }?.removePrefix("ini:")?.toLongOrNull() ?: continue
                val min = info.tags.firstOrNull { it.startsWith("min:") }?.removePrefix("min:")?.toLongOrNull() ?: 0L
                val aviso = Instant.ofEpochSecond(ini).minus(Duration.ofMinutes(min))
                if (mejor == null || aviso.isBefore(mejor.second)) mejor = id to aviso
            }
            Resumen(pendientes.size, mejor?.first, mejor?.second)
        }

    // ---- memoria de lo ya avisado (para no repetir un aviso si luego cambias la antelación) ----
    private fun prefs(contexto: Context) = contexto.getSharedPreferences("avisados", Context.MODE_PRIVATE)

    fun yaAvisado(contexto: Context, id: String, inicioEpoch: Long): Boolean = prefs(contexto).getLong(id, -1L) == inicioEpoch

    fun marcarAvisado(contexto: Context, id: String, inicioEpoch: Long) {
        val p = prefs(contexto)
        val limite = Instant.now().epochSecond - 2 * 86400
        val editor = p.edit()
        p.all.forEach { (k, v) -> if (v is Long && v < limite) editor.remove(k) }   // poda lo antiguo
        editor.putLong(id, inicioEpoch).apply()
    }
}
