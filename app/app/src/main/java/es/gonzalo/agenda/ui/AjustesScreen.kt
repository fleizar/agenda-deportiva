package es.gonzalo.agenda.ui

import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import es.gonzalo.agenda.datos.OPCIONES_AVISO
import es.gonzalo.agenda.datos.PLATAFORMAS_PROPIAS
import es.gonzalo.agenda.datos.TEMA_CLARO
import es.gonzalo.agenda.datos.TEMA_OSCURO
import es.gonzalo.agenda.datos.TEMA_SISTEMA
import es.gonzalo.agenda.datos.URL_AGENDA
import es.gonzalo.agenda.dominio.ES
import es.gonzalo.agenda.dominio.MADRID
import es.gonzalo.agenda.dominio.diaCorto
import es.gonzalo.agenda.dominio.haceTiempo
import es.gonzalo.agenda.tareas.Notificaciones
import es.gonzalo.agenda.tema.Extras
import java.time.Instant
import java.time.format.DateTimeFormatter

private val NOMBRE_FUENTES = mapOf(
    "futbolenlatv" to "futbolenlatv (calendario y canales)", "espn" to "ESPN (fútbol y tenis)", "euroliga" to "Euroliga (calendario)",
    "epg_doblem" to "Guía de TV (dobleM)", "epg_tdtchannels" to "Guía de TV de respaldo",
    "clasif_laliga" to "Clasificación de LaLiga", "clasif_champions" to "Clasificación de la Champions",
    "clasif_liga_endesa" to "Clasificación de la Liga Endesa", "clasif_euroliga" to "Clasificación de la Euroliga",
    "ranking_atp" to "Ranking ATP",
)

private val FORMATO_FECHA = DateTimeFormatter.ofPattern("d MMM HH:mm", ES)

private fun fechaHora(utc: String?): String? = try {
    if (utc == null) null else FORMATO_FECHA.format(Instant.parse(utc).atZone(MADRID))
} catch (e: Exception) {
    null
}

@Composable
private fun Seccion(titulo: String, contenido: @Composable () -> Unit) {
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(22.dp)).background(Extras.s1).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text(titulo, style = MaterialTheme.typography.titleMedium)
        contenido()
    }
}

