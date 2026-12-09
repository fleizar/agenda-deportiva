package es.gonzalo.agenda.ui

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.os.Build
import android.provider.Settings
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.app.ActivityCompat
import es.gonzalo.agenda.tareas.Notificaciones

private fun actividad(c: Context): Activity? {
    var x: Context? = c
    while (x is ContextWrapper) {
        if (x is Activity) return x
        x = x.baseContext
    }
    return null
}

/** Abre los ajustes de notificaciones de la app en el sistema. */
fun abrirAjustesNotificaciones(contexto: Context) {
    val intent = Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
        .putExtra(Settings.EXTRA_APP_PACKAGE, contexto.packageName)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    try {
        contexto.startActivity(intent)
    } catch (e: Exception) {
        Toast.makeText(contexto, "Abre los ajustes del sistema y activa las notificaciones de Agenda", Toast.LENGTH_LONG).show()
    }
}

/**
 * Devuelve una función que consigue el permiso de notificaciones y, cuando lo hay, ejecuta la acción.
 * - Si ya está concedido: ejecuta la acción.
 * - Android 13+ y se puede preguntar: lanza el diálogo del sistema.
 * - Si se denegó para siempre (o las notificaciones están bloqueadas): abre los ajustes de notificaciones de la app.
 * La acción solo se ejecuta si el permiso se concede en el momento (al volver de ajustes, la pantalla lo vuelve a comprobar).
 */
@Composable
fun rememberPedirPermisoAvisos(): (() -> Unit) -> Unit {
    val contexto = LocalContext.current
    var pendiente by remember { mutableStateOf<(() -> Unit)?>(null) }
    val marcas = remember { contexto.getSharedPreferences("permisos", Context.MODE_PRIVATE) }
    val lanzador = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { concedido ->
        val accion = pendiente
        pendiente = null
        marcas.edit().putBoolean("pedido", true).apply()
        if (concedido) {
            accion?.invoke()
        } else {
            Toast.makeText(contexto, "Sin permiso de notificaciones no saldrán los avisos. Puedes darlo en los ajustes del sistema.", Toast.LENGTH_LONG).show()
        }
    }
    return { alConcedido ->
        if (Notificaciones.hayPermiso(contexto)) {
            alConcedido()
        } else {
            val act = actividad(contexto)
            val concedidoAntes = Build.VERSION.SDK_INT >= 33 &&
                androidx.core.content.ContextCompat.checkSelfPermission(contexto, Manifest.permission.POST_NOTIFICATIONS) ==
                android.content.pm.PackageManager.PERMISSION_GRANTED
            val puedePreguntar = Build.VERSION.SDK_INT >= 33 && !concedidoAntes &&
                (!marcas.getBoolean("pedido", false) ||
                    (act != null && ActivityCompat.shouldShowRequestPermissionRationale(act, Manifest.permission.POST_NOTIFICATIONS)))
            if (puedePreguntar) {
                pendiente = alConcedido
                lanzador.launch(Manifest.permission.POST_NOTIFICATIONS)
            } else {
                abrirAjustesNotificaciones(contexto)
            }
        }
    }
}
