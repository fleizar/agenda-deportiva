package es.gonzalo.agenda.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import es.gonzalo.agenda.AgendaApp
import es.gonzalo.agenda.datos.Agenda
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

data class Carga(val cargando: Boolean = false, val error: String? = null)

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

class AgendaViewModel(private val app: Application) : AndroidViewModel(app) {
    private val contenedor = (app as AgendaApp).contenedor
    private val repositorio = contenedor.repositorio
    private val preferencias = contenedor.preferencias
    private val carga = MutableStateFlow(Carga())
    private var localCargado = false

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
            if (ultima == null || System.currentTimeMillis() - ultima > UNA_HORA_MS) refrescar()
        }
    }

    fun refrescar() {
        viewModelScope.launch {
            carga.value = Carga(cargando = true)
            val r = repositorio.refrescar()
            carga.value = Carga(cargando = false, error = (r as? Refresco.Fallo)?.motivo)
        }
    }

    fun cambiarUrl(url: String) {
        repositorio.cambiarUrl(url)
        refrescar()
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
