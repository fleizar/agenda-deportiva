package es.gonzalo.agenda.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CalendarMonth
import androidx.compose.material.icons.rounded.FormatListBulleted
import androidx.compose.material.icons.rounded.Leaderboard
import androidx.compose.material.icons.rounded.Notifications
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material.icons.rounded.SportsTennis
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import es.gonzalo.agenda.datos.Entidad
import es.gonzalo.agenda.dominio.diaSemana
import es.gonzalo.agenda.dominio.fechaLarga
import es.gonzalo.agenda.tema.Extras
import java.time.LocalDate

enum class Vista { LISTA, CALENDARIO, TABLAS }

@Composable
fun Cabecera(hoy: LocalDate, onAvisos: () -> Unit, onAjustes: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(start = 20.dp, end = 16.dp, top = 8.dp),
        verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(hoy.diaSemana(), color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.titleMedium)
                Box(Modifier.clip(CircleShape).background(MaterialTheme.colorScheme.tertiaryContainer).padding(horizontal = 9.dp, vertical = 3.dp)) {
                    Text("HOY", color = MaterialTheme.colorScheme.onTertiaryContainer, fontSize = 11.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.6.sp)
                }
            }
            Text(hoy.fechaLarga(), style = MaterialTheme.typography.headlineLarge)
        }
        Row(Modifier.padding(bottom = 4.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            BotonIcono(Icons.Rounded.Notifications, "Avisos", onAvisos)
            BotonIcono(Icons.Rounded.Settings, "Ajustes", onAjustes)
        }
    }
}

@Composable
fun BotonIcono(icono: ImageVector, descripcion: String, onClick: () -> Unit) {
    Box(
        Modifier.size(48.dp).clip(CircleShape).background(Extras.s2).clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Icon(icono, contentDescription = descripcion, tint = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** Segmentado en píldora Lista | Calendario | Tablas. */
@Composable
fun Segmentado(vista: Vista, onCambia: (Vista) -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 16.dp).height(52.dp).clip(CircleShape).background(Extras.s2).padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Opcion("Lista", Icons.Rounded.FormatListBulleted, vista == Vista.LISTA, Modifier.weight(1f)) { onCambia(Vista.LISTA) }
        Opcion("Calendario", Icons.Rounded.CalendarMonth, vista == Vista.CALENDARIO, Modifier.weight(1f)) { onCambia(Vista.CALENDARIO) }
        Opcion("Tablas", Icons.Rounded.Leaderboard, vista == Vista.TABLAS, Modifier.weight(1f)) { onCambia(Vista.TABLAS) }
    }
}

@Composable
private fun Opcion(texto: String, icono: ImageVector, activa: Boolean, modifier: Modifier, onClick: () -> Unit) {
    val fondo = if (activa) MaterialTheme.colorScheme.primaryContainer else androidx.compose.ui.graphics.Color.Transparent
    val color = if (activa) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurfaceVariant
    Row(
        modifier.fillMaxWidth().height(44.dp).clip(CircleShape).background(fondo).clickable(onClick = onClick),
        horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icono, null, tint = color, modifier = Modifier.size(18.dp))
        Text(" $texto", color = color, style = MaterialTheme.typography.labelLarge, fontSize = 13.sp, maxLines = 1)
    }
}

/** Chips de filtro por entidad (selección múltiple; sin ninguna marcada = Todos). */
@Composable
fun ChipsEntidad(entidades: List<Entidad>, seleccion: Set<String>, onTodos: () -> Unit, onEntidad: (String) -> Unit, onTenis: () -> Unit) {
    LazyRow(
        contentPadding = PaddingValues(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.padding(top = 12.dp),
    ) {
        item(key = "todos") {
            val sel = seleccion.isEmpty()
            Box(
                Modifier.height(40.dp).clip(CircleShape).background(if (sel) Extras.s4 else androidx.compose.ui.graphics.Color.Transparent)
                    .border(1.dp, if (sel) androidx.compose.ui.graphics.Color.Transparent else MaterialTheme.colorScheme.outline, CircleShape)
                    .clickable(onClick = onTodos).padding(horizontal = 16.dp),
                contentAlignment = Alignment.Center,
            ) { Text("Todos", style = MaterialTheme.typography.labelLarge) }
        }
        items(entidades, key = { it.id }) { ent ->
            val sel = ent.id in seleccion
            Row(
                Modifier.height(40.dp).clip(CircleShape).background(if (sel) Extras.s4 else androidx.compose.ui.graphics.Color.Transparent)
                    .border(1.dp, if (sel) androidx.compose.ui.graphics.Color.Transparent else MaterialTheme.colorScheme.outline, CircleShape)
                    .clickable { onEntidad(ent.id) }.padding(start = 7.dp, end = if (ent.sport == "tennis") 4.dp else 14.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Escudo(ent.name, ent.crestUrls, ent, 26.dp)
                Text(ent.name, style = MaterialTheme.typography.labelLarge)
                if (ent.sport == "tennis") {
                    // Acceso directo a la sección de tenis (torneo, ronda, próximo partido y ranking)
                    Box(Modifier.size(32.dp).clip(CircleShape).clickable(onClick = onTenis), contentAlignment = Alignment.Center) {
                        Icon(Icons.Rounded.SportsTennis, contentDescription = "Sección de tenis de ${ent.name}", modifier = Modifier.size(18.dp), tint = MaterialTheme.colorScheme.tertiary)
                    }
                }
            }
        }
    }
}
