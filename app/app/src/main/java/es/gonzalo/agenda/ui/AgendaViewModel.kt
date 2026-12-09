package es.gonzalo.agenda.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import es.gonzalo.agenda.AgendaApp
import es.gonzalo.agenda.datos.Agenda
import es.gonzalo.agenda.datos.FaseMotor
import es.gonzalo.agenda.datos.MotorRemoto
import es.gonzalo.agenda.datos.ResultadoMotor
import es.gonzalo.agenda.datos.Ajustes
import es.gonzalo.agenda.datos.Refresco
import es.gonzalo.agenda.datos.URL_AGENDA
import es.gonzalo.agenda.tareas.Avisos
import es.gonzalo.agenda.tareas.Notificaciones
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class Carga(val cargando: Boolean = false, val error: String? = null, val fase: FaseMotor? = null)

data class UiState(
    val agenda: Agenda? = null,
    val comprobadaMs: Long? = null,
    val ajustes: Ajustes = Ajustes(),
    val carga: Carga = Carga(),
    val urlOrigen: String = URL_AGENDA,
) {
    val filtros: Set<String> get() = ajustes.filtros
    val mostrarBares: Boolean get() = ajustes.mostrarBares
}

private const val UNA_HORA_MS = 3_600_000L
private const val TRES_HORAS_MS = 3 * 3_600_000L
private const val DIEZ_MIN_MS = 10 * 60_000L

class AgendaViewModel(private val app: Application) : AndroidViewModel(app) {
    private val contenedor = (app as AgendaApp).contenedor
    private val repositorio = contenedor.repositorio
    private val preferencias = contenedor.preferencias
    private val carga = MutableStateFlow(Carga())
    private var localCargado = false
    private var remotoActivo = false
    private val almacenToken = contenedor.almacenToken
    private val lanzador = app.getSharedPreferences("lanzador", android.content.Context.MODE_PRIVATE)

    /** ¿Hay token de GitHub configurado? (activa la actualización de fuentes desde el móvil) */
    val hayToken: StateFlow<Boolean> = almacenToken.configurado

    val estado: StateFlow<UiState> = combine(
        repositorio.agenda, repositorio.comprobada, preferencias.ajustes, carga, repositorio.urlOrigen,
    ) { agenda, comprobada, ajustes, c, url ->
        UiState(agenda, comprobada, ajustes, c, url)
    }.stateIn(viewModelScope, SharingStarted.Eagerly, UiState())

    /** Avisos programados en WorkManager (para el estado visible en Ajustes). */
    val avisosProgramados: StateFlow<Avisos.Resumen> = Avisos.resumen(app)
        .stateIn(viewModelScope, SharingStarted.Eagerly, Avisos.Resumen())

    /** Reprograma los avisos ya (p. ej. al conceder el permiso de notificaciones). */
    fun reprogramarAvisos() {
        val e = estado.value
        val agenda = e.agenda ?: return
        viewModelScope.launch { Avisos.reprogramar(app, agenda, e.ajustes.paraAvisos()) }
    }

    init {
        // Los avisos se reprograman solos cuando cambia la agenda (descarga) o algún ajuste que les afecta
        viewModelScope.launch {
            estado.map { it.agenda to it.ajustes.paraAvisos() }.distinctUntilChanged().collect { (agenda, ajustes) ->
                if (agenda != null) {
                    Avisos.reprogramar(app, agenda, ajustes)
                    preferencias.podarAvisosPartido(agenda.events.map { it.id }.toSet())
                }
            }
        }
        // El widget se repinta con los datos locales cuando cambia la agenda o los ajustes (nunca descarga por su cuenta)
        viewModelScope.launch {
            estado.map { it.agenda to it.ajustes }.distinctUntilChanged().collect { (agenda, _) ->
                if (agenda != null) es.gonzalo.agenda.widget.ActualizadorWidget.actualizar(app)
            }
        }
    }

    /** Al abrir: se lee lo guardado y, si tiene más de 1 h, se refresca. No hay descarga periódica en segundo plano. */
    fun alIniciar() {
        viewModelScope.launch {
            if (!localCargado) {
                repositorio.cargarLocal()
                localCargado = true
            }
            val ultima = repositorio.comprobada.value
            val generado = repositorio.agenda.value?.generatedUtc?.let { try { java.time.Instant.parse(it).toEpochMilli() } catch (e: Exception) { null } }
            val vieja = generado == null || System.currentTimeMillis() - generado > TRES_HORAS_MS
            if (almacenToken.configurado.value && vieja) {
                actualizarFuentes()   // sustituye en la práctica al cron: lanza el motor en silencio (con el aviso de la cabecera)
            } else if (ultima == null || System.currentTimeMillis() - ultima > UNA_HORA_MS) {
                refrescarRaw()
            }
        }
    }

