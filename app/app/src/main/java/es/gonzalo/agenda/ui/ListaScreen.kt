package es.gonzalo.agenda.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Today
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import es.gonzalo.agenda.dominio.ElementoLinea
import es.gonzalo.agenda.dominio.EventoUi
import es.gonzalo.agenda.dominio.MADRID
import es.gonzalo.agenda.dominio.construirLinea
import es.gonzalo.agenda.dominio.cuentaAtras
import es.gonzalo.agenda.dominio.diaCorto
import es.gonzalo.agenda.dominio.diaSemana
import es.gonzalo.agenda.dominio.diaYNumero
import es.gonzalo.agenda.dominio.entidades
import es.gonzalo.agenda.dominio.etiquetaDia
import es.gonzalo.agenda.dominio.haceTiempo
import es.gonzalo.agenda.dominio.proximo
import es.gonzalo.agenda.dominio.resumenSemana
import es.gonzalo.agenda.dominio.textoHueco
import es.gonzalo.agenda.dominio.texto
import es.gonzalo.agenda.dominio.mesCorto
import es.gonzalo.agenda.tema.Extras
import es.gonzalo.agenda.tema.colorEntidad
import kotlinx.coroutines.launch
import java.time.Instant
import java.time.LocalDate

private val LETRAS_SEMANA = listOf("L", "M", "X", "J", "V", "S", "D")

@Composable
fun ListaScreen(
    datos: DatosVista,
    ahora: Instant,
    comprobadaMs: Long?,
    onEvento: (String) -> Unit,
    onTenis: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val hoy = ahora.atZone(MADRID).toLocalDate()
    val linea = remember(datos.eventos, hoy) { construirLinea(datos.eventos, hoy) }
    val pasados = remember(linea, hoy) { linea.filter { it.fecha.isBefore(hoy) } }
    val futuros = remember(linea, hoy) { linea.filter { !it.fecha.isBefore(hoy) } }
    val indiceBento = pasados.size

    val estado = rememberLazyListState()
    var posicionado by rememberSaveable { mutableStateOf(false) }
    val ambito = rememberCoroutineScope()
    LaunchedEffect(datos.eventos.isNotEmpty()) {
        if (!posicionado && datos.eventos.isNotEmpty()) {
            estado.scrollToItem(indiceBento)   // al abrir, la lista se posiciona en hoy
            posicionado = true
        }
    }
    val lejosDeHoy by remember(indiceBento) {
        derivedStateOf {
            val visibles = estado.layoutInfo.visibleItemsInfo
            visibles.isNotEmpty() && visibles.none { it.index == indiceBento || it.index == indiceBento + 1 || it.index == indiceBento + 2 }
        }
    }

    Box(modifier.fillMaxSize()) {
        if (datos.eventos.isEmpty()) {
            SinPartidos("No hay partidos con estos filtros.", Modifier.align(Alignment.Center))
        } else {
            LazyColumn(
                state = estado,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 96.dp),
            ) {
                items(pasados, key = { "p" + it.fecha }) { el -> ElementoLineaVista(el, datos, ahora, hoy, onEvento) }
                item(key = "bento") { Bento(datos, ahora, hoy, onEvento) }
                item(key = "tenis") { TarjetaTenis(datos, ahora, onTenis) }
                item(key = "agenda") {
                    Row(
                        Modifier.fillMaxWidth().padding(start = 4.dp, end = 4.dp, top = 20.dp, bottom = 10.dp),
                        horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text("Agenda", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        if (comprobadaMs != null) {
                            Text("actualizado " + haceTiempo(comprobadaMs, ahora.toEpochMilli()), style = MaterialTheme.typography.bodyMedium, color = Extras.tenue)
                        }
                    }
                }
                items(futuros, key = { "f" + it.fecha + it::class.simpleName }) { el -> ElementoLineaVista(el, datos, ahora, hoy, onEvento) }
            }
        }
        AnimatedVisibility(
            visible = lejosDeHoy,
            enter = fadeIn() + scaleIn(),
            exit = fadeOut() + scaleOut(),
            modifier = Modifier.align(Alignment.BottomEnd).navigationBarsPadding().padding(20.dp),
        ) {
            ExtendedFloatingActionButton(
                onClick = { ambito.launch { estado.animateScrollToItem(indiceBento) } },
                containerColor = MaterialTheme.colorScheme.tertiaryContainer,
                contentColor = MaterialTheme.colorScheme.onTertiaryContainer,
                shape = CircleShape,
                icon = { Icon(Icons.Rounded.Today, contentDescription = null) },
                text = { Text("Hoy", fontWeight = FontWeight.SemiBold) },
            )
        }
    }
}

