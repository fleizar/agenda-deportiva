package es.gonzalo.agenda.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import es.gonzalo.agenda.datos.Agenda
import es.gonzalo.agenda.datos.Canal
import es.gonzalo.agenda.datos.Entidad
import es.gonzalo.agenda.datos.PosicionEquipo
import es.gonzalo.agenda.datos.Tabla
import es.gonzalo.agenda.dominio.EventoUi
import es.gonzalo.agenda.dominio.entidades
import es.gonzalo.agenda.tema.Extras

/** Todo lo que necesitan las vistas, ya filtrado. */
class DatosVista(
    val agenda: Agenda,
    val eventos: List<EventoUi>,       // filtrados por entidad
    val mostrarBares: Boolean,
) {
    val canales: Map<String, Canal> = agenda.channels.associateBy { it.id }
    val entidades: List<Entidad> = agenda.entities
    fun porId(id: String): EventoUi? = eventos.firstOrNull { it.ev.id == id }

    private val tablas: Map<String, Tabla> = agenda.standings.associateBy { it.id }

    /** Tipo de zona (alta / media / baja) de la posición de un equipo en la tabla de una competición. */
    fun tipoZona(competicion: String?, posicion: PosicionEquipo?): String? {
        val zona = posicion?.zone ?: return null
        val tabla = competicion?.let { tablas[it] } ?: return null
        return tabla.zones.firstOrNull { it.id == zona }?.kind
    }
}

fun EventoUi.urlsLocal(ent: Entidad?): List<String> = listOfNotNull(ev.homeLogoUrl) + ent?.crestUrls.orEmpty()
fun EventoUi.urlsVisitante(ent: Entidad?): List<String> = listOfNotNull(ev.awayLogoUrl) + ent?.crestUrls.orEmpty()

fun EventoUi.entidadPrincipal(todas: List<Entidad>): Entidad? =
    todas.firstOrNull { it.id == ev.entityId }

fun EventoUi.competicionTexto(): String = ev.competition + (ev.stage?.let { " · $it" } ?: "")

/** Fila «escudo + nombre del equipo» (la entidad en negrita). */
@Composable
fun EquipoFila(
    nombre: String, urls: List<String>, entidad: Entidad?, tamano: Dp, modifier: Modifier = Modifier, atenuado: Boolean = false,
    posicion: Int? = null, tipoZona: String? = null,
) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Escudo(nombre, urls, entidad, tamano)
        Text(
            nombre,
            modifier = Modifier.weight(1f, fill = false),
            style = MaterialTheme.typography.titleMedium.copy(fontSize = 19.sp),
            fontWeight = if (entidad != null) FontWeight.Bold else FontWeight.Normal,
            color = MaterialTheme.colorScheme.onSurface.copy(alpha = if (atenuado) 0.6f else 1f),
            maxLines = 1,
            overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
        )
        if (posicion != null) CapsulaPosicion(posicion, tipoZona)
    }
}

/** Logos de los canales en su orden. Los de hostelería solo si el ajuste lo pide (y atenuados). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun FilaLogos(e: EventoUi, datos: DatosVista, alto: Dp = 34.dp, modifier: Modifier = Modifier) {
    val lista = if (datos.mostrarBares) e.emisiones else e.emisionesCasa
    if (lista.isEmpty()) return
    FlowRow(modifier, horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        lista.forEach { b ->
            LogoCanal(datos.canales[b.channelId], b.channelName, alto, Modifier.alpha(if (b.venueOnly) 0.55f else 1f))
        }
    }
}

@Composable
fun SinPartidos(texto: String, modifier: Modifier = Modifier) {
    Column(modifier.padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(texto, color = Extras.tenue, style = MaterialTheme.typography.bodyLarge)
    }
}
