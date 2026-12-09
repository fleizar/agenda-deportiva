package es.gonzalo.agenda.datos

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException

const val URL_AGENDA = "https://raw.githubusercontent.com/fleizar/agenda-deportiva/datos/agenda.json"

/** Resultado de intentar refrescar. */
sealed interface Refresco {
    data object Nuevo : Refresco
    data object SinCambios : Refresco
    data class Fallo(val motivo: String) : Refresco
}

/**
 * Descarga `agenda.json` con ETag, lo guarda en `filesDir` y lo sirve desde ahí (también sin conexión).
 */
class AgendaRepositorio(context: Context, private val http: OkHttpClient) {
    private val fichero = File(context.filesDir, "agenda.json")
    private val meta = context.getSharedPreferences("agenda_meta", Context.MODE_PRIVATE)

    private val _agenda = MutableStateFlow<Agenda?>(null)
    val agenda: StateFlow<Agenda?> = _agenda

    /** Instante (ms) de la última comprobación con éxito (descarga nueva o 304). */
    private val _comprobada = MutableStateFlow<Long?>(meta.getLong("comprobada", 0L).takeIf { it > 0 })
    val comprobada: StateFlow<Long?> = _comprobada

    suspend fun cargarLocal() = withContext(Dispatchers.IO) {
        if (!fichero.exists()) return@withContext
        try {
            _agenda.value = JsonAgenda.decodeFromString(Agenda.serializer(), fichero.readText())
        } catch (e: Exception) {
            // Fichero corrupto: se descarta y se vuelve a pedir
            fichero.delete()
            meta.edit().remove("etag").apply()
        }
    }

    suspend fun refrescar(): Refresco = withContext(Dispatchers.IO) {
        val etag = if (fichero.exists()) meta.getString("etag", null) else null
        val peticion = Request.Builder().url(URL_AGENDA).apply { if (etag != null) header("If-None-Match", etag) }.build()
        try {
            http.newCall(peticion).execute().use { r ->
                when {
                    r.code == 304 -> {
                        marcarComprobada()
                        Refresco.SinCambios
                    }
                    r.isSuccessful -> {
                        val cuerpo = r.body?.string().orEmpty()
                        val nueva = JsonAgenda.decodeFromString(Agenda.serializer(), cuerpo)
                        val tmp = File(fichero.parentFile, "agenda.json.tmp")
                        tmp.writeText(cuerpo)
                        if (!tmp.renameTo(fichero)) fichero.writeText(cuerpo)
                        meta.edit().putString("etag", r.header("ETag")).apply()
                        marcarComprobada()
                        _agenda.value = nueva
                        Refresco.Nuevo
                    }
                    else -> Refresco.Fallo("HTTP ${r.code}")
                }
            }
        } catch (e: IOException) {
            Refresco.Fallo("Sin conexión")
        } catch (e: Exception) {
            Refresco.Fallo("Datos ilegibles")
        }
    }

    private fun marcarComprobada() {
        val ahora = System.currentTimeMillis()
        meta.edit().putLong("comprobada", ahora).apply()
        _comprobada.value = ahora
    }
}