    /** Tirar para recargar / «Actualizar ahora»: con token, lanza el motor; sin él, descarga lo publicado. */
    fun refrescar() {
        if (almacenToken.configurado.value) actualizarFuentes() else refrescarRaw()
    }

    /** Lanza (o espera) `motor.yml`, y cuando termina bien descarga `agenda.json` con la API de contenidos. */
    private fun actualizarFuentes() {
        if (remotoActivo) return
        val token = almacenToken.leer()
        if (token == null) { refrescarRaw(); return }
        remotoActivo = true
        viewModelScope.launch {
            try {
                carga.value = Carga(cargando = true, fase = FaseMotor.COMPROBANDO)
                val forzar = estado.value.ajustes.forzarFuentes
                val puede = System.currentTimeMillis() - lanzador.getLong("ultimo", 0L) > DIEZ_MIN_MS
                val r = MotorRemoto(contenedor.http, token).ejecutar(
                    forzar, puede,
                    alLanzar = { lanzador.edit().putLong("ultimo", System.currentTimeMillis()).apply() },
                    alFase = { carga.value = Carga(cargando = true, fase = it) },
                )
                when (r) {
                    is ResultadoMotor.Listo -> {
                        carga.value = Carga(cargando = true, fase = FaseMotor.DESCARGANDO)
                        val d = repositorio.descargarConToken(token)
                        carga.value = Carga(error = (d as? Refresco.Fallo)?.motivo)
                    }
                    is ResultadoMotor.Fallo -> carga.value = Carga(error = r.motivo + " (se mantienen los datos actuales)")
                }
            } finally {
                remotoActivo = false
            }
        }
    }

    // ---- token de GitHub (Ajustes › Actualizar desde el móvil) ----
    fun guardarToken(token: String): Boolean = almacenToken.guardar(token)
    fun borrarToken() = almacenToken.borrar()
    fun forzarFuentes(valor: Boolean) { viewModelScope.launch { preferencias.forzarFuentes(valor) } }

    /** «Comprobar»: devuelve null si el token funciona, o el motivo en claro. */
    suspend fun comprobarToken(): String? {
        val token = almacenToken.leer() ?: return "Pega primero el token"
        return MotorRemoto(contenedor.http, token).comprobar()
    }

    private fun refrescarRaw() {
        viewModelScope.launch {
            carga.value = Carga(cargando = true)
            val r = repositorio.refrescar()
            carga.value = Carga(cargando = false, error = (r as? Refresco.Fallo)?.motivo)
        }
    }

    fun cambiarUrl(url: String) {
        repositorio.cambiarUrl(url)
        refrescarRaw()
    }

    fun alternarFiltro(id: String, todos: List<String>) {
        viewModelScope.launch {
            val actual = estado.value.filtros
            val nuevo = if (id in actual) actual - id else actual + id
            // Todas marcadas equivale a «Todos»
            preferencias.guardarFiltros(if (nuevo.size >= todos.size) emptySet() else nuevo)
        }
    }

    fun quitarFiltros() {
        viewModelScope.launch { preferencias.guardarFiltros(emptySet()) }
    }

    fun mostrarBares(valor: Boolean) { viewModelScope.launch { preferencias.guardarMostrarBares(valor) } }
    fun entidadActiva(id: String, activa: Boolean) {
        viewModelScope.launch {
            preferencias.entidadActiva(id, activa)
            if (!activa) preferencias.guardarFiltros(estado.value.filtros - id)
        }
    }
    fun plataformaMarcada(nombre: String, marcada: Boolean) { viewModelScope.launch { preferencias.plataformaMarcada(nombre, marcada) } }
    fun soloPuedoVer(valor: Boolean) { viewModelScope.launch { preferencias.soloPuedoVer(valor) } }
    fun autonomicasFuera(valor: Boolean) { viewModelScope.launch { preferencias.autonomicasFuera(valor) } }
    fun avisoMinutos(valor: Int) { viewModelScope.launch { preferencias.avisoMinutos(valor) } }
    fun avisoEntidad(id: String, activo: Boolean) { viewModelScope.launch { preferencias.avisoEntidad(id, activo) } }
    fun avisoPartido(id: String, activo: Boolean) { viewModelScope.launch { preferencias.avisoPartido(id, activo) } }
    fun tema(valor: String) { viewModelScope.launch { preferencias.tema(valor) } }

    /** «Probar aviso»: una notificación inmediata con el próximo partido (o uno de ejemplo). */
    fun probarAviso(): Boolean = Notificaciones.mostrarPrueba(app, estado.value.agenda, estado.value.ajustes)
}
