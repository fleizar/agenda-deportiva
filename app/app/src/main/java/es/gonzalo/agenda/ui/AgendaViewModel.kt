package es.gonzalo.agenda.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import es.gonzalo.agenda.AgendaApp
import es.gonzalo.agenda.datos.Agenda
import es.gonzalo.agenda.datos.Refresco
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class Carga(val cargando: Boolean = false, val error: String? = null)

data class UiState(
    val agenda: Agenda? = null,
    val comprobadaMs: Long? = null,
    val filtros: Set<String> = emptySet(),
    val mostrarBares: Boolean = false,
    val carga: Carga = Carga(),
)

private const val UNA_HORA_MS = 3_600_000L

class AgendaViewModel(app: Application) : AndroidViewModel(app) {
    private val contenedor = (app as AgendaApp).contenedor
    private val repositorio = contenedor.repositorio
    private val preferencias = contenedor.preferencias
    private val carga = MutableStateFlow(Carga())
    private var localCargado = false

    val estado: StateFlow<UiState> = combine(
        repositorio.agenda, repositorio.comprobada, preferencias.filtros, preferencias.mostrarBares, carga,
    ) { agenda, comprobada, filtros, bares, c ->
        UiState(agenda, comprobada, filtros, bares, c)
    }.stateIn(viewModelScope, SharingStarted.Eagerly, UiState())

    /** Al abrir: se lee lo guardado y, si tiene más de 1 h, se refresca. */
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

    fun mostrarBares(valor: Boolean) {
        viewModelScope.launch { preferencias.guardarMostrarBares(valor) }
    }
}
