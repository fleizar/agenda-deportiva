package es.gonzalo.agenda.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import es.gonzalo.agenda.dominio.DIAS_VENTANA
import es.gonzalo.agenda.dominio.EventoUi
import es.gonzalo.agenda.dominio.MADRID
import es.gonzalo.agenda.dominio.SemanaCal
import es.gonzalo.agenda.dominio.cap
import es.gonzalo.agenda.dominio.diaYNumero
import es.gonzalo.agenda.dominio.diasLibresVentana
import es.gonzalo.agenda.dominio.entidades
import es.gonzalo.agenda.dominio.mesLargo
import es.gonzalo.agenda.dominio.semanasCalendario
import es.gonzalo.agenda.dominio.texto
import es.gonzalo.agenda.tema.Extras
import es.gonzalo.agenda.tema.colorEntidad
import java.time.Instant
import java.time.LocalDate

private val LETRAS = listOf("L", "M", "X", "J", "V", "S", "D")

@Composable
fun CalendarioScreen(
    datos: DatosVista,
    ahora: Instant,
    onDia: (LocalDate) -> Unit,
    modifier: Modifier = Modifier,
) {
    val hoy = ahora.atZone(MADRID).toLocalDate()
    val semanas = remember(datos.eventos, hoy) { semanasCalendario(hoy, datos.eventos) }
    val porDia = remember(datos.eventos) { datos.eventos.groupBy { it.fecha } }
    val finVentana = hoy.plusDays((DIAS_VENTANA - 1).toLong())
    val libres = remember(datos.eventos, hoy) { diasLibresVentana(datos.eventos, hoy) }

    Column(modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
            LETRAS.forEach {
                Text(it, Modifier.weight(1f), textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.labelLarge)
            }
        }
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 8.dp, end = 8.dp, bottom = 96.dp)) {
            items(semanas, key = { it.lunes.toString() }) { semana ->
                Column {
                    semana.cabeceraMes?.let { mes ->
                        CabeceraMes(mes, primera = semana === semanas.first(), hoy = hoy, finVentana = finVentana, libres = libres)
                    }
                    Row(
                        Modifier.fillMaxWidth().height(IntrinsicSize.Min).padding(bottom = 4.dp),
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        for (i in 0..6) {
                            val dia = semana.lunes.plusDays(i.toLong())
                            Celda(
                                dia = dia, eventos = porDia[dia].orEmpty(), hoy = hoy, finVentana = finVentana, datos = datos,
                                onClick = { onDia(dia) }, modifier = Modifier.weight(1f).fillMaxHeight(),
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun CabeceraMes(mes: LocalDate, primera: Boolean, hoy: LocalDate, finVentana: LocalDate, libres: Int) {
    Column(Modifier.padding(horizontal = 6.dp, vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Text("${mes.mesLargo().cap()} ${mes.year}", style = MaterialTheme.typography.titleLarge)
            if (primera) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Leyenda(MaterialTheme.colorScheme.tertiary, "Abierto")
                    Leyenda(Extras.aviso, "Hora estimada")
                }
            }
        }
        if (primera) {
            Text(
                androidx.compose.ui.text.buildAnnotatedString {
                    append("Próximos $DIAS_VENTANA días: del ")
                    pushStyle(androidx.compose.ui.text.SpanStyle(fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface))
                    append(hoy.diaYNumero())
                    pop()
                    append(" al ")
                    pushStyle(androidx.compose.ui.text.SpanStyle(fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface))
                    append(finVentana.diaYNumero())
                    pop()
                    append(" · ${if (libres == 1) "1 día libre" else "$libres días libres"}")
                },
                color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium,
            )
        }
    }
}

@Composable
private fun Leyenda(color: androidx.compose.ui.graphics.Color, texto: String) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Box(Modifier.size(10.dp).clip(CircleShape).background(color))
        Text(texto, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun Celda(
    dia: LocalDate, eventos: List<EventoUi>, hoy: LocalDate, finVentana: LocalDate, datos: DatosVista,
    onClick: () -> Unit, modifier: Modifier,
) {
    val enVentana = !dia.isBefore(hoy) && !dia.isAfter(finVentana)
    val esHoy = dia == hoy
    val pasado = dia.isBefore(hoy)
    val atenuacion = when { pasado -> 0.35f; enVentana -> 1f; else -> 0.5f }
    val forma = RoundedCornerShape(18.dp)
    val resaltada = enVentana && eventos.isNotEmpty()
    Column(
        modifier.heightIn(min = 92.dp).clip(forma)
            .background(if (enVentana) Extras.s1 else Extras.s1.copy(alpha = 0.55f))
            .then(if (eventos.isNotEmpty()) Modifier.clickable(onClick = onClick) else Modifier)
            .padding(horizontal = 2.dp, vertical = 6.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        val numero = dia.dayOfMonth.toString() + if (dia.dayOfMonth == 1) " " + dia.month.getDisplayName(java.time.format.TextStyle.SHORT, es.gonzalo.agenda.dominio.ES).removeSuffix(".").uppercase() else ""
        if (esHoy) {
            Box(Modifier.padding(start = 2.dp).size(28.dp).clip(CircleShape).background(MaterialTheme.colorScheme.tertiary), contentAlignment = Alignment.Center) {
                Text(dia.dayOfMonth.toString(), color = MaterialTheme.colorScheme.onTertiary, fontWeight = FontWeight.Bold, fontSize = 15.sp)
            }
        } else {
            Text(
                numero, Modifier.padding(start = 5.dp, top = 3.dp).alpha(atenuacion),
                color = if (resaltada) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
                fontWeight = if (resaltada) FontWeight.SemiBold else FontWeight.Medium, fontSize = 15.sp,
            )
        }
        eventos.take(3).forEach { e -> PildoraCelda(e, datos, Modifier.alpha(atenuacion)) }
        if (eventos.size > 3) Text("+${eventos.size - 3}", Modifier.padding(start = 5.dp), color = Extras.tenue, fontSize = 11.sp)
    }
}

@Composable
private fun PildoraCelda(e: EventoUi, datos: DatosVista, modifier: Modifier) {
    val (entL, entV) = e.entidades(datos.entidades)
    val ent = datos.entidades.firstOrNull { it.id == e.ev.entityId } ?: entL ?: entV
    val color = colorEntidad(e.ev.entityId)
    val horaColor = when {
        e.tbd -> Extras.tenue
        e.estimado -> Extras.aviso
        e.abierto -> MaterialTheme.colorScheme.tertiary
        else -> MaterialTheme.colorScheme.onSurface
    }
    Row(
        modifier.fillMaxWidth().height(24.dp).clip(RoundedCornerShape(12.dp)).background(Extras.s2),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.width(3.dp).fillMaxHeight().background(color))
        Box(Modifier.padding(start = 2.dp)) {
            if (ent != null) Escudo(ent.name, ent.crestUrls, ent, 15.dp) else Box(Modifier.size(15.dp))
        }
        Text(
            if (e.tbd) "—" else e.hora.texto(), color = horaColor, fontSize = 10.5.sp, fontWeight = FontWeight.SemiBold,
            maxLines = 1, softWrap = false, modifier = Modifier.padding(start = 1.dp),
        )
    }
}
