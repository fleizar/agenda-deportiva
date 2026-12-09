package es.gonzalo.agenda.ui

import android.Manifest
import android.os.Build
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import es.gonzalo.agenda.tareas.Notificaciones

/**
 * Devuelve una función que pide el permiso de notificaciones (Android 13+) si falta y, cuando se concede (o ya
 * estaba concedido), ejecuta la acción. Se llama la primera vez que el usuario activa un aviso, nunca al arrancar.
 */
@Composable
fun rememberPedirPermisoAvisos(): (() -> Unit) -> Unit {
    val contexto = LocalContext.current
    var pendiente by remember { mutableStateOf<(() -> Unit)?>(null) }
    val lanzador = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { concedido ->
        val accion = pendiente
        pendiente = null
        if (concedido) {
            accion?.invoke()
        } else {
            Toast.makeText(contexto, "Sin permiso de notificaciones no saldrán los avisos. Puedes darlo en los ajustes del sistema.", Toast.LENGTH_LONG).show()
        }
    }
    return { alConcedido ->
        when {
            Notificaciones.hayPermiso(contexto) -> alConcedido()
            Build.VERSION.SDK_INT >= 33 -> {
                pendiente = alConcedido
                lanzador.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
            else -> Toast.makeText(contexto, "Las notificaciones de la app están bloqueadas en los ajustes del sistema.", Toast.LENGTH_LONG).show()
        }
    }
}
