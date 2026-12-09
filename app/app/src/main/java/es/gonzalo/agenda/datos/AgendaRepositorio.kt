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
import java.util.concurrent.TimeUnit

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

    /** URL de origen de los datos (editable en Ajustes, para cambiar de repositorio sin reinstalar). */
    private val _urlOrigen = MutableStateFlow(meta.getString("url_origen", null)?.takeIf { it.startsWith("https://") } ?: URL_AGENDA)
    val urlOrigen: StateFlow<String> = _urlOrigen

    fun cambiarUrl(nueva: String) {
        val url = nueva.trim().ifEmpty { URL_AGENDA }
        if (url == _urlOrigen.value) return
        meta.edit().putString("url_origen", url).remove("etag").apply()   // otro origen: descarga completa
        _urlOrigen.value = url
    }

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

    /** Lee la copia local si todavía no hay nada en memoria (el aviso se dispara sin que la app esté abierta). */
    suspend fun asegurarLocal() {
        if (_agenda.value == null) cargarLocal()
    }

    /**
     * Descarga con ETag. `rapido` (la descarga que hace un aviso al saltar) usa tiempos cortos: si falla, quien llama
     * sigue con la copia local.
     */
    suspend fun refrescar(rapido: Boolean = false): Refresco = withContext(Dispatchers.IO) {
        val etag = if (fichero.exists()) meta.getString("etag", null) else null
        val cliente = if (rapido) http.newBuilder().connectTimeout(5, TimeUnit.SECONDS).readTimeout(8, TimeUnit.SECONDS)
            .callTimeout(10, TimeUnit.SECONDS).build() else http
        val peticion = try {
            Request.Builder().url(_urlOrigen.value).apply { if (etag != null) header("If-None-Match", etag) }.build()
        } catch (e: IllegalArgumentException) {
            return@withContext Refresco.Fallo("URL de origen no válida")
        }
        try {
            cliente.newCall(peticion).execute().use { r ->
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

    /**
     * Descarga `agenda.json` de la rama `datos` con la API de contenidos de GitHub y el token del usuario: se salta la
     * caché de unos 5 min de raw.githubusercontent. Si falla, los datos actuales se conservan.
     */
    suspend fun descargarConToken(token: String): Refresco = withContext(Dispatchers.IO) {
        val url = "https://api.github.com/repos/$REPO/contents/agenda.json?ref=datos"
        val peticion = Request.Builder().url(url)
            .header("Authorization", "Bearer $token")
            .header("Accept", "application/vnd.github.raw+json")
            .header("X-GitHub-Api-Version", "2022-11-28")
            .build()
        try {
            http.newCall(peticion).execute().use { r ->
                if (!r.isSuccessful) return@withContext Refresco.Fallo(MotorRemoto.explicarHttp(r.code))
                val cuerpo = r.body?.string().orEmpty()
                val nueva = JsonAgenda.decodeFromString(Agenda.serializer(), cuerpo)
                val tmp = File(fichero.parentFile, "agenda.json.tmp")
                tmp.writeText(cuerpo)
                if (!tmp.renameTo(fichero)) fichero.writeText(cuerpo)
                meta.edit().remove("etag").apply()   // el ETag de raw no vale para esta respuesta
                marcarComprobada()
                _agenda.value = nueva
                Refresco.Nuevo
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
