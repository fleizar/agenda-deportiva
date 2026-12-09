package es.gonzalo.agenda.datos

/** Opciones de antelación del aviso, en minutos. */
val OPCIONES_AVISO = listOf(15, 30, 60, 120)
const val AVISO_DEFECTO = 60

/** Plataformas de pago que se pueden marcar en «Mis plataformas» (todas marcadas de fábrica). */
val PLATAFORMAS_PROPIAS = listOf(
    "Movistar Plus+", "DAZN", "Orange TV", "Eurosport", "HBO Max", "Netflix", "Amazon Prime Video", "ATP Tennis TV",
)

/** Todos los ajustes del usuario (DataStore). Los conjuntos vacíos significan «valores de fábrica». */
data class Ajustes(
    val filtros: Set<String> = emptySet(),                 // chips de la cabecera; vacío = Todos
    val mostrarBares: Boolean = false,
    val entidadesOcultas: Set<String> = emptySet(),        // entidades desactivadas en Ajustes
    val plataformasNo: Set<String> = emptySet(),           // plataformas desmarcadas (por defecto, todas marcadas)
    val soloPuedoVer: Boolean = false,
    val autonomicasFuera: Boolean = false,                 // autonómicas de fuera de Euskadi (TVG2, TV3…)
    val avisoMinutos: Int = AVISO_DEFECTO,
    val avisosSinEntidad: Set<String> = emptySet(),        // entidades con el aviso desactivado
    val avisosPartidoSi: Set<String> = emptySet(),         // «Avísame» activado a mano en un partido
    val avisosPartidoNo: Set<String> = emptySet(),         // aviso quitado a mano en un partido
    val tema: String = TEMA_SISTEMA,
    val forzarFuentes: Boolean = false,                    // al lanzar el motor, ignorar el intervalo mínimo (forzar=true)
) {
    /** Lo único que cambia qué avisos hay programados. */
    fun paraAvisos(): Ajustes = Ajustes(
        entidadesOcultas = entidadesOcultas, avisoMinutos = avisoMinutos, avisosSinEntidad = avisosSinEntidad,
        avisosPartidoSi = avisosPartidoSi, avisosPartidoNo = avisosPartidoNo,
    )
}

const val TEMA_SISTEMA = "sistema"
const val TEMA_CLARO = "claro"
const val TEMA_OSCURO = "oscuro"

/** ¿Hay aviso para este partido? Lo marcado a mano manda; si no, el ajuste de sus entidades. */
fun avisoActivo(ev: Evento, a: Ajustes): Boolean {
    if (ev.id in a.avisosPartidoSi) return true
    if (ev.id in a.avisosPartidoNo) return false
    val ids = ev.entityIds.ifEmpty { listOf(ev.entityId) }
    return ids.any { it !in a.entidadesOcultas && it !in a.avisosSinEntidad }
}
