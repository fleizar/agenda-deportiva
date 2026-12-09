package es.gonzalo.agenda.ui

import android.content.Context
import android.content.Intent
import android.provider.CalendarContract
import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CalendarToday
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Notifications
import androidx.compose.material.icons.rounded.NotificationsActive
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material.icons.rounded.Tv
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import es.gonzalo.agenda.datos.Dial
import es.gonzalo.agenda.datos.avisoActivo
import es.gonzalo.agenda.datos.Emision
import es.gonzalo.agenda.datos.PosicionEquipo
import es.gonzalo.agenda.dominio.EventoUi
import es.gonzalo.agenda.dominio.MADRID
import es.gonzalo.agenda.dominio.cap
import es.gonzalo.agenda.dominio.cuentaAtras
import es.gonzalo.agenda.dominio.diaCorto
import es.gonzalo.agenda.dominio.diaSemana
import es.gonzalo.agenda.dominio.entidades
import es.gonzalo.agenda.dominio.etiquetaDia
import es.gonzalo.agenda.dominio.faltan
import es.gonzalo.agenda.dominio.haceTiempo
import es.gonzalo.agenda.dominio.mesCorto
import es.gonzalo.agenda.dominio.texto
import es.gonzalo.agenda.tema.Extras
import es.gonzalo.agenda.tema.colorEntidad
import kotlinx.coroutines.delay
import java.time.Instant
import java.time.LocalDate

private val NOMBRE_FUENTE = mapOf(
    "epg_doblem" to "guía de TV", "epg_tdtchannels" to "guía de TV", "futbolenlatv" to "futbolenlatv",
    "espn" to "ESPN", "euroliga" to "Euroliga", "derechos" to "reglas de derechos", "excepciones" to "ajuste manual",
)