// ---------- Tarjetas bento ----------

@Composable
private fun Bento(datos: DatosVista, ahora: Instant, hoy: LocalDate, onEvento: (String) -> Unit) {
    Row(Modifier.fillMaxWidth().height(IntrinsicSize.Max), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        TarjetaProximo(datos, ahora, onEvento, Modifier.weight(1.12f).fillMaxHeight())
        TarjetaSemana(datos, hoy, Modifier.weight(1f).fillMaxHeight())
    }
}

@Composable
private fun TarjetaProximo(datos: DatosVista, ahora: Instant, onEvento: (String) -> Unit, modifier: Modifier) {
    val e = proximo(datos.eventos, ahora)
    val forma = RoundedCornerShape(26.dp)
    Column(
        modifier.clip(forma).background(MaterialTheme.colorScheme.primaryContainer)
            .then(if (e != null) Modifier.clickable { onEvento(e.ev.id) } else Modifier)
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        val sobre = MaterialTheme.colorScheme.onPrimaryContainer
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Text("PRÓXIMO", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary, letterSpacing = 0.8.sp)
            if (e != null) {
                Box(Modifier.clip(CircleShape).background(sobre.copy(alpha = 0.14f)).padding(horizontal = 10.dp, vertical = 5.dp)) {
                    Text(if (e.tbd) "por confirmar" else cuentaAtras(e.inicio, ahora), color = sobre, style = MaterialTheme.typography.labelLarge)
                }
            }
        }
        if (e == null) {
            Text("Sin partidos próximos", color = sobre, style = MaterialTheme.typography.titleMedium)
            return@Column
        }
        val (entL, entV) = e.entidades(datos.entidades)
        Row {
            Escudo(e.ev.homeTeam, e.urlsLocal(entL), entL, 34.dp)
            Escudo(e.ev.awayTeam, e.urlsVisitante(entV), entV, 34.dp, Modifier.offset(x = (-8).dp))
        }
        Text(e.titulo, color = sobre, style = MaterialTheme.typography.titleMedium.copy(fontSize = 18.sp, fontWeight = FontWeight.Bold), maxLines = 2, overflow = TextOverflow.Ellipsis)
        val cuando = etiquetaDia(e.fecha, ahora.atZone(MADRID).toLocalDate()).substringBefore(" · ")
        Text(
            if (e.tbd) "$cuando · hora por confirmar" else "$cuando · ${e.hora.texto()}",
            color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.bodyLarge,
        )
        e.emisionesCasa.firstOrNull()?.let { b -> LogoCanal(datos.canales[b.channelId], b.channelName, 28.dp) }
    }
}

@Composable
private fun TarjetaSemana(datos: DatosVista, hoy: LocalDate, modifier: Modifier) {
    val r = remember(datos.eventos, hoy) { resumenSemana(datos.eventos, hoy) }
    val forma = RoundedCornerShape(26.dp)
    Column(modifier.clip(forma).background(Extras.s2).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("ESTA SEMANA", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, letterSpacing = 0.8.sp)
        Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("${r.total}", fontSize = 40.sp, fontWeight = FontWeight.SemiBold, lineHeight = 44.sp)
            Text(if (r.total == 1) "partido" else "partidos", color = MaterialTheme.colorScheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(bottom = 6.dp))
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            r.dias.forEachIndexed { i, dia ->
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    PuntoSemana(con = r.conPartidos[i], pasado = dia.isBefore(hoy), esHoy = dia == hoy)
                    Spacer(Modifier.height(4.dp))
                    Text(
                        LETRAS_SEMANA[i], fontSize = 11.sp,
                        color = if (dia == hoy) MaterialTheme.colorScheme.tertiary else MaterialTheme.colorScheme.onSurfaceVariant,
                        fontWeight = if (dia == hoy) FontWeight.Bold else FontWeight.Medium,
                    )
                }
            }
        }
        Spacer(Modifier.weight(1f))
        val libre = r.libre
        Text(
            buildTextoLibre(libre),
            color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium,
        )
    }
}

