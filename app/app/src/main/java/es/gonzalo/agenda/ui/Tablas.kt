package es.gonzalo.agenda.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import es.gonzalo.agenda.datos.FilaRanking
import es.gonzalo.agenda.datos.FilaTabla
import es.gonzalo.agenda.datos.PosicionEquipo
import es.gonzalo.agenda.datos.RankingAtp
import es.gonzalo.agenda.datos.Tabla
import es.gonzalo.agenda.datos.ZonaTabla
import es.gonzalo.agenda.dominio.haceTiempo
import es.gonzalo.agenda.tema.Extras
import es.gonzalo.agenda.tema.colorEntidad
import java.time.Instant

// ---------- Piezas compartidas con la lista y el detalle ----------

/** Color de una zona de la tabla (alta = verde/terciario, baja = rojo suave, media = neutro). */
@Composable
fun colorTipoZona(tipo: String?): Color = when (tipo) {
    "alta" -> MaterialTheme.colorScheme.tertiary
    "baja" -> MaterialTheme.colorScheme.error
    else -> Extras.tenue
}

private fun colorHex(hex: String?): Color? = try {
    if (hex == null) null else Color(android.graphics.Color.parseColor(hex))
} catch (e: IllegalArgumentException) {
    null
}

@Composable
private fun colorFranja(zona: ZonaTabla?): Color {
    if (zona == null) return Color.Transparent
    val base = colorHex(zona.color) ?: return colorTipoZona(zona.kind)
    // Los colores pastel de las fuentes se pierden sobre el fondo claro: se oscurecen un poco en tema claro
    return if (MaterialTheme.colorScheme.background.luminance() > 0.5f) lerp(base, Color.Black, 0.32f) else base
}

/** Cápsula «3º» junto al nombre del equipo en la tarjeta de la lista. */
@Composable
fun CapsulaPosicion(posicion: Int, tipo: String?, modifier: Modifier = Modifier) {
    val fondo: Color
    val texto: Color
    when (tipo) {
        "alta" -> { fondo = MaterialTheme.colorScheme.tertiaryContainer; texto = MaterialTheme.colorScheme.onTertiaryContainer }
        "baja" -> { fondo = MaterialTheme.colorScheme.error.copy(alpha = 0.2f); texto = MaterialTheme.colorScheme.error }
        else -> { fondo = Extras.s3; texto = MaterialTheme.colorScheme.onSurfaceVariant }
    }
    Box(
        modifier.clip(CircleShape).background(fondo).padding(horizontal = 8.dp, vertical = 2.dp)
            .semantics { contentDescription = "Puesto $posicion en la clasificación" },
        contentAlignment = Alignment.Center,
    ) {
        Text("${posicion}º", color = texto, fontSize = 12.sp, fontWeight = FontWeight.Bold, maxLines = 1)
    }
}

/** «3º · 33 pts» en fútbol; «4º · 7-4» (ganados-perdidos) en baloncesto. */
fun PosicionEquipo.resumen(deporte: String): String = buildString {
    append("${position}º")
    if (deporte == "football") {
        points?.let { append(" · $it pts") }
    } else if (won != null && lost != null) {
        append(" · $won-$lost")
    }
}

private fun textoResultado(r: String): String = when (r.uppercase()) {
    "W" -> "victoria"
    "D" -> "empate"
    else -> "derrota"
}

/** Últimos 5 partidos como puntos verde / gris / rojo, con descripción para TalkBack. No pinta nada si no hay datos. */
@Composable
fun PuntosForma(forma: List<String>, modifier: Modifier = Modifier) {
    val ultimos = forma.takeLast(5)
    if (ultimos.isEmpty()) return
    val descripcion = "Últimos ${ultimos.size} partidos: " + ultimos.joinToString(", ") { textoResultado(it) }
    Row(modifier.clearAndSetSemantics { contentDescription = descripcion }, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
        ultimos.forEach { r ->
            val color = when (r.uppercase()) {
                "W" -> MaterialTheme.colorScheme.primary
                "D" -> Extras.tenue
                else -> MaterialTheme.colorScheme.error
            }
            Box(Modifier.size(10.dp).clip(CircleShape).background(color))
        }
    }
}

// ---------- Vista «Tablas» ----------

private const val ID_ATP = "atp"

private val NOMBRES_CORTOS = mapOf(
    "laliga" to "LaLiga", "champions" to "Champions", "liga_endesa" to "Liga Endesa", "euroliga" to "Euroliga", ID_ATP to "ATP",
)

private fun Set<String>.tiene(id: String?): Boolean = id != null && id in this

private fun hace(utc: String?, ahoraMs: Long): String? = try {
    if (utc == null) null else haceTiempo(Instant.parse(utc).toEpochMilli(), ahoraMs)
} catch (e: Exception) {
    null
}

