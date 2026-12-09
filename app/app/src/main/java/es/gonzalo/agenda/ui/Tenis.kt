package es.gonzalo.agenda.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.SportsTennis
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import es.gonzalo.agenda.datos.Entidad
import es.gonzalo.agenda.datos.FilaRanking
import es.gonzalo.agenda.dominio.EventoUi
import es.gonzalo.agenda.dominio.MADRID
import es.gonzalo.agenda.dominio.diasHasta
import es.gonzalo.agenda.dominio.etiquetaDia
import es.gonzalo.agenda.dominio.mesCorto
import es.gonzalo.agenda.dominio.texto
import es.gonzalo.agenda.tema.Extras
import es.gonzalo.agenda.tema.colorEntidad
import java.time.Instant
import java.time.LocalDate
import java.util.Locale

/** Todo lo de tenis que necesitan la tarjeta y la hoja de Alcaraz. */
class VistaTenis(
    val torneo: String,
    val enCurso: Boolean,
    val desde: LocalDate?,
    val proximos: List<EventoUi>,
    val puesto: FilaRanking?,
    val entidad: Entidad?,
) {
    val siguiente: EventoUi? get() = proximos.firstOrNull()
}

private const val DIAS_PROXIMO = 21L

/** La sección de tenis, si Alcaraz está activo y hay torneo en curso o uno próximo (21 días); si no, null. */
fun DatosVista.tenis(ahora: Instant): VistaTenis? {
    val entidad = entidades.firstOrNull { it.sport == "tennis" } ?: return null
    if (entidad.id in ajustes.entidadesOcultas) return null
    val hoy = ahora.atZone(MADRID).toLocalDate()
    val proximos = todosLosEventos.filter { it.ev.sport == "tennis" && !it.terminado(ahora) }
    val estado = agenda.tennisStatus
    val enCurso = estado?.currentTournament != null
    val siguiente = proximos.firstOrNull()
    if (!enCurso && (siguiente == null || diasHasta(hoy, siguiente.fecha) > DIAS_PROXIMO)) return null
    val torneo = estado?.currentTournament ?: siguiente?.ev?.competition ?: estado?.nextTournament ?: return null
    val desde = estado?.nextStart?.let { try { LocalDate.parse(it) } catch (e: Exception) { null } } ?: siguiente?.fecha
    val puesto = agenda.atpRanking?.rows?.firstOrNull { it.entityId == entidad.id }
    return VistaTenis(torneo, enCurso, desde, proximos, puesto, entidad)
}

private fun rival(e: EventoUi): String =
    if (e.ev.homeTeam.contains("Alcaraz", ignoreCase = true)) e.ev.awayTeam else e.ev.homeTeam

/** «Hoy · 12:00», «Hora por confirmar» o la nota de hora estimada («No antes de las 15:00»). */
private fun cuandoTexto(e: EventoUi, hoy: LocalDate): String {
    val dia = etiquetaDia(e.fecha, hoy).substringBefore(" · ")
    return when {
        e.tbd -> "$dia · hora por confirmar"
        e.estimado -> "$dia · " + (e.ev.timeNote ?: "hora estimada")
        else -> "$dia · ${e.hora.texto()}"
    }
}

private fun textoPuesto(p: FilaRanking): String =
    "ATP nº ${p.position}" + (p.points?.let { " · " + "%,d".format(Locale("es", "ES"), it) + " pts" } ?: "")