// ---------- Detalle de un partido ----------

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DetalleSheet(
    e: EventoUi, datos: DatosVista, ahora: Instant, comprobadaMs: Long?, onAviso: (String, Boolean) -> Unit, onCerrar: () -> Unit,
) {
    val hoja = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val contexto = LocalContext.current
    val pedirPermiso = rememberPedirPermisoAvisos()
    val avisoOn = avisoActivo(e.ev, datos.ajustes)
    ModalBottomSheet(
        onDismissRequest = onCerrar,
        sheetState = hoja,
        containerColor = Extras.s1,
        shape = RoundedCornerShape(topStart = 32.dp, topEnd = 32.dp),
    ) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).navigationBarsPadding().padding(horizontal = 20.dp).padding(bottom = 16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            val (entL, entV) = e.entidades(datos.entidades)
            // Competición y fase
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                Icon(iconoDeporte(e.ev.sport), null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(22.dp))
                Spacer(Modifier.width(8.dp))
                Text(e.competicionTexto(), color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
            }
            // Escudos y hora
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top) {
                EquipoGrande(e.ev.homeTeam, e.urlsLocal(entL), entL, e.ev.homeStanding, e.ev.sport, datos.tipoZona(e.ev.competitionId, e.ev.homeStanding), Modifier.weight(1f))
                Column(Modifier.weight(1.1f).padding(top = 22.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    if (e.tbd) {
                        Text("Hora por confirmar", fontSize = 22.sp, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurface)
                    } else {
                        Text(e.hora.texto(), fontSize = 46.sp, fontWeight = FontWeight.SemiBold, letterSpacing = (-1).sp)
                    }
                    val hoy = ahora.atZone(MADRID).toLocalDate()
                    val rel = etiquetaDia(e.fecha, hoy).substringBefore(" · ")
                    Text(
                        if (rel == "Hoy" || rel == "Mañana" || rel == "Ayer") "$rel · ${e.fecha.diaCorto()} ${e.fecha.dayOfMonth} ${e.fecha.mesCorto()}"
                        else "${e.fecha.diaSemana()} ${e.fecha.dayOfMonth} ${e.fecha.mesCorto()}",
                        color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center,
                    )
                }
                EquipoGrande(e.ev.awayTeam, e.urlsVisitante(entV), entV, e.ev.awayStanding, e.ev.sport, datos.tipoZona(e.ev.competitionId, e.ev.awayStanding), Modifier.weight(1f))
            }
            // Cuenta atrás y estado de la hora
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp, Alignment.CenterHorizontally), verticalAlignment = Alignment.CenterVertically) {
                if (e.terminado(ahora)) {
                    Chip("Finalizado", Icons.Rounded.Check, Extras.s3, MaterialTheme.colorScheme.onSurfaceVariant)
                } else if (e.enDirecto(ahora)) {
                    Chip("En juego", Icons.Rounded.Schedule, MaterialTheme.colorScheme.tertiaryContainer, MaterialTheme.colorScheme.onTertiaryContainer)
                } else if (!e.tbd) {
                    Chip(faltan(e.inicio, ahora), Icons.Rounded.Schedule, MaterialTheme.colorScheme.tertiaryContainer, MaterialTheme.colorScheme.onTertiaryContainer)
                }
                when {
                    e.tbd -> EtiquetaDiscontinua("Hora por confirmar", Extras.tenue)
                    e.estimado -> EtiquetaDiscontinua("Hora estimada", Extras.aviso)
                    else -> Chip("Hora confirmada", Icons.Rounded.Check, MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.onPrimaryContainer)
                }
            }
            e.ev.timeNote?.let {
                Text(it, color = Extras.tenue, style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
            }
            // Dónde verlo
            Row(Modifier.fillMaxWidth().padding(top = 4.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Dónde verlo", style = MaterialTheme.typography.titleMedium)
                val n = e.emisionesCasa.size
                Text(if (n == 1) "1 canal" else "$n canales", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
            }
            if (e.emisionesCasa.isEmpty()) {
                Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(Extras.s2).padding(16.dp)) {
                    Text("Canal por confirmar", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyLarge)
                }
            }
            e.emisionesCasa.forEach { b -> FilaEmision(b, datos) }
            if (e.emisionesBares.isNotEmpty()) {
                Row(
                    Modifier.fillMaxWidth().bordeDiscontinuo(Extras.tenue, 18.dp, 1.2.dp).padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Icon(Icons.Rounded.Tv, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text("Solo bares y hostelería: " + e.emisionesBares.joinToString(", ") { it.channelName },
                        color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyLarge)
                }
            }
            // Acciones
            Row(Modifier.fillMaxWidth().padding(top = 4.dp), horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
                Button(
                    onClick = {
                        onAviso(e.ev.id, !avisoOn)
                        if (!avisoOn) {
                            pedirPermiso { }
                            if (e.tbd) Toast.makeText(contexto, "Te avisaremos cuando el partido tenga hora", Toast.LENGTH_SHORT).show()
                        }
                    },
                    enabled = !e.terminado(ahora),
                    shape = CircleShape,
                    modifier = Modifier.weight(1.25f).height(56.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = if (avisoOn) MaterialTheme.colorScheme.primaryContainer else Extras.s3,
                        contentColor = if (avisoOn) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurface,
                        disabledContainerColor = Extras.s3, disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant,
                    ),
                ) {
                    Icon(if (avisoOn) Icons.Rounded.NotificationsActive else Icons.Rounded.Notifications, null, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(
                        if (avisoOn) "Aviso: ${datos.ajustes.avisoMinutos} min antes" else "Avísame",
                        fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis,
                    )
                }
                Button(
                    onClick = { anadirAlCalendario(contexto, e, datos) },
                    shape = CircleShape,
                    modifier = Modifier.weight(1f).height(56.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = Extras.s3, contentColor = MaterialTheme.colorScheme.onSurface),
                ) {
                    Icon(Icons.Rounded.CalendarToday, null, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Calendario", fontWeight = FontWeight.SemiBold, maxLines = 1)
                }
                Button(
                    onClick = { compartir(contexto, e, datos) },
                    shape = CircleShape,
                    modifier = Modifier.size(56.dp),
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(0.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = Extras.s3, contentColor = MaterialTheme.colorScheme.onSurface),
                ) {
                    Icon(Icons.Rounded.Share, contentDescription = "Compartir")
                }
            }
            // Pie
            val fuentes = e.ev.sources.mapNotNull { NOMBRE_FUENTE[it] }.distinct().joinToString(" y ").ifEmpty { "agenda" }
            Text(
                "Fuentes: $fuentes" + (comprobadaMs?.let { " · actualizado " + haceTiempo(it, ahora.toEpochMilli()) } ?: ""),
                color = Extras.tenue, style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}

@Composable
private fun EquipoGrande(
    nombre: String, urls: List<String>, entidad: es.gonzalo.agenda.datos.Entidad?,
    posicion: PosicionEquipo?, deporte: String, tipoZona: String?, modifier: Modifier,
) {
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Escudo(nombre, urls, entidad, 84.dp)
        Text(
            nombre, textAlign = TextAlign.Center, maxLines = 2, overflow = TextOverflow.Ellipsis,
            fontWeight = if (entidad != null) FontWeight.Bold else FontWeight.Normal,
            style = MaterialTheme.typography.titleMedium.copy(fontSize = 17.sp),
        )
        if (posicion != null) {
            val colorPuesto = if (tipoZona == "alta" || tipoZona == "baja") colorTipoZona(tipoZona) else MaterialTheme.colorScheme.onSurfaceVariant
            Text(
                posicion.resumen(deporte), color = colorPuesto,
                style = MaterialTheme.typography.labelLarge, textAlign = TextAlign.Center,
            )
            PuntosForma(posicion.form)
        }
    }
}

@Composable
private fun Chip(texto: String, icono: androidx.compose.ui.graphics.vector.ImageVector, fondo: Color, contenido: Color) {
    Row(
        Modifier.clip(CircleShape).background(fondo).padding(horizontal = 14.dp, vertical = 9.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(icono, null, tint = contenido, modifier = Modifier.size(18.dp))
        Text(texto, color = contenido, style = MaterialTheme.typography.labelLarge)
    }
}

private fun textoDial(d: Dial?): String? {
    if (d == null) return null
    val partes = listOfNotNull(d.movistar?.let { "Dial $it" }, d.orange?.let { "Orange $it" })
    return partes.joinToString(" · ").ifEmpty { null }
}

@Composable
private fun FilaEmision(b: Emision, datos: DatosVista) {
    val resaltar = datos.reglas.resaltar
    val puedo = datos.reglas.puedeVer(b)
    Row(
        Modifier.fillMaxWidth().alpha(if (resaltar && !puedo) 0.55f else 1f).clip(RoundedCornerShape(20.dp)).background(Extras.s2)
            .then(if (resaltar && puedo) Modifier.border(2.dp, MaterialTheme.colorScheme.primary, RoundedCornerShape(20.dp)) else Modifier)
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        LogoCanal(datos.canales[b.channelId], b.channelName, 52.dp)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(b.channelName, style = MaterialTheme.typography.titleMedium, maxLines = 2)
            textoDial(b.dial ?: datos.canales[b.channelId]?.dial)?.let { Text(it, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium) }
            if (b.isFreeToAir) Text("En abierto", color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.labelMedium)
            if (resaltar) Text(
                if (puedo) "Lo tienes en tus plataformas" else "No está en tus plataformas",
                color = if (puedo) MaterialTheme.colorScheme.primary else Extras.tenue, style = MaterialTheme.typography.labelMedium,
            )
            b.note?.let { Text(it, color = Extras.tenue, style = MaterialTheme.typography.bodySmall) }
        }
        when (b.confidence) {
            "confirmed" -> Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                Icon(Icons.Rounded.Check, null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(18.dp))
                Text("Confirmado", color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.labelLarge)
            }
            "probable" -> Text("Probable", color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.labelLarge)
            else -> Text("Estimado", color = Extras.aviso, style = MaterialTheme.typography.labelLarge)
        }
    }
}

private fun anadirAlCalendario(contexto: Context, e: EventoUi, datos: DatosVista) {
    val canales = e.emisionesCasa.joinToString(", ") { it.channelName }
    val intent = Intent(Intent.ACTION_INSERT).apply {
        data = CalendarContract.Events.CONTENT_URI
        putExtra(CalendarContract.Events.TITLE, e.titulo)
        putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, e.inicio.toEpochMilli())
        putExtra(CalendarContract.EXTRA_EVENT_END_TIME, e.fin.toEpochMilli())
        e.ev.venue?.let { putExtra(CalendarContract.Events.EVENT_LOCATION, it) }
        putExtra(CalendarContract.Events.DESCRIPTION, e.competicionTexto() + if (canales.isNotEmpty()) "\nDónde verlo: $canales" else "")
    }
    try {
        contexto.startActivity(intent)
    } catch (ex: Exception) {
        Toast.makeText(contexto, "No hay ninguna aplicación de calendario", Toast.LENGTH_SHORT).show()
    }
}

private fun compartir(contexto: Context, e: EventoUi, datos: DatosVista) {
    val hora = if (e.tbd) "hora por confirmar" else e.hora.texto()
    val canales = e.emisionesCasa.joinToString(", ") { it.channelName }
    val texto = buildString {
        append("${e.titulo} · ${e.competicionTexto()}\n")
        append("${e.fecha.diaSemana()} ${e.fecha.dayOfMonth} ${e.fecha.mesCorto()} · $hora\n")
        if (canales.isNotEmpty()) append("En $canales")
    }.trim()
    val intent = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_TEXT, texto)
    }
    contexto.startActivity(Intent.createChooser(intent, "Compartir partido"))
}