private fun buildTextoLibre(libre: LocalDate?) =
    androidx.compose.ui.text.buildAnnotatedString {
        if (libre == null) {
            append("Semana completa")
        } else {
            append("Libre: ")
            pushStyle(androidx.compose.ui.text.SpanStyle(fontWeight = FontWeight.Bold, color = Color.Unspecified))
            append(libre.diaYNumero().lowercase())
            pop()
        }
    }

@Composable
private fun PuntoSemana(con: Boolean, pasado: Boolean, esHoy: Boolean) {
    val primario = MaterialTheme.colorScheme.primary
    val anillo = MaterialTheme.colorScheme.tertiary
    val vacio = Extras.tenue
    Box(
        Modifier.size(22.dp).drawBehind {
            val centro = Offset(size.width / 2, size.height / 2)
            if (con) {
                drawCircle(primario.copy(alpha = if (pasado) 0.45f else 1f), radius = 7.dp.toPx(), center = centro)
            } else {
                drawCircle(
                    vacio, radius = 8.dp.toPx(), center = centro,
                    style = Stroke(width = 1.2.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(6f, 6f))),
                )
            }
            if (esHoy) drawCircle(anillo, radius = 10.dp.toPx(), center = centro, style = Stroke(width = 2.2.dp.toPx()))
        },
    )
}

// ---------- Línea de tiempo ----------

@Composable
private fun ElementoLineaVista(el: ElementoLinea, datos: DatosVista, ahora: Instant, hoy: LocalDate, onEvento: (String) -> Unit) {
    val colorLinea = Extras.s3
    val base = Modifier.fillMaxWidth().drawBehind {
        val x = 28.dp.toPx()
        drawLine(colorLinea, Offset(x, 0f), Offset(x, size.height), strokeWidth = 2.dp.toPx())
    }
    when (el) {
        is ElementoLinea.Dia -> Row(base.padding(bottom = 14.dp)) {
            Nodo(el.fecha, hoy)
            Column(Modifier.weight(1f).padding(start = 10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                val esHoy = el.fecha == hoy
                Text(
                    etiquetaDia(el.fecha, hoy),
                    style = MaterialTheme.typography.titleMedium,
                    color = if (esHoy) MaterialTheme.colorScheme.tertiary else MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 4.dp),
                )
                el.eventos.forEach { e ->
                    if (e.terminado(ahora)) FilaFinal(e, datos, onEvento) else TarjetaPartido(e, datos, ahora, onEvento)
                }
            }
        }
        is ElementoLinea.Hueco -> Row(base.padding(bottom = 14.dp)) {
            Spacer(Modifier.width(56.dp))
            val (prefijo, detalle) = textoHueco(el)
            Box(
                Modifier.padding(start = 10.dp).weight(1f).bordeDiscontinuo(Extras.tenue, 20.dp, 1.2.dp).padding(vertical = 14.dp, horizontal = 12.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    androidx.compose.ui.text.buildAnnotatedString {
                        append("$prefijo · ")
                        pushStyle(androidx.compose.ui.text.SpanStyle(fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface))
                        append(detalle)
                        pop()
                    },
                    color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center,
                )
            }
        }
    }
}

