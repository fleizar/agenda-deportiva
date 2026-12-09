package es.gonzalo.agenda.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import es.gonzalo.agenda.dominio.haceTiempo
import es.gonzalo.agenda.tema.Extras
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.height
import java.time.Instant

/** Pantalla mínima de ajustes (la fase 5 añade plataformas, avisos y «Probar aviso»). */
@Composable
fun AjustesScreen(estado: UiState, ahora: Instant, onAtras: () -> Unit, onBares: (Boolean) -> Unit, onRefrescar: () -> Unit) {
    BackHandler(onBack = onAtras)
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding().navigationBarsPadding()) {
        Row(Modifier.fillMaxWidth().padding(16.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            BotonIcono(Icons.AutoMirrored.Rounded.ArrowBack, "Volver", onAtras)
            Text("Ajustes", style = MaterialTheme.typography.titleLarge)
        }
        Column(Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(22.dp)).background(Extras.s1).clickable { onBares(!estado.mostrarBares) }.padding(16.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Column(Modifier.weight(1f)) {
                    Text("Mostrar canales de hostelería", style = MaterialTheme.typography.titleMedium)
                    Text("LaLiga TV Bar, M+ #Vamos Bar… En la lista salen atenuados; en el detalle siempre aparecen aparte.",
                        color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                }
                Switch(checked = estado.mostrarBares, onCheckedChange = onBares)
            }
            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(22.dp)).background(Extras.s1).padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Datos", style = MaterialTheme.typography.titleMedium)
                val a = estado.agenda
                Text(
                    if (a == null) "Todavía no hay datos descargados." else "Generados por el motor: ${a.generatedUtc}",
                    color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium,
                )
                estado.comprobadaMs?.let {
                    Text("Última comprobación: " + haceTiempo(it, ahora.toEpochMilli()), color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                }
                estado.carga.error?.let { Text("Último error: $it", color = Extras.aviso, style = MaterialTheme.typography.bodyMedium) }
                a?.sources?.forEach { (nombre, s) ->
                    Text(
                        (if (s.ok) "✓ " else "⚠ ") + nombre + (s.error?.let { " — $it" } ?: ""),
                        color = if (s.ok) MaterialTheme.colorScheme.onSurfaceVariant else Extras.aviso, style = MaterialTheme.typography.bodySmall,
                    )
                }
                Button(onClick = onRefrescar, shape = CircleShape, modifier = Modifier.padding(top = 8.dp).height(48.dp)) { Text("Actualizar ahora") }
            }
            Text("Avisos, plataformas contratadas y «Probar aviso» llegan en la fase 5. Versión 0.4.0.",
                color = Extras.tenue, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(horizontal = 4.dp))
        }
    }
}
