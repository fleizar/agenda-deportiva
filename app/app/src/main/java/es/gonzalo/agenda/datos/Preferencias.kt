package es.gonzalo.agenda.datos

import android.content.Context
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.almacen by preferencesDataStore(name = "ajustes")

/** Filtros y ajustes en DataStore. */
class Preferencias(private val context: Context) {
    private val kFiltros = stringSetPreferencesKey("filtros_entidades")
    private val kBares = booleanPreferencesKey("mostrar_bares")
    private val kOcultas = stringSetPreferencesKey("entidades_ocultas")
    private val kPlataformasNo = stringSetPreferencesKey("plataformas_no")
    private val kSoloPuedoVer = booleanPreferencesKey("solo_puedo_ver")
    private val kAutonomicas = booleanPreferencesKey("autonomicas_fuera")
    private val kAvisoMin = intPreferencesKey("aviso_minutos")
    private val kAvisosSin = stringSetPreferencesKey("avisos_sin_entidad")
    private val kAvisoSi = stringSetPreferencesKey("aviso_partido_si")
    private val kAvisoNo = stringSetPreferencesKey("aviso_partido_no")
    private val kTema = stringPreferencesKey("tema")
    private val kForzar = booleanPreferencesKey("forzar_fuentes")

    val ajustes: Flow<Ajustes> = context.almacen.data.map { p ->
        Ajustes(
            filtros = p[kFiltros] ?: emptySet(),
            mostrarBares = p[kBares] ?: false,
            entidadesOcultas = p[kOcultas] ?: emptySet(),
            plataformasNo = p[kPlataformasNo] ?: emptySet(),
            soloPuedoVer = p[kSoloPuedoVer] ?: false,
            autonomicasFuera = p[kAutonomicas] ?: false,
            avisoMinutos = (p[kAvisoMin] ?: AVISO_DEFECTO).takeIf { it in OPCIONES_AVISO } ?: AVISO_DEFECTO,
            avisosSinEntidad = p[kAvisosSin] ?: emptySet(),
            avisosPartidoSi = p[kAvisoSi] ?: emptySet(),
            avisosPartidoNo = p[kAvisoNo] ?: emptySet(),
            tema = p[kTema] ?: TEMA_SISTEMA,
            forzarFuentes = p[kForzar] ?: false,
        )
    }

    private suspend fun <T> poner(clave: Preferences.Key<T>, valor: T) {
        context.almacen.edit { it[clave] = valor }
    }

    private suspend fun enConjunto(clave: Preferences.Key<Set<String>>, valor: String, presente: Boolean) {
        context.almacen.edit { p ->
            val actual = p[clave] ?: emptySet()
            p[clave] = if (presente) actual + valor else actual - valor
        }
    }

    suspend fun guardarFiltros(valor: Set<String>) = poner(kFiltros, valor)
    suspend fun guardarMostrarBares(valor: Boolean) = poner(kBares, valor)
    suspend fun entidadActiva(id: String, activa: Boolean) = enConjunto(kOcultas, id, !activa)
    suspend fun plataformaMarcada(nombre: String, marcada: Boolean) = enConjunto(kPlataformasNo, nombre, !marcada)
    suspend fun soloPuedoVer(valor: Boolean) = poner(kSoloPuedoVer, valor)
    suspend fun autonomicasFuera(valor: Boolean) = poner(kAutonomicas, valor)
    suspend fun avisoMinutos(valor: Int) = poner(kAvisoMin, valor)
    suspend fun avisoEntidad(id: String, activo: Boolean) = enConjunto(kAvisosSin, id, !activo)
    suspend fun tema(valor: String) = poner(kTema, valor)
    suspend fun forzarFuentes(valor: Boolean) = poner(kForzar, valor)

    /** «Avísame» en un partido: queda marcado a mano (sí o no) y manda sobre el ajuste de la entidad. */
    suspend fun avisoPartido(id: String, activo: Boolean) {
        context.almacen.edit { p ->
            p[kAvisoSi] = (p[kAvisoSi] ?: emptySet()).let { if (activo) it + id else it - id }
            p[kAvisoNo] = (p[kAvisoNo] ?: emptySet()).let { if (activo) it - id else it + id }
        }
    }

    /** Olvida las marcas a mano de partidos que ya no están en la agenda. */
    suspend fun podarAvisosPartido(vigentes: Set<String>) {
        context.almacen.edit { p ->
            val si = p[kAvisoSi] ?: emptySet()
            val no = p[kAvisoNo] ?: emptySet()
            if (si.any { it !in vigentes }) p[kAvisoSi] = si.filter { it in vigentes }.toSet()
            if (no.any { it !in vigentes }) p[kAvisoNo] = no.filter { it in vigentes }.toSet()
        }
    }
}