@Composable
private fun Nodo(fecha: LocalDate, hoy: LocalDate) {
    val esHoy = fecha == hoy
    val pasado = fecha.isBefore(hoy)
    val fondo = if (esHoy) MaterialTheme.colorScheme.tertiary else Extras.s2
    val texto = if (esHoy) MaterialTheme.colorScheme.onTertiary else MaterialTheme.colorScheme.onSurface
    Column(
        Modifier.width(56.dp).clip(RoundedCornerShape(18.dp)).background(fondo).padding(vertical = 8.dp).alpha(if (pasado) 0.6f else 1f),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text("${fecha.dayOfMonth}", color = texto, fontSize = 22.sp, fontWeight = FontWeight.Bold, lineHeight = 24.sp)
        Text(fecha.diaCorto().uppercase(), color = texto.copy(alpha = 0.85f), fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
    }
}

// ---------- Tarjeta de partido ----------

@Composable
fun TarjetaPartido(e: EventoUi, datos: DatosVista, ahora: Instant, onEvento: (String) -> Unit) {
    val forma = RoundedCornerShape(22.dp)
    val (entL, entV) = e.entidades(datos.entidades)
    val color = colorEntidad(e.ev.entityId)
    Row(
        Modifier.fillMaxWidth().clip(forma).background(Extras.s1).clickable { onEvento(e.ev.id) }.franja(color),
    ) {
        Row(Modifier.padding(start = 17.dp, end = 14.dp, top = 14.dp, bottom = 14.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Column(Modifier.width(78.dp)) {
                if (e.tbd) {
                    Text("Por confirmar", fontSize = 17.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else {
                    Text(e.hora.texto(), fontSize = 28.sp, fontWeight = FontWeight.SemiBold, lineHeight = 32.sp, color = if (e.enDirecto(ahora)) MaterialTheme.colorScheme.tertiary else MaterialTheme.colorScheme.onSurface)
                    val rel = cuentaAtras(e.inicio, ahora)
                    if (e.enDirecto(ahora) || (e.inicio.epochSecond - ahora.epochSecond) < 48 * 3600) {
                        Text(if (e.enDirecto(ahora)) "en directo" else rel, color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.labelLarge)
                    }
                }
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(iconoDeporte(e.ev.sport), contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(20.dp))
                    Text(e.competicionTexto(), color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                EquipoFila(
                    e.ev.homeTeam, e.urlsLocal(entL), entL, 32.dp,
                    posicion = e.ev.homeStanding?.position, tipoZona = datos.tipoZona(e.ev.competitionId, e.ev.homeStanding),
                )
                EquipoFila(
                    e.ev.awayTeam, e.urlsVisitante(entV), entV, 32.dp,
                    posicion = e.ev.awayStanding?.position, tipoZona = datos.tipoZona(e.ev.competitionId, e.ev.awayStanding),
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    if (e.abierto) Etiqueta("ABIERTO", MaterialTheme.colorScheme.tertiaryContainer, MaterialTheme.colorScheme.onTertiaryContainer)
                    if (e.tbd) EtiquetaDiscontinua("Hora por confirmar", Extras.tenue)
                    else if (e.estimado) EtiquetaDiscontinua("Estimado", Extras.aviso)
                }
                FilaLogos(e, datos)
                e.ev.timeNote?.let {
                    Text(it, color = Extras.tenue, style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}

/** Partido ya terminado: una sola línea. */
@Composable
private fun FilaFinal(e: EventoUi, datos: DatosVista, onEvento: (String) -> Unit) {
    val (entL, entV) = e.entidades(datos.entidades)
    val principal = entL ?: entV
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(Extras.s1).clickable { onEvento(e.ev.id) }
            .padding(horizontal = 14.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text(e.hora.texto(), color = Extras.tenue, fontSize = 18.sp, fontWeight = FontWeight.SemiBold)
        Box(Modifier.clip(CircleShape).background(Extras.s3).padding(horizontal = 10.dp, vertical = 4.dp)) {
            Text("Final", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelMedium)
        }
        if (principal != null) Escudo(principal.name, if (entL != null) e.urlsLocal(entL) else e.urlsVisitante(entV), principal, 26.dp)
        Text(
            androidx.compose.ui.text.buildAnnotatedString {
                val loc = e.ev.homeTeam
                val vis = e.ev.awayTeam
                pushStyle(androidx.compose.ui.text.SpanStyle(fontWeight = if (entL != null) FontWeight.Bold else FontWeight.Normal))
                append(loc)
                pop()
                append(" – ")
                pushStyle(androidx.compose.ui.text.SpanStyle(fontWeight = if (entV != null) FontWeight.Bold else FontWeight.Normal))
                append(vis)
                pop()
            },
            color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.6f),
            style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis,
        )
    }
}
