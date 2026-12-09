package es.gonzalo.agenda.widget

import android.content.Context
import android.content.Intent
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.cornerRadius
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.color.ColorProvider
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.Row
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.padding
import androidx.glance.layout.size
import androidx.glance.layout.width
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import es.gonzalo.agenda.MainActivity
import es.gonzalo.agenda.dominio.EventoUi
import es.gonzalo.agenda.dominio.MADRID
import es.gonzalo.agenda.dominio.diaCorto
import es.gonzalo.agenda.dominio.texto
import es.gonzalo.agenda.tareas.Notificaciones
import es.gonzalo.agenda.ui.drawableEntidad
import java.time.Instant

// Mismos tonos que la app (superficie s1 y textos), en claro y en oscuro
private val FONDO = ColorProvider(day = Color(0xFFF3F4EE), night = Color(0xFF1A1B1F))
private val CHIP = ColorProvider(day = Color(0xFFE0E2DA), night = Color(0xFF2A2C31))
private val TEXTO = ColorProvider(day = Color(0xFF1A1B1F), night = Color(0xFFE4E5EA))
private val TENUE = ColorProvider(day = Color(0xFF6A6E66), night = Color(0xFF9A9EA6))
private val ACENTO = ColorProvider(day = Color(0xFF8A5F00), night = Color(0xFFF2C25B))

/** Widget «Próximo partido» 4x2: los 2-3 siguientes partidos con hora, escudo, equipos y primer canal. */
class ProximoWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val ahora = Instant.now()
        val partidos = ActualizadorWidget.proximos(context, ahora)
        val hayAgenda = ActualizadorWidget.hayAgenda(context)
        provideContent { Contenido(context, partidos, hayAgenda, ahora) }
    }
}

class ProximoWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = ProximoWidget()
}

private fun abrir(contexto: Context, id: String?) = actionStartActivity(
    Intent(contexto, MainActivity::class.java).apply {
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        if (id != null) {
            putExtra(Notificaciones.EXTRA_EVENTO, id)
            data = android.net.Uri.parse("agenda://evento/$id")   // distingue los intents de cada fila
        }
    },
)

@androidx.compose.runtime.Composable
private fun Contenido(contexto: Context, partidos: List<EventoUi>, hayAgenda: Boolean, ahora: Instant) {
    Column(
        GlanceModifier.fillMaxSize().background(FONDO).cornerRadius(28.dp).padding(horizontal = 14.dp, vertical = 10.dp)
            .clickable(abrir(contexto, null)),
    ) {
        Text("Próximos partidos", style = TextStyle(color = TENUE, fontSize = 11.sp, fontWeight = FontWeight.Medium), maxLines = 1)
        Spacer(GlanceModifier.height(4.dp))
        if (partidos.isEmpty()) {
            Box(GlanceModifier.fillMaxSize(), contentAlignment = Alignment.CenterStart) {
                Text(
                    if (hayAgenda) "No hay partidos próximos" else "Abre la app para descargar la agenda",
                    style = TextStyle(color = TEXTO, fontSize = 14.sp), maxLines = 2,
                )
            }
        } else {
            partidos.forEach { Fila(contexto, it, ahora) }
        }
    }
}

@androidx.compose.runtime.Composable
private fun Fila(contexto: Context, e: EventoUi, ahora: Instant) {
    val hoy = ahora.atZone(MADRID).toLocalDate()
    val cuando = when {
        e.tbd -> e.fecha.diaCorto() + " " + e.fecha.dayOfMonth
        e.enDirecto(ahora) -> "Ahora"
        e.fecha == hoy -> e.hora.texto()
        else -> e.fecha.diaCorto() + " " + e.hora.texto()
    }
    val canal = e.emisionesCasa.firstOrNull()?.channelName ?: "Canal por confirmar"
    Row(
        GlanceModifier.fillMaxWidth().padding(vertical = 3.dp).clickable(abrir(contexto, e.ev.id)),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            cuando, modifier = GlanceModifier.width(62.dp),
            style = TextStyle(color = if (e.enDirecto(ahora)) ACENTO else TEXTO, fontSize = 13.sp, fontWeight = FontWeight.Bold), maxLines = 1,
        )
        Insignia(e)
        Spacer(GlanceModifier.width(8.dp))
        Text(e.titulo, modifier = GlanceModifier.defaultWeight(), style = TextStyle(color = TEXTO, fontSize = 13.sp), maxLines = 1)
        Spacer(GlanceModifier.width(6.dp))
        Text(canal, style = TextStyle(color = TENUE, fontSize = 11.sp), maxLines = 1)
    }
}

/** Escudo propio si la entidad lo tiene; si no, una pastilla con su inicial. */
@androidx.compose.runtime.Composable
private fun Insignia(e: EventoUi) {
    val recurso = drawableEntidad(e.ev.entityId)
    if (recurso != null) {
        Image(ImageProvider(recurso), contentDescription = null, modifier = GlanceModifier.size(20.dp))
    } else {
        val inicial = (if (e.ev.isHome == false) e.ev.awayTeam else e.ev.homeTeam).take(1).uppercase()
        Box(GlanceModifier.size(20.dp).background(CHIP).cornerRadius(10.dp), contentAlignment = Alignment.Center) {
            Text(inicial, style = TextStyle(color = TEXTO, fontSize = 10.sp, fontWeight = FontWeight.Bold))
        }
    }
}