@Composable
private fun FilaInterruptor(titulo: String, descripcion: String?, marcado: Boolean, onCambia: (Boolean) -> Unit, icono: (@Composable () -> Unit)? = null) {
    Row(
        Modifier.fillMaxWidth().clickable { onCambia(!marcado) }.padding(vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        icono?.invoke()
        Column(Modifier.weight(1f)) {
            Text(titulo, style = MaterialTheme.typography.bodyLarge)
            if (descripcion != null) Text(descripcion, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
        }
        Switch(checked = marcado, onCheckedChange = onCambia)
    }
}

@Composable
private fun ChipOpcion(texto: String, marcado: Boolean, onClick: () -> Unit) {
    Row(
        Modifier.height(40.dp).clip(CircleShape)
            .background(if (marcado) MaterialTheme.colorScheme.primaryContainer else Color.Transparent)
            .border(1.dp, if (marcado) Color.Transparent else MaterialTheme.colorScheme.outline, CircleShape)
            .clickable(onClick = onClick).padding(horizontal = 14.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (marcado) Icon(Icons.Rounded.Check, null, modifier = Modifier.size(18.dp), tint = MaterialTheme.colorScheme.onPrimaryContainer)
        Text(texto, style = MaterialTheme.typography.labelLarge, color = if (marcado) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurface)
    }
}

/** La URL del calendario `.ics` va junto al `agenda.json` del mismo origen. */
private fun urlIcal(urlOrigen: String): String =
    if (urlOrigen.endsWith("agenda.json")) urlOrigen.removeSuffix("agenda.json") + "agenda.ics"
    else URL_AGENDA.removeSuffix("agenda.json") + "agenda.ics"

/** «3 avisos programados · próximo: Real Madrid – Alavés, hoy 19:45». */
private fun textoProgramados(r: es.gonzalo.agenda.tareas.Avisos.Resumen, agenda: es.gonzalo.agenda.datos.Agenda?, ahora: Instant): String {
    if (r.total == 0) return "0 avisos programados"
    val n = if (r.total == 1) "1 aviso programado" else "${r.total} avisos programados"
    val aviso = r.proximoAviso ?: return n
    val ev = agenda?.events?.firstOrNull { it.id == r.proximoId }
    val z = aviso.atZone(MADRID)
    val hoy = ahora.atZone(MADRID).toLocalDate()
    val dia = when (z.toLocalDate()) {
        hoy -> "hoy"
        hoy.plusDays(1) -> "mañana"
        else -> z.toLocalDate().diaCorto() + " " + z.dayOfMonth
    }
    val hora = "%02d:%02d".format(z.hour, z.minute)
    val partido = ev?.let { "${it.homeTeam} – ${it.awayTeam}, " } ?: ""
    return "$n · próximo: $partido$dia $hora"
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AjustesScreen(estado: UiState, ahora: Instant, vm: AgendaViewModel, onAtras: () -> Unit) {
    BackHandler(onBack = onAtras)
    val contexto = LocalContext.current
    val a = estado.ajustes
    val agenda = estado.agenda
    val pedirPermiso = rememberPedirPermisoAvisos()
    var revision by remember { mutableIntStateOf(0) }   // vuelve a comprobar el permiso al volver de los ajustes del sistema
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { revision++ }
    val permiso = remember(revision, a.avisoMinutos) { Notificaciones.hayPermiso(contexto) }
    val programados by vm.avisosProgramados.collectAsState()
    val portapapeles = LocalClipboardManager.current
    var dialogoIcal by remember { mutableStateOf(false) }
    val hayToken by vm.hayToken.collectAsState()
    val ambito = rememberCoroutineScope()
    var tokenTexto by remember { mutableStateOf("") }
    var resultadoToken by remember { mutableStateOf<String?>(null) }
    var comprobando by remember { mutableStateOf(false) }
    val version = remember { try { contexto.packageManager.getPackageInfo(contexto.packageName, 0).versionName } catch (e: Exception) { null } ?: "?" }

    if (dialogoIcal) {
        AlertDialog(
            onDismissRequest = { dialogoIcal = false },
            confirmButton = { TextButton(onClick = { dialogoIcal = false }) { Text("Entendido") } },
            title = { Text("Dirección copiada") },
            text = {
                Text(
                    "He copiado la dirección del calendario. Para suscribirte:\n\n" +
                        "1. Abre Google Calendar en el navegador del ordenador (calendar.google.com); la app del móvil no permite suscribirse.\n" +
                        "2. A la izquierda, junto a «Otros calendarios», pulsa «+» y elige «Desde URL».\n" +
                        "3. Pega la dirección y pulsa «Añadir calendario».\n\n" +
                        "Cada partido lleva un aviso 60 minutos antes. Google tarda unas horas en actualizarlo.",
                )
            },
        )
    }

    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding().navigationBarsPadding()) {
        Row(Modifier.fillMaxWidth().padding(16.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            BotonIcono(Icons.AutoMirrored.Rounded.ArrowBack, "Volver", onAtras)
            Text("Ajustes", style = MaterialTheme.typography.titleLarge)
        }
        Column(Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            // ---- Entidades ----
            Seccion("Entidades activas") {
                if (agenda == null) Text("Se mostrarán cuando se descargue la agenda.", color = Extras.tenue, style = MaterialTheme.typography.bodyMedium)
                agenda?.entities?.forEach { ent ->
                    FilaInterruptor(
                        ent.name, null, ent.id !in a.entidadesOcultas, { vm.entidadActiva(ent.id, it) },
                        icono = { Escudo(ent.name, ent.crestUrls, ent, 32.dp) },
                    )
                }
            }
            // ---- Mis plataformas ----
            Seccion("Mis plataformas") {
                Text(
                    "Marca las que tienes. Las emisiones que puedes ver se resaltan y salen primero.",
                    color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium,
                )
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    PLATAFORMAS_PROPIAS.forEach { p ->
                        val marcada = p !in a.plataformasNo
                        ChipOpcion(p, marcada) { vm.plataformaMarcada(p, !marcada) }
                    }
                }
                FilaInterruptor(
                    "Solo lo que puedo ver", "Oculta los partidos que no se emiten en ninguna de tus plataformas.",
                    a.soloPuedoVer, vm::soloPuedoVer,
                )
            }
            // ---- Canales ----
            Seccion("Canales") {
                FilaInterruptor(
                    "Autonómicas de fuera de Euskadi", "TVG2, TV3, Aragón TV… Las de ETB se muestran siempre.",
                    a.autonomicasFuera, vm::autonomicasFuera,
                )
                FilaInterruptor(
                    "Mostrar canales de hostelería", "LaLiga TV Bar, M+ #Vamos Bar… En la lista salen atenuados; en el detalle siempre aparecen aparte.",
                    a.mostrarBares, vm::mostrarBares,
                )
            }
            // ---- Avisos ----
            Seccion("Avisos") {
                if (!permiso) {
                    Row(
                        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Extras.aviso.copy(alpha = 0.16f)).padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        Text("Falta el permiso de notificaciones", color = Extras.aviso, style = MaterialTheme.typography.labelLarge, modifier = Modifier.weight(1f))
                        TextButton(onClick = { pedirPermiso { revision++; vm.reprogramarAvisos() } }) { Text("Conceder") }
                    }
                }
                Text(
                    textoProgramados(programados, agenda, ahora),
                    color = MaterialTheme.colorScheme.onSurface, style = MaterialTheme.typography.bodyLarge,
                )
                Text("Cuánto antes", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    OPCIONES_AVISO.forEach { m ->
                        ChipOpcion(if (m < 60) "$m min" else "${m / 60} h", a.avisoMinutos == m) {
                            vm.avisoMinutos(m)
                            pedirPermiso { }
                        }
                    }
                }
                Text("Avisar de los partidos de", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                agenda?.entities?.filter { it.id !in a.entidadesOcultas }?.forEach { ent ->
                    FilaInterruptor(
                        ent.name, null, ent.id !in a.avisosSinEntidad,
                        { activo -> vm.avisoEntidad(ent.id, activo); if (activo) pedirPermiso { } },
                        icono = { Escudo(ent.name, ent.crestUrls, ent, 28.dp) },
                    )
                }
                Button(
                    onClick = {
                        pedirPermiso {
                            val ok = vm.probarAviso()
                            if (!ok) Toast.makeText(contexto, "No se ha podido mostrar el aviso: revisa las notificaciones de la app", Toast.LENGTH_LONG).show()
                        }
                    },
                    shape = CircleShape, modifier = Modifier.height(48.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = Extras.s3, contentColor = MaterialTheme.colorScheme.onSurface),
                ) { Text("Probar aviso") }
                Text(
                    "El aviso llega con unos minutos de margen, porque la app no usa alarmas exactas. Al saltar, comprueba la hora y el canal vigentes.",
                    color = Extras.tenue, style = MaterialTheme.typography.bodySmall,
                )
            }
            // ---- Tema ----
            Seccion("Tema") {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    ChipOpcion("Sistema", a.tema == TEMA_SISTEMA) { vm.tema(TEMA_SISTEMA) }
                    ChipOpcion("Claro", a.tema == TEMA_CLARO) { vm.tema(TEMA_CLARO) }
                    ChipOpcion("Oscuro", a.tema == TEMA_OSCURO) { vm.tema(TEMA_OSCURO) }
                }
            }
            // ---- Datos ----
            Seccion("Datos") {
                var url by remember(estado.urlOrigen) { mutableStateOf(estado.urlOrigen) }
                OutlinedTextField(
                    value = url, onValueChange = { url = it }, label = { Text("URL de origen de los datos") },
                    singleLine = false, modifier = Modifier.fillMaxWidth(), keyboardOptions = androidx.compose.foundation.text.KeyboardOptions(keyboardType = KeyboardType.Uri),
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TextButton(
                        enabled = url.trim() != estado.urlOrigen,
                        onClick = {
                            if (url.trim().startsWith("https://")) vm.cambiarUrl(url)
                            else Toast.makeText(contexto, "La URL debe empezar por https://", Toast.LENGTH_SHORT).show()
                        },
                    ) { Text("Guardar y actualizar") }
                    TextButton(enabled = estado.urlOrigen != URL_AGENDA, onClick = { url = URL_AGENDA; vm.cambiarUrl(URL_AGENDA) }) { Text("Restablecer") }
                }
                Text(
                    if (agenda == null) "Todavía no hay datos descargados." else "Generados por el motor: " + (fechaHora(agenda.generatedUtc) ?: agenda.generatedUtc),
                    color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium,
                )
                estado.comprobadaMs?.let {
                    Text("Última comprobación: " + haceTiempo(it, ahora.toEpochMilli()), color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                }
                estado.carga.error?.let { Text("Último error: $it", color = Extras.aviso, style = MaterialTheme.typography.bodyMedium) }
                Text(
                    "Los datos se descargan al abrir la app (si tienen más de 1 h), al tirar hacia abajo y con este botón. No hay descargas periódicas en segundo plano.",
                    color = Extras.tenue, style = MaterialTheme.typography.bodySmall,
                )
                if (!hayToken) {
                    Text("Configura el token para actualizar las fuentes al momento (más abajo: «Actualizar desde el móvil»).", color = Extras.tenue, style = MaterialTheme.typography.bodySmall)
                }
                Button(onClick = vm::refrescar, enabled = !estado.carga.cargando, shape = CircleShape, modifier = Modifier.height(48.dp)) {
                    Text(if (estado.carga.cargando) "Actualizando…" else "Actualizar ahora")
                }
                Button(
                    onClick = {
                        portapapeles.setText(AnnotatedString(urlIcal(estado.urlOrigen)))
                        dialogoIcal = true
                    },
                    shape = CircleShape, modifier = Modifier.height(48.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = Extras.s3, contentColor = MaterialTheme.colorScheme.onSurface),
                ) { Text("Suscribirse en Google Calendar") }
            }
            // ---- Actualizar desde el móvil ----
            Seccion("Actualizar desde el móvil") {
                Text(
                    if (hayToken) "Token guardado (cifrado en este móvil). «Actualizar ahora», tirar de la lista y abrir la app con datos de más de 3 h lanzan el motor y descargan los datos nuevos."
                    else "Configura el token para actualizar las fuentes al momento.",
                    color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium,
                )
                OutlinedTextField(
                    value = tokenTexto, onValueChange = { tokenTexto = it; resultadoToken = null },
                    label = { Text(if (hayToken) "Token nuevo (opcional)" else "Token de GitHub") },
                    singleLine = true, modifier = Modifier.fillMaxWidth(),
                    visualTransformation = PasswordVisualTransformation(),
                    keyboardOptions = androidx.compose.foundation.text.KeyboardOptions(keyboardType = KeyboardType.Password),
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TextButton(
                        enabled = !comprobando && (tokenTexto.isNotBlank() || hayToken),
                        onClick = {
                            val guardado = tokenTexto.isBlank() || vm.guardarToken(tokenTexto)
                            if (!guardado) {
                                resultadoToken = "No se ha podido guardar el token cifrado"
                            } else {
                                tokenTexto = ""
                                comprobando = true
                                resultadoToken = "Comprobando…"
                                ambito.launch {
                                    resultadoToken = vm.comprobarToken() ?: "Token correcto"
                                    comprobando = false
                                }
                            }
                        },
                    ) { Text("Comprobar") }
                    TextButton(enabled = hayToken, onClick = { vm.borrarToken(); tokenTexto = ""; resultadoToken = "Token borrado" }) { Text("Borrar token") }
                }
                resultadoToken?.let {
                    Text(it, style = MaterialTheme.typography.bodyMedium, color = if (it == "Token correcto" || it == "Token borrado" || it == "Comprobando…") MaterialTheme.colorScheme.onSurface else Extras.aviso)
                }
                FilaInterruptor(
                    "Forzar todas las fuentes", "Ignora el intervalo mínimo de 2 h 45 min entre descargas de cada fuente. Déjalo apagado salvo que haga falta.",
                    a.forzarFuentes, vm::forzarFuentes,
                )
                Text(
                    "Cómo crear el token, desde el navegador del móvil: github.com › tu foto › Settings › Developer settings › Personal access tokens › Fine-grained tokens › Generate new token. " +
                        "Repository access: Only select repositories › fleizar/agenda-deportiva. Permissions: Actions = Read and write y Contents = Read-only. " +
                        "Generate token, cópialo y pégalo aquí. Se guarda cifrado, no sale del móvil salvo hacia GitHub y no entra en las copias de seguridad.",
                    color = Extras.tenue, style = MaterialTheme.typography.bodySmall,
                )
            }
            // ---- Estado de las fuentes ----
            Seccion("Estado de las fuentes") {
                if (agenda == null || agenda.sources.isEmpty()) {
                    Text("Sin información todavía.", color = Extras.tenue, style = MaterialTheme.typography.bodyMedium)
                }
                agenda?.sources?.entries?.sortedBy { NOMBRE_FUENTES[it.key] ?: it.key }?.forEach { (nombre, s) ->
                    val ultimo = fechaHora(s.lastOkUtc)
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(
                            (if (s.ok) "✓ " else "⚠ ") + (NOMBRE_FUENTES[nombre] ?: nombre),
                            color = if (s.ok) MaterialTheme.colorScheme.onSurface else Extras.aviso, style = MaterialTheme.typography.bodyLarge,
                        )
                        Text(
                            if (s.ok) "Correcta" + (ultimo?.let { " · dato del $it" } ?: "")
                            else (s.error ?: "Con errores") + (ultimo?.let { " · último dato bueno: $it" } ?: ""),
                            color = if (s.ok) MaterialTheme.colorScheme.onSurfaceVariant else Extras.aviso, style = MaterialTheme.typography.bodySmall,
                        )
                        s.aviso?.let { Text(it, color = Extras.tenue, style = MaterialTheme.typography.bodySmall) }
                    }
                }
            }
            Text("Agenda Deportiva · versión $version", color = Extras.tenue, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(horizontal = 4.dp))
        }
    }
}
