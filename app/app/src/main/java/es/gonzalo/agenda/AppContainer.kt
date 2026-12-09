package es.gonzalo.agenda

import android.app.Application
import android.content.Context
import es.gonzalo.agenda.datos.AgendaRepositorio
import es.gonzalo.agenda.datos.AlmacenToken
import es.gonzalo.agenda.datos.Preferencias
import okhttp3.OkHttpClient
import java.util.concurrent.TimeUnit

/** Inyección manual (sin Hilt). */
class AppContainer(app: Application) {
    val http: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()
    val repositorio = AgendaRepositorio(app, http)
    val preferencias = Preferencias(app)
    val almacenToken = AlmacenToken(app)
    val mosaicos = MosaicosLogo(app)
}

/** Para cada logo de canal, si necesita baldosa clara (logo oscuro) o no. Se calcula una vez y se guarda. */
class MosaicosLogo(context: Context) {
    private val prefs = context.getSharedPreferences("mosaicos_logo", Context.MODE_PRIVATE)
    private val memoria = HashMap<String, Boolean>()

    fun esClaro(url: String): Boolean? = memoria[url] ?: if (prefs.contains(url)) prefs.getBoolean(url, false).also { memoria[url] = it } else null

    fun guardar(url: String, claro: Boolean) {
        memoria[url] = claro
        prefs.edit().putBoolean(url, claro).apply()
    }
}

class AgendaApp : Application() {
    val contenedor: AppContainer by lazy { AppContainer(this) }

    override fun onCreate() {
        super.onCreate()
        es.gonzalo.agenda.tareas.Notificaciones.crearCanal(this)   // solo crea el canal: el permiso se pide al activar un aviso
    }
}
