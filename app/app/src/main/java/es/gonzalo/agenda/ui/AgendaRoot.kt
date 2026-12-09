package es.gonzalo.agenda.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.produceState
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.viewmodel.compose.viewModel
import es.gonzalo.agenda.dominio.MADRID
import es.gonzalo.agenda.dominio.Reglas
import es.gonzalo.agenda.dominio.aplicar
import es.gonzalo.agenda.dominio.eventosUi
import es.gonzalo.agenda.dominio.filtrar
import es.gonzalo.agenda.tareas.Notificaciones
import es.gonzalo.agenda.tema.Extras
import kotlinx.coroutines.delay
import java.time.Instant
import java.time.LocalDate

private const val HORAS_AVISO_DATOS_VIEJOS = 12L

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AgendaRoot(abrirEvento: String? = null, onEventoAbierto: () -> Unit = {}, vm: AgendaViewModel = viewModel()) {
    val estado by vm.estado.collectAsState()
    val ahora by produceState(Instant.now()) {
        while (true) {
            delay(30_000)
            value = Instant.now()
        }
    }
    LifecycleEventEffect(Lifecycle.Event.ON_START) { vm.alIniciar() }
    val contexto = LocalContext.current
    var revisionPermiso by remember { mutableIntStateOf(0) }   // se vuelve a comprobar al volver de los ajustes del sistema
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { revisionPermiso++ }
    val pedirPermiso = rememberPedirPermisoAvisos()

    var vista by rememberSaveable { mutableStateOf(Vista.LISTA) }
    var enAjustes by rememberSaveable { mutableStateOf(false) }
    var eventoId by rememberSaveable { mutableStateOf<String?>(null) }
    var diaTexto by rememberSaveable { mutableStateOf<String?>(null) }
    var tenis by rememberSaveable { mutableStateOf(false) }
    val hayPermiso = remember(revisionPermiso, enAjustes) { Notificaciones.hayPermiso(contexto) }

    // Aviso tocado en la notificación: abre el detalle de ese partido
    LaunchedEffect(abrirEvento) {
        if (abrirEvento != null) {
            enAjustes = false
            diaTexto = null
            tenis = false
            eventoId = abrirEvento
            onEventoAbierto()
        }
    }

    if (enAjustes) {
        AjustesScreen(estado, ahora, vm, onAtras = { enAjustes = false })
        return
    }

    val hoy = ahora.atZone(MADRID).toLocalDate()
    val agenda = estado.agenda
    val ajustes = estado.ajustes
    val datos = remember(agenda, ajustes) {
        agenda?.let { DatosVista(it, it.eventosUi(Reglas.de(ajustes)).aplicar(ajustes).filtrar(ajustes.filtros), ajustes) }
    }

    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        Cabecera(hoy, onAvisos = { enAjustes = true }, onAjustes = { enAjustes = true })
        Box(Modifier.padding(top = 14.dp)) { Segmentado(vista) { vista = it } }
        if (agenda != null) {
            val activas = agenda.entities.filter { it.id !in ajustes.entidadesOcultas }
            val ids = activas.map { it.id }
            ChipsEntidad(activas, ajustes.filtros, onTodos = vm::quitarFiltros, onEntidad = { vm.alternarFiltro(it, ids) }, onTenis = { tenis = true })
            AvisoDatosViejos(agenda.generatedUtc, ahora)
        }
        estado.carga.fase?.let { BannerActualizando(it) }
        if (vista == Vista.LISTA && !hayPermiso && avisosActivos(agenda, ajustes)) {
            TarjetaActivaAvisos(ajustes.avisoMinutos, onActivar = {
                pedirPermiso { revisionPermiso++; vm.reprogramarAvisos() }
            })
        }
        PullToRefreshBox(isRefreshing = estado.carga.cargando && estado.carga.fase == null, onRefresh = vm::refrescar, modifier = Modifier.fillMaxSize()) {
            when {
                datos == null -> PantallaVacia(estado)
                vista == Vista.LISTA -> ListaScreen(datos, ahora, estado.comprobadaMs, onEvento = { eventoId = it }, onTenis = { tenis = true })
                vista == Vista.TABLAS -> TablasScreen(datos, filtrosTablas(datos), ahora.toEpochMilli())
                else -> CalendarioScreen(datos, ahora, onDia = { diaTexto = it.toString() })
            }
        }
    }

    if (datos != null) {
        val dia = diaTexto?.let { LocalDate.parse(it) }
        if (dia != null && eventoId == null) {
            DiaSheet(dia, datos, ahora, onEvento = { id -> diaTexto = null; eventoId = id }, onCerrar = { diaTexto = null })
        }
        val evento = eventoId?.let { id -> datos.porId(id) ?: datos.todosLosEventos.firstOrNull { it.ev.id == id } }
        if (evento != null) {
            DetalleSheet(evento, datos, ahora, estado.comprobadaMs, onAviso = vm::avisoPartido, onCerrar = { eventoId = null })
        }
        if (tenis && eventoId == null) {
            TenisSheet(datos, ahora, onEvento = { id -> tenis = false; eventoId = id }, onCerrar = { tenis = false })
        }
    }
}