/** Tablas de las competiciones de las entidades activas (sin filtro, todas) y el ranking ATP de Alcaraz. */
@Composable
fun TablasScreen(datos: DatosVista, filtros: Set<String>, ahoraMs: Long) {
    val agenda = datos.agenda
    val tablas = agenda.standings.filter { t -> filtros.isEmpty() || t.groups.any { g -> g.rows.any { filtros.tiene(it.entityId) } } }
    val atp = agenda.atpRanking?.takeIf { r -> r.rows.isNotEmpty() && (filtros.isEmpty() || r.rows.any { filtros.tiene(it.entityId) }) }
    val opciones = tablas.map { it.id to (NOMBRES_CORTOS[it.id] ?: it.name) } + listOfNotNull(atp?.let { ID_ATP to "ATP" })
    var elegida by rememberSaveable { mutableStateOf<String?>(null) }
    val actual = opciones.firstOrNull { it.first == elegida }?.first ?: opciones.firstOrNull()?.first

    if (actual == null) {
        Box(Modifier.fillMaxSize()) {
            SinPartidos(
                if (agenda.standings.isEmpty() && agenda.atpRanking == null) "Todavía no hay tablas en la agenda descargada."
                else "No hay tablas para las entidades seleccionadas.",
                Modifier.align(Alignment.Center),
            )
        }
        return
    }
    Column(Modifier.fillMaxSize()) {
        ChipsCompeticion(opciones, actual) { elegida = it }
        if (actual == ID_ATP && atp != null) {
            ListaAtp(atp, ahoraMs)
        } else {
            tablas.firstOrNull { it.id == actual }?.let { ListaTabla(it, datos, filtros, ahoraMs) }
        }
    }
}

@Composable
private fun ChipsCompeticion(opciones: List<Pair<String, String>>, actual: String, onElige: (String) -> Unit) {
    LazyRow(
        contentPadding = PaddingValues(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.padding(top = 12.dp, bottom = 4.dp),
    ) {
        items(opciones, key = { it.first }) { opcion ->
            val sel = opcion.first == actual
            Box(
                Modifier.height(40.dp).clip(CircleShape)
                    .background(if (sel) MaterialTheme.colorScheme.primaryContainer else Color.Transparent)
                    .border(1.dp, if (sel) Color.Transparent else MaterialTheme.colorScheme.outline, CircleShape)
                    .clickable { onElige(opcion.first) }.padding(horizontal = 16.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    opcion.second, style = MaterialTheme.typography.labelLarge,
                    color = if (sel) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurface,
                )
            }
        }
    }
}

@Composable
private fun CabeceraColumnas(izquierda: String, columnas: List<Pair<String, Int>>, inicio: Int) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 16.dp).padding(top = 8.dp, bottom = 4.dp).padding(end = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Spacer(Modifier.width(inicio.dp))
        Text(izquierda, Modifier.weight(1f), color = Extras.tenue, style = MaterialTheme.typography.labelMedium)
        columnas.forEach { (titulo, ancho) ->
            Text(titulo, Modifier.width(ancho.dp), color = Extras.tenue, style = MaterialTheme.typography.labelMedium, textAlign = TextAlign.End)
        }
    }
}