// ---------- Hoja de un día del calendario ----------

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DiaSheet(dia: LocalDate, datos: DatosVista, ahora: Instant, onEvento: (String) -> Unit, onCerrar: () -> Unit) {
    val hoja = rememberModalBottomSheetState(skipPartiallyExpanded = false)
    val hoy = ahora.atZone(MADRID).toLocalDate()
    val eventos = datos.eventos.filter { it.fecha == dia }
    ModalBottomSheet(
        onDismissRequest = onCerrar, sheetState = hoja, containerColor = Extras.s2,
        shape = RoundedCornerShape(topStart = 32.dp, topEnd = 32.dp),
    ) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).navigationBarsPadding().padding(horizontal = 16.dp).padding(bottom = 16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 4.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Bottom) {
                Text("${dia.diaSemana()} ${dia.dayOfMonth}", style = MaterialTheme.typography.headlineLarge.copy(fontSize = 26.sp))
                val rel = etiquetaDia(dia, hoy).substringAfter(" · ", etiquetaDia(dia, hoy))
                Text("$rel · ${if (eventos.size == 1) "1 partido" else "${eventos.size} partidos"}", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyLarge)
            }
            eventos.forEach { e -> FilaCompacta(e, datos, ahora) { onEvento(e.ev.id) } }
        }
    }
}