/** Qué entidades mandan en las tablas: las marcadas en los chips o, sin chips, las que no están desactivadas. */
private fun filtrosTablas(datos: DatosVista): Set<String> {
    val a = datos.ajustes
    if (a.filtros.isNotEmpty()) return a.filtros
    return if (a.entidadesOcultas.isEmpty()) emptySet() else datos.entidades.map { it.id }.filter { it !in a.entidadesOcultas }.toSet()
}

/** Aviso visible y no bloqueante mientras el motor actualiza las fuentes. */
@Composable
private fun BannerActualizando(fase: es.gonzalo.agenda.datos.FaseMotor) {
    Column(
        Modifier.fillMaxWidth().padding(horizontal = 16.dp).padding(top = 10.dp).clip(RoundedCornerShape(16.dp))
            .background(Extras.s2).padding(horizontal = 14.dp, vertical = 10.dp),
        verticalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(8.dp),
    ) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = androidx.compose.foundation.layout.Arrangement.SpaceBetween) {
            Text("Actualizando fuentes… (1-2 min)", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurface)
            Text(fase.texto, style = MaterialTheme.typography.labelLarge, color = Extras.tenue)
        }
        androidx.compose.material3.LinearProgressIndicator(Modifier.fillMaxWidth())
    }
}

/** ¿Hay algún aviso que debería saltar? Sin agenda todavía cuenta como sí (los avisos vienen activados de fábrica). */
private fun avisosActivos(agenda: es.gonzalo.agenda.datos.Agenda?, a: es.gonzalo.agenda.datos.Ajustes): Boolean {
    if (a.avisosPartidoSi.isNotEmpty()) return true
    if (agenda == null) return true
    return agenda.entities.any { it.id !in a.entidadesOcultas && it.id !in a.avisosSinEntidad }
}

/** Tarjeta amable que aparece en la Lista mientras los avisos estén activos pero falte el permiso de notificaciones. */
@Composable
private fun TarjetaActivaAvisos(minutos: Int, onActivar: () -> Unit) {
    val antes = if (minutos < 60) "$minutos min" else "${minutos / 60} h"
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 16.dp).padding(top = 10.dp).clip(RoundedCornerShape(24.dp))
            .background(Extras.s1).padding(start = 16.dp, top = 12.dp, bottom = 12.dp, end = 8.dp),
        verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text("Activa los avisos", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
            Text("Te avisaré $antes antes de cada partido con el canal", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        androidx.compose.material3.Button(onClick = onActivar) { Text("Activar") }
    }
}

@Composable
private fun AvisoDatosViejos(generadoUtc: String, ahora: Instant) {
    val generado = try { Instant.parse(generadoUtc) } catch (e: Exception) { return }
    val horas = java.time.Duration.between(generado, ahora).toHours()
    if (horas >= HORAS_AVISO_DATOS_VIEJOS) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 16.dp).padding(top = 10.dp).clip(RoundedCornerShape(16.dp)).background(Extras.aviso.copy(alpha = 0.16f)).padding(12.dp),
        ) {
            Text("Datos de hace $horas h", color = Extras.aviso, style = MaterialTheme.typography.labelLarge)
        }
    }
}

@Composable
private fun PantallaVacia(estado: UiState) {
    Box(Modifier.fillMaxSize()) {
        val texto = when {
            estado.carga.cargando -> "Descargando la agenda…"
            estado.carga.error != null -> "No se ha podido descargar la agenda (${estado.carga.error}). Desliza hacia abajo para reintentarlo."
            else -> "Desliza hacia abajo para descargar la agenda."
        }
        SinPartidos(texto, Modifier.align(androidx.compose.ui.Alignment.Center))
    }
}