@Composable
private fun ListaTabla(t: Tabla, datos: DatosVista, filtros: Set<String>, ahoraMs: Long) {
    val filas = t.groups.flatMap { it.rows }
    val baloncesto = t.sport == "basketball"
    val zonas = t.zones.associateBy { it.id }
    val estado = rememberLazyListState()
    // Al abrir, la lista se coloca en el equipo seguido (el de los filtros activos, o el primero)
    val ancla = remember(t.id, filtros) {
        val propio = filas.indexOfFirst { filtros.tiene(it.entityId) }
        if (propio >= 0) propio else filas.indexOfFirst { it.entityId != null }
    }
    LaunchedEffect(t.id, filtros) {
        if (ancla >= 0) estado.scrollToItem((ancla - 3).coerceAtLeast(0))
    }
    // 4 (franja) + 8 + 24 (puesto) + 8 + 24 (escudo) + 10 = 78 dp antes del nombre
    CabeceraColumnas(
        "Equipo",
        if (baloncesto) listOf("PJ" to 32, "G-P" to 52) else listOf("PJ" to 32, "Pts" to 44),
        78,
    )
    LazyColumn(
        state = estado, modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 32.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        itemsIndexed(filas) { _, f -> FilaDeTabla(f, zonas[f.zone], baloncesto, datos) }
        item {
            val usadas = t.zones.filter { z -> filas.any { it.zone == z.id } }
            if (usadas.isNotEmpty()) {
                Column(Modifier.padding(top = 14.dp, start = 4.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    usadas.forEach { z ->
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            Box(Modifier.width(4.dp).height(16.dp).clip(RoundedCornerShape(2.dp)).background(colorFranja(z)))
                            Text(z.label, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }
            }
        }
        item {
            val partes = listOfNotNull(
                listOfNotNull(t.season?.let { "Temporada $it" }, t.note).joinToString(" · ").ifEmpty { null },
                "Fuente: ${t.source}" + (hace(t.updatedUtc, ahoraMs)?.let { " · actualizado $it" } ?: ""),
            )
            Column(Modifier.fillMaxWidth().padding(top = 18.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(2.dp)) {
                partes.forEach { Text(it, color = Extras.tenue, style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center) }
            }
        }
    }
}

@Composable
private fun FilaDeTabla(f: FilaTabla, zona: ZonaTabla?, baloncesto: Boolean, datos: DatosVista) {
    val forma = RoundedCornerShape(12.dp)
    val seguido = f.entityId != null
    val color = if (seguido) colorEntidad(f.entityId.orEmpty()) else Color.Transparent
    val entidad = datos.entidades.firstOrNull { it.id == f.entityId }
    val fondo = if (seguido) color.copy(alpha = 0.16f) else Extras.s1
    var modificador = Modifier.fillMaxWidth().height(44.dp).clip(forma).background(fondo)
    if (seguido) modificador = modificador.border(1.dp, color.copy(alpha = 0.55f), forma)
    Row(modificador.padding(end = 10.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.width(4.dp).fillMaxHeight().background(colorFranja(zona)))
        Spacer(Modifier.width(8.dp))
        Text(
            "${f.position}", Modifier.width(24.dp), textAlign = TextAlign.Center, fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface,
        )
        Spacer(Modifier.width(8.dp))
        Escudo(f.team, listOfNotNull(f.logoUrl), entidad, 24.dp)
        Spacer(Modifier.width(10.dp))
        Text(
            f.team, Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis, fontSize = 14.sp,
            fontWeight = if (seguido) FontWeight.Bold else FontWeight.Normal, color = MaterialTheme.colorScheme.onSurface,
        )
        Text(
            f.played?.toString() ?: "–", Modifier.width(32.dp), textAlign = TextAlign.End, fontSize = 14.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        if (baloncesto) {
            Text(
                if (f.won != null && f.lost != null) "${f.won}-${f.lost}" else "–", Modifier.width(52.dp), textAlign = TextAlign.End,
                fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface,
            )
        } else {
            Text(
                f.points?.toString() ?: "–", Modifier.width(44.dp), textAlign = TextAlign.End, fontSize = 14.sp,
                fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface,
            )
        }
    }
}

@Composable
private fun ListaAtp(r: RankingAtp, ahoraMs: Long) {
    val estado = rememberLazyListState()
    val ancla = remember(r) { r.rows.indexOfFirst { it.entityId != null } }
    LaunchedEffect(r) {
        if (ancla >= 0) estado.scrollToItem((ancla - 3).coerceAtLeast(0))
    }
    // 4 (franja) + 8 + 34 (puesto) + 36 (movimiento) = 82 dp antes del nombre
    CabeceraColumnas("Jugador", listOf("País" to 44, "Puntos" to 60), 82)
    LazyColumn(
        state = estado, modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 32.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        itemsIndexed(r.rows) { _, f -> FilaDeAtp(f) }
        item {
            val partes = listOf(
                "Ranking ${r.name}",
                "Fuente: ${r.source}" + (hace(r.updatedUtc, ahoraMs)?.let { " · actualizado $it" } ?: ""),
            )
            Column(Modifier.fillMaxWidth().padding(top = 18.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(2.dp)) {
                partes.forEach { Text(it, color = Extras.tenue, style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center) }
            }
        }
    }
}

@Composable
private fun FilaDeAtp(f: FilaRanking) {
    val forma = RoundedCornerShape(12.dp)
    val seguido = f.entityId != null
    val color = if (seguido) colorEntidad(f.entityId.orEmpty()) else Color.Transparent
    var modificador = Modifier.fillMaxWidth().height(44.dp).clip(forma).background(if (seguido) color.copy(alpha = 0.16f) else Extras.s1)
    if (seguido) modificador = modificador.border(1.dp, color.copy(alpha = 0.55f), forma)
    val mov = f.movement ?: 0
    Row(modificador.padding(end = 10.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.width(4.dp).fillMaxHeight().background(if (seguido) color else Color.Transparent))
        Spacer(Modifier.width(8.dp))
        Text(
            "${f.position}", Modifier.width(34.dp), textAlign = TextAlign.Center, fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface,
        )
        val textoMov = when {
            mov > 0 -> "▲$mov"
            mov < 0 -> "▼${-mov}"
            else -> ""
        }
        val descMov = when {
            mov > 0 -> "Sube $mov puestos"
            mov < 0 -> "Baja ${-mov} puestos"
            else -> "Sin cambios"
        }
        Text(
            textoMov, Modifier.width(36.dp).semantics { contentDescription = descMov }, fontSize = 11.sp, fontWeight = FontWeight.Bold,
            color = if (mov > 0) MaterialTheme.colorScheme.tertiary else MaterialTheme.colorScheme.error,
        )
        Text(
            f.player, Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis, fontSize = 14.sp,
            fontWeight = if (seguido) FontWeight.Bold else FontWeight.Normal, color = MaterialTheme.colorScheme.onSurface,
        )
        Text(
            f.country ?: "", Modifier.width(44.dp), textAlign = TextAlign.End, fontSize = 13.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Text(
            f.points?.let { "%,d".format(java.util.Locale("es", "ES"), it) } ?: "–", Modifier.width(60.dp), textAlign = TextAlign.End,
            fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface,
        )
    }
}