/** Tarjeta bento de Alcaraz en la Lista: torneo, ronda, próximo partido con su hora y el canal. */
@Composable
fun TarjetaTenis(datos: DatosVista, ahora: Instant, onAbrir: () -> Unit) {
    val filtros = datos.ajustes.filtros
    val propia = datos.entidades.firstOrNull { it.sport == "tennis" }
    if (filtros.isNotEmpty() && (propia == null || propia.id !in filtros)) return   // el chip de Alcaraz no está marcado
    val t = datos.tenis(ahora) ?: return
    val hoy = ahora.atZone(MADRID).toLocalDate()
    val color = colorEntidad("alcaraz")
    val forma = RoundedCornerShape(26.dp)
    val e = t.siguiente
    Column(
        Modifier.fillMaxWidth().padding(top = 12.dp).clip(forma).background(Extras.s2).clickable(onClick = onAbrir).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Rounded.SportsTennis, null, tint = color, modifier = Modifier.size(20.dp))
                Text("TENIS", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, letterSpacing = 0.8.sp)
            }
            t.puesto?.let {
                Pastilla(color) { Text(textoPuesto(it), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurface) }
            }
        }
        Text(t.torneo, style = MaterialTheme.typography.titleMedium.copy(fontSize = 19.sp, fontWeight = FontWeight.Bold), maxLines = 2, overflow = TextOverflow.Ellipsis)
        val subtitulo = listOfNotNull(
            if (t.enCurso) "En juego" else t.desde?.let { "Desde el ${it.dayOfMonth} ${it.mesCorto()}" },
            e?.ev?.stage,
        ).joinToString(" · ")
        if (subtitulo.isNotEmpty()) Text(subtitulo, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
        if (e != null) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text("vs ${rival(e)}", style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(cuandoTexto(e, hoy), color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.bodyLarge)
                }
                e.emisionesCasa.firstOrNull()?.let { b -> LogoCanal(datos.canales[b.channelId], b.channelName, 28.dp) }
            }
        } else {
            Text("Sin partidos programados todavía", color = Extras.tenue, style = MaterialTheme.typography.bodyMedium)
        }
    }
}

@Composable
private fun Pastilla(color: androidx.compose.ui.graphics.Color, contenido: @Composable () -> Unit) {
    androidx.compose.foundation.layout.Box(
        Modifier.clip(CircleShape).background(color.copy(alpha = 0.22f)).padding(horizontal = 10.dp, vertical = 4.dp),
    ) { contenido() }
}

/** Hoja de Alcaraz: torneo, puesto ATP, próximo partido y lista de lo que viene. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TenisSheet(datos: DatosVista, ahora: Instant, onEvento: (String) -> Unit, onCerrar: () -> Unit) {
    val hoja = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val t = datos.tenis(ahora)
    val hoy = ahora.atZone(MADRID).toLocalDate()
    ModalBottomSheet(
        onDismissRequest = onCerrar, sheetState = hoja, containerColor = Extras.s1,
        shape = RoundedCornerShape(topStart = 32.dp, topEnd = 32.dp),
    ) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).navigationBarsPadding().padding(horizontal = 20.dp).padding(bottom = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (t == null) {
                val estado = datos.agenda.tennisStatus
                Text("Carlos Alcaraz", style = MaterialTheme.typography.titleLarge)
                Text(
                    estado?.nextTournament?.let { "Próximo torneo: $it" + (estado.nextStart?.let { d -> " (desde el $d)" } ?: "") }
                        ?: "Sin torneos próximos en la agenda.",
                    color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyLarge,
                )
                return@Column
            }
            Text(if (t.enCurso) "Torneo en juego" else "Próximo torneo", color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.labelLarge)
            Text(t.torneo, style = MaterialTheme.typography.headlineLarge.copy(fontSize = 26.sp))
            t.puesto?.let { Text(textoPuesto(it), color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.titleMedium) }
            t.desde?.takeIf { !t.enCurso }?.let { Text("Desde el ${it.dayOfMonth} de ${it.mesCorto()}", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyLarge) }
            Text("Próximos partidos", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 8.dp))
            t.proximos.take(8).forEach { e ->
                Column(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(Extras.s2).clickable { onEvento(e.ev.id) }.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("vs ${rival(e)}", style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Text(listOfNotNull(e.ev.competition, e.ev.stage).joinToString(" · "), color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium, maxLines = 2)
                        }
                        e.emisionesCasa.firstOrNull()?.let { b -> LogoCanal(datos.canales[b.channelId], b.channelName, 28.dp) }
                    }
                    Text(cuandoTexto(e, hoy), color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.bodyLarge)
                    if (e.emisionesCasa.isEmpty()) Text("Canal por confirmar", color = Extras.tenue, style = MaterialTheme.typography.bodySmall)
                }
            }
            if (t.proximos.isEmpty()) Text("Sin partidos programados todavía.", color = Extras.tenue, style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(4.dp))
        }
    }
}
