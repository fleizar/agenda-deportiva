package es.gonzalo.agenda.datos

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.IOException

const val REPO = "fleizar/agenda-deportiva"

/** Fases visibles mientras se actualizan las fuentes. */
enum class FaseMotor(val texto: String) {
    COMPROBANDO("Comprobando"),
    EN_COLA("En cola"),
    EJECUTANDO("Ejecutando"),
    DESCARGANDO("Descargando"),
}

sealed interface ResultadoMotor {
    data object Listo : ResultadoMotor                              // el motor terminó bien (o ya estaba reciente) y puede descargarse
    data class Fallo(val motivo: String) : ResultadoMotor
}

/**
 * Lanza `motor.yml` con la API de GitHub y espera a que termine. El token solo viaja en la cabecera Authorization
 * hacia api.github.com; no se registra ni se incluye en ningún mensaje.
 */
class MotorRemoto(private val http: OkHttpClient, private val token: String) {

    private fun base(url: String) = Request.Builder().url(url)
        .header("Authorization", "Bearer $token")
        .header("Accept", "application/vnd.github+json")
        .header("X-GitHub-Api-Version", "2022-11-28")

    private data class Ejecucion(val id: Long, val estado: String, val conclusion: String?)

    private fun ejecuciones(): Pair<List<Ejecucion>, String?> {
        val url = "https://api.github.com/repos/$REPO/actions/workflows/motor.yml/runs?per_page=5"
        http.newCall(base(url).build()).execute().use { r ->
            if (!r.isSuccessful) return emptyList<Ejecucion>() to explicarHttp(r.code)
            val arr = JSONObject(r.body?.string().orEmpty()).getJSONArray("workflow_runs")
            return List(arr.length()) { i ->
                val o = arr.getJSONObject(i)
                Ejecucion(o.getLong("id"), o.optString("status"), if (o.isNull("conclusion")) null else o.optString("conclusion"))
            } to null
        }
    }

    private fun lanzar(forzar: Boolean): String? {
        val cuerpo = JSONObject().put("ref", "main").apply { if (forzar) put("inputs", JSONObject().put("forzar", "true")) }
        val url = "https://api.github.com/repos/$REPO/actions/workflows/motor.yml/dispatches"
        http.newCall(base(url).post(cuerpo.toString().toRequestBody("application/json".toMediaType())).build()).execute().use { r ->
            return if (r.code == 204) null else explicarHttp(r.code)
        }
    }

    /**
     * Espera a la ejecución en cola o en curso; si no hay, lanza una (salvo que se haya lanzado hace menos de 10 min,
     * `puedeLanzar` = false) y espera a que termine (máximo 6 min, sondeando cada 10 s).
     */
    suspend fun ejecutar(forzar: Boolean, puedeLanzar: Boolean, alLanzar: () -> Unit, alFase: (FaseMotor) -> Unit): ResultadoMotor =
        withContext(Dispatchers.IO) {
            try {
                alFase(FaseMotor.COMPROBANDO)
                val (previas, error) = ejecuciones()
                if (error != null) return@withContext ResultadoMotor.Fallo(error)
                val activa = previas.firstOrNull { it.estado != "completed" }
                var seguir: Long? = activa?.id
                if (seguir == null) {
                    if (!puedeLanzar) return@withContext ResultadoMotor.Listo   // lanzado hace poco: basta con descargar
                    lanzar(forzar)?.let { return@withContext ResultadoMotor.Fallo(it) }
                    alLanzar()
                }
                val maxPrevio = previas.maxOfOrNull { it.id } ?: 0L
                val limite = System.currentTimeMillis() + 6 * 60_000L
                while (System.currentTimeMillis() < limite) {
                    delay(if (seguir == null) 4_000 else 10_000)
                    val (ahora, e2) = ejecuciones()
                    if (e2 != null) return@withContext ResultadoMotor.Fallo(e2)
                    val mia = if (seguir != null) ahora.firstOrNull { it.id == seguir } else ahora.filter { it.id > maxPrevio }.maxByOrNull { it.id }
                    if (mia == null) continue   // la ejecución lanzada todavía no aparece
                    seguir = mia.id
                    when (mia.estado) {
                        "completed" -> return@withContext if (mia.conclusion == "success") ResultadoMotor.Listo
                        else ResultadoMotor.Fallo("El motor ha terminado con error (${mia.conclusion ?: "sin resultado"}); mira la pestaña Actions")
                        "in_progress" -> alFase(FaseMotor.EJECUTANDO)
                        else -> alFase(FaseMotor.EN_COLA)
                    }
                }
                ResultadoMotor.Fallo("El motor tarda más de 6 min; se queda con los datos actuales")
            } catch (e: IOException) {
                ResultadoMotor.Fallo("Sin conexión con GitHub")
            } catch (e: Exception) {
                ResultadoMotor.Fallo("Respuesta inesperada de GitHub")
            }
        }

    /** «Comprobar»: lee el flujo (Actions) y el `agenda.json` de la rama `datos` (Contents). Devuelve null si todo va bien. */
    suspend fun comprobar(): String? = withContext(Dispatchers.IO) {
        try {
            val flujo = "https://api.github.com/repos/$REPO/actions/workflows/motor.yml"
            http.newCall(base(flujo).build()).execute().use { r -> if (!r.isSuccessful) return@withContext explicarHttp(r.code) }
            val contenido = "https://api.github.com/repos/$REPO/contents/agenda.json?ref=datos"
            http.newCall(base(contenido).header("Accept", "application/vnd.github.object+json").head().build()).execute().use { r ->
                if (!r.isSuccessful) return@withContext "Falta el permiso de lectura de Contents (" + explicarHttp(r.code) + ")"
            }
            null
        } catch (e: IOException) {
            "Sin conexión con GitHub"
        } catch (e: Exception) {
            "Respuesta inesperada de GitHub"
        }
    }

    companion object {
        fun explicarHttp(codigo: Int): String = when (codigo) {
            401 -> "Token no válido o caducado"
            403 -> "Sin permiso o límite de GitHub alcanzado: el token necesita Actions (lectura y escritura) y Contents (solo lectura)"
            404 -> "No se encuentra el repositorio: el token debe ser de fleizar/agenda-deportiva con esos permisos"
            422 -> "GitHub rechaza el lanzamiento (¿existe motor.yml en main?)"
            429 -> "Demasiadas peticiones a GitHub; prueba en unos minutos"
            else -> "GitHub respondió HTTP $codigo"
        }
    }
}
