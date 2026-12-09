package es.gonzalo.agenda

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import es.gonzalo.agenda.tema.AgendaTema
import es.gonzalo.agenda.ui.AgendaRoot

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            AgendaTema {
                AgendaRoot()
            }
        }
    }
}
