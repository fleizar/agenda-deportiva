package es.gonzalo.agenda

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.DisposableEffect
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import es.gonzalo.agenda.datos.Ajustes
import es.gonzalo.agenda.datos.TEMA_CLARO
import es.gonzalo.agenda.datos.TEMA_OSCURO
import es.gonzalo.agenda.tareas.Notificaciones
import es.gonzalo.agenda.tema.AgendaTema
import es.gonzalo.agenda.ui.AgendaRoot

class MainActivity : ComponentActivity() {
    /** Partido que pide abrir un aviso (el botón «Ver detalle» o tocar la notificación). */
    private val eventoDesdeAviso = mutableStateOf<String?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        eventoDesdeAviso.value = intent?.getStringExtra(Notificaciones.EXTRA_EVENTO)
        val preferencias = (application as AgendaApp).contenedor.preferencias
        setContent {
            val ajustes by preferencias.ajustes.collectAsState(initial = Ajustes())
            val oscuro = when (ajustes.tema) {
                TEMA_CLARO -> false
                TEMA_OSCURO -> true
                else -> isSystemInDarkTheme()
            }
            // Iconos de las barras del sistema según el tema elegido (no según el del sistema)
            DisposableEffect(oscuro) {
                val transparente = android.graphics.Color.TRANSPARENT
                enableEdgeToEdge(
                    statusBarStyle = SystemBarStyle.auto(transparente, transparente) { oscuro },
                    navigationBarStyle = SystemBarStyle.auto(transparente, transparente) { oscuro },
                )
                onDispose { }
            }
            AgendaTema(oscuro = oscuro) {
                // Surface raíz: fija el color de texto por defecto (onBackground) para todo el árbol.
                // Sin ella, los Text sin color explícito salen negros también en modo oscuro.
                Surface(color = MaterialTheme.colorScheme.background, contentColor = MaterialTheme.colorScheme.onBackground) {
                    AgendaRoot(abrirEvento = eventoDesdeAviso.value, onEventoAbierto = { eventoDesdeAviso.value = null })
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        eventoDesdeAviso.value = intent.getStringExtra(Notificaciones.EXTRA_EVENTO)
    }
}
