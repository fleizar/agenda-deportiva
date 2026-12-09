package es.gonzalo.agenda.datos

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.almacen by preferencesDataStore(name = "ajustes")

/** Filtros y ajustes en DataStore. Un conjunto de filtros vacío significa «Todos». */
class Preferencias(private val context: Context) {
    private val claveFiltros = stringSetPreferencesKey("filtros_entidades")
    private val claveBares = booleanPreferencesKey("mostrar_bares")

    val filtros: Flow<Set<String>> = context.almacen.data.map { it[claveFiltros] ?: emptySet() }
    val mostrarBares: Flow<Boolean> = context.almacen.data.map { it[claveBares] ?: false }

    suspend fun guardarFiltros(valor: Set<String>) {
        context.almacen.edit { it[claveFiltros] = valor }
    }

    suspend fun guardarMostrarBares(valor: Boolean) {
        context.almacen.edit { it[claveBares] = valor }
    }
}