@Composable
private fun FilaCompacta(e: EventoUi, datos: DatosVista, ahora: Instant, onClick: () -> Unit) {
    val (entL, entV) = e.entidades(datos.entidades)
    val color = colorEntidad(e.ev.entityId)
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(22.dp)).background(Extras.s1).clickable(onClick = onClick).franja(color),
    ) {
        Row(Modifier.padding(start = 17.dp, end = 12.dp, top = 12.dp, bottom = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Column(Modifier.width(64.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                Text(if (e.tbd) "—" else e.hora.texto(), fontSize = 20.sp, fontWeight = FontWeight.SemiBold)
                if (e.tbd) Text("por confirmar", color = Extras.aviso, style = MaterialTheme.typography.labelMedium, textAlign = TextAlign.Center)
                else if (e.estimado) Text("estimada", color = Extras.aviso, style = MaterialTheme.typography.labelMedium)
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Text(
                    androidx.compose.ui.text.buildAnnotatedString {
                        pushStyle(androidx.compose.ui.text.SpanStyle(fontWeight = if (entL != null) FontWeight.Bold else FontWeight.Normal))
                        append(e.ev.homeTeam)
                        pop()
                        append(" – ")
                        pushStyle(androidx.compose.ui.text.SpanStyle(fontWeight = if (entV != null) FontWeight.Bold else FontWeight.Normal))
                        append(e.ev.awayTeam)
                        pop()
                    },
                    style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis,
                )
                Text(e.competicionTexto() + (e.ev.timeNote?.let { " · $it" } ?: ""), color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
            Column(verticalArrangement = Arrangement.spacedBy(6.dp), horizontalAlignment = Alignment.End) {
                e.emisionesCasa.take(2).forEach { b -> LogoCanal(datos.canales[b.channelId], b.channelName, 30.dp) }
            }
        }
    }
}
