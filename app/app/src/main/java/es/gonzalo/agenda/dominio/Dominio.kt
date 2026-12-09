package es.gonzalo.agenda.dominio

import es.gonzalo.agenda.datos.Agenda
import es.gonzalo.agenda.datos.Ajustes
import es.gonzalo.agenda.datos.Emision
import es.gonzalo.agenda.datos.Entidad
import es.gonzalo.agenda.datos.Evento
import java.time.DayOfWeek
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.TextStyle
import java.time.temporal.ChronoUnit
import java.time.temporal.TemporalAdjusters
import java.util.Locale

val MADRID: ZoneId = ZoneId.of("Europe/Madrid")
val ES: Locale = Locale("es", "ES")

/**
 * Qué emisiones se ven y cuáles puede ver el usuario según sus ajustes (Mis plataformas, autonómicas de fuera de
 * Euskadi). Con todas las plataformas marcadas no se resalta nada: no hay nada que distinguir.
 */
data class Reglas(val plataformasNo: Set<String> = emptySet(), val autonomicasFuera: Boolean = false) {
    val resaltar: Boolean get() = plataformasNo.isNotEmpty()

    fun puedeVer(b: Emision): Boolean = b.isFreeToAir || b.platform !in plataformasNo

    private fun esEuskadi(b: Emision): Boolean = b.platform.equals("EITB", ignoreCase = true) || b.channelId.startsWith("etb")

    /** Las autonómicas de fuera de Euskadi se ocultan salvo que el ajuste las pida. */
    fun visible(b: Emision): Boolean = b.venueOnly || autonomicasFuera || b.scope != "regional" || esEuskadi(b)

    companion object {
        fun de(a: Ajustes) = Reglas(a.plataformasNo, a.autonomicasFuera)
    }
}

/** Un evento con sus instantes ya interpretados (todo el JSON viaja en UTC; aquí se convierte a Madrid). */
class EventoUi(val ev: Evento, val inicio: Instant, val reglas: Reglas = Reglas()) {
    val fecha: LocalDate = inicio.atZone(MADRID).toLocalDate()
    val hora: LocalTime = inicio.atZone(MADRID).toLocalTime()
    val tbd: Boolean get() = ev.timeStatus == "tbd"
    val estimado: Boolean get() = ev.timeStatus == "estimated"
    private val duracionMin: Long = when (ev.sport) { "tennis" -> 180L; "basketball" -> 130L; else -> 120L }
    val fin: Instant = inicio.plusSeconds(duracionMin * 60)

    fun terminado(ahora: Instant) = !tbd && ahora.isAfter(fin)
    fun enDirecto(ahora: Instant) = !tbd && !ahora.isBefore(inicio) && !ahora.isAfter(fin)

    /** Emisiones en el orden de futbolenlatv (`order`); las que no lo traen, al final. */
    val emisiones: List<Emision> = ev.broadcasts.filter { reglas.visible(it) }
        .sortedWith(compareBy<Emision> { if (reglas.puedeVer(it)) 0 else 1 }.thenBy { it.order ?: Int.MAX_VALUE })
    val emisionesCasa: List<Emision> = emisiones.filter { !it.venueOnly }
    val emisionesBares: List<Emision> = emisiones.filter { it.venueOnly }
    val abierto: Boolean = emisionesCasa.any { it.isFreeToAir }
    val titulo: String get() = "${ev.homeTeam} – ${ev.awayTeam}"
}

fun Agenda.eventosUi(reglas: Reglas = Reglas()): List<EventoUi> = events.mapNotNull {
    try { EventoUi(it, Instant.parse(it.startTimeUtc), reglas) } catch (e: Exception) { null }
}.sortedBy { it.inicio }

/** Quita los partidos de entidades desactivadas y, si se pide, los que el usuario no puede ver con sus plataformas. */
fun List<EventoUi>.aplicar(a: Ajustes): List<EventoUi> = filter { e ->
    val ids = e.ev.entityIds.ifEmpty { listOf(e.ev.entityId) }
    ids.any { it !in a.entidadesOcultas } &&
        (!a.soloPuedoVer || e.emisionesCasa.isEmpty() || e.emisionesCasa.any { e.reglas.puedeVer(it) })
}

fun List<EventoUi>.filtrar(filtros: Set<String>): List<EventoUi> =
    if (filtros.isEmpty()) this else filter { e -> e.ev.entityIds.ifEmpty { listOf(e.ev.entityId) }.any { it in filtros } }

/** Entidad que juega de local y de visitante (la principal según `is_home`; la segunda, en el lado contrario). */
fun EventoUi.entidades(todas: List<Entidad>): Pair<Entidad?, Entidad?> {
    val ids = ev.entityIds.ifEmpty { listOf(ev.entityId) }
    val primera = todas.firstOrNull { it.id == ids.first() }
    val otras = ids.drop(1).mapNotNull { id -> todas.firstOrNull { it.id == id } }
    val primeraEsLocal = ev.isHome ?: (primera != null && ev.homeTeam.contains(primera.name, ignoreCase = true))
    val local = if (primeraEsLocal) primera else otras.firstOrNull()
    val visitante = if (primeraEsLocal) otras.firstOrNull() else primera
    return local to visitante
}

// ---------- Fechas y textos en español ----------

fun String.cap(): String = replaceFirstChar { it.titlecase(ES) }

fun LocalDate.diaSemana(): String = dayOfWeek.getDisplayName(TextStyle.FULL, ES).cap()
fun LocalDate.diaCorto(): String = dayOfWeek.getDisplayName(TextStyle.SHORT, ES).removeSuffix(".")
fun LocalDate.mesLargo(): String = month.getDisplayName(TextStyle.FULL, ES)
fun LocalDate.mesCorto(): String = month.getDisplayName(TextStyle.SHORT, ES).removeSuffix(".")
fun LocalDate.fechaLarga(): String = "$dayOfMonth de ${mesLargo()}"
fun LocalDate.diaYNumero(): String = "${diaCorto()} $dayOfMonth"

fun LocalTime.texto(): String = "%02d:%02d".format(hour, minute)

fun lunesDe(fecha: LocalDate): LocalDate = fecha.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY))

fun diasHasta(desde: LocalDate, hasta: LocalDate): Long = ChronoUnit.DAYS.between(desde, hasta)

/** «Hoy», «Mañana», «Jueves · en 2 días», «Sábado 19 · en 11 días», «Ayer». */
fun etiquetaDia(fecha: LocalDate, hoy: LocalDate): String {
    val d = diasHasta(hoy, fecha)
    return when {
        d == 0L -> "Hoy"
        d == 1L -> "Mañana"
        d == -1L -> "Ayer"
        d in 2..6 -> "${fecha.diaSemana()} · en $d días"
        d > 6 -> "${fecha.diaSemana()} ${fecha.dayOfMonth} · en $d días"
        else -> "${fecha.diaSemana()} ${fecha.dayOfMonth} · hace ${-d} días"
    }
}

/** «en 35 min», «en 23 h», «en 4 días»; «en directo»; «hace 2 h». */
fun cuentaAtras(inicio: Instant, ahora: Instant): String {
    val d = Duration.between(ahora, inicio)
    val min = d.toMinutes()
    return when {
        min < -180 -> "hace ${-d.toHours()} h"
        min < 0 -> "en juego"
        min < 60 -> "en ${maxOf(min, 1)} min"
        min < 48 * 60 -> "en ${d.toHours()} h"
        else -> "en ${d.toDays()} días"
    }
}

/** «Faltan 23 h 36 min». */
fun faltan(inicio: Instant, ahora: Instant): String {
    val d = Duration.between(ahora, inicio)
    val min = d.toMinutes().coerceAtLeast(0)
    val dias = min / (24 * 60)
    val horas = (min % (24 * 60)) / 60
    val m = min % 60
    return when {
        dias > 0 -> "Faltan $dias d $horas h"
        horas > 0 -> "Faltan $horas h $m min"
        else -> "Faltan $m min"
    }
}

fun haceTiempo(desdeMs: Long, ahoraMs: Long): String {
    val min = ((ahoraMs - desdeMs) / 60000).coerceAtLeast(0)
    return when {
        min < 1 -> "ahora mismo"
        min < 60 -> "hace $min min"
        min < 48 * 60 -> "hace ${min / 60} h"
        else -> "hace ${min / (24 * 60)} días"
    }
}

// ---------- Lista ----------

sealed interface ElementoLinea {
    val fecha: LocalDate

    data class Dia(override val fecha: LocalDate, val eventos: List<EventoUi>) : ElementoLinea

    /** Días consecutivos sin partidos entre dos días con partidos. */
    data class Hueco(override val fecha: LocalDate, val hasta: LocalDate) : ElementoLinea {
        val dias: Long get() = diasHasta(fecha, hasta) + 1
    }
}

fun construirLinea(eventos: List<EventoUi>, hoy: LocalDate): List<ElementoLinea> {
    val grupos = eventos.groupBy { it.fecha }.toSortedMap()
    val salida = ArrayList<ElementoLinea>()
    var previo: LocalDate? = null
    for ((fecha, lista) in grupos) {
        if (fecha.isAfter(hoy) && (previo == null || previo.isBefore(hoy))) {
            salida += ElementoLinea.Hueco(hoy, fecha.minusDays(1))
        } else if (previo != null && diasHasta(previo, fecha) > 1) {
            salida += ElementoLinea.Hueco(previo.plusDays(1), fecha.minusDays(1))
        }
        salida += ElementoLinea.Dia(fecha, lista)
        previo = fecha
    }
    return salida
}

fun textoHueco(h: ElementoLinea.Hueco): Pair<String, String> {
    val n = h.dias
    val prefijo = if (n == 1L) "1 día sin partidos" else "$n días sin partidos"
    val detalle = if (n == 1L) h.fecha.diaSemana().lowercase(ES) + " ${h.fecha.dayOfMonth}"
    else "del ${h.fecha.diaCorto()} ${h.fecha.dayOfMonth} al ${h.hasta.diaCorto()} ${h.hasta.dayOfMonth}"
    return prefijo to detalle
}

fun proximo(eventos: List<EventoUi>, ahora: Instant): EventoUi? =
    eventos.firstOrNull { !it.terminado(ahora) }

class ResumenSemana(val total: Int, val conPartidos: List<Boolean>, val dias: List<LocalDate>, val libre: LocalDate?)

fun resumenSemana(eventos: List<EventoUi>, hoy: LocalDate): ResumenSemana {
    val lunes = lunesDe(hoy)
    val dias = (0..6).map { lunes.plusDays(it.toLong()) }
    val porDia = eventos.groupBy { it.fecha }
    val total = dias.sumOf { porDia[it]?.size ?: 0 }
    val libre = dias.firstOrNull { !it.isBefore(hoy) && porDia[it].isNullOrEmpty() }
    return ResumenSemana(total, dias.map { !porDia[it].isNullOrEmpty() }, dias, libre)
}

// ---------- Calendario ----------

const val DIAS_VENTANA = 15

class SemanaCal(val lunes: LocalDate, val cabeceraMes: LocalDate?)

/** Semanas desde la actual hasta cubrir `meses` meses por delante (y todos los eventos). */
fun semanasCalendario(hoy: LocalDate, eventos: List<EventoUi>, mesesMinimos: Int = 3): List<SemanaCal> {
    val ultimoEvento = eventos.maxOfOrNull { it.fecha } ?: hoy
    val tope = maxOf(ultimoEvento, hoy.plusMonths(mesesMinimos.toLong())).with(TemporalAdjusters.lastDayOfMonth())
    val salida = ArrayList<SemanaCal>()
    var lunes = lunesDe(hoy)
    var primera = true
    var pendiente: LocalDate? = null   // mes nuevo que empieza dentro de la primera semana: su cabecera va en la siguiente
    while (!lunes.isAfter(tope)) {
        val dia1 = (0..6).map { lunes.plusDays(it.toLong()) }.firstOrNull { it.dayOfMonth == 1 }
        val cabecera: LocalDate? = if (primera) {
            pendiente = dia1
            hoy
        } else if (pendiente != null) {
            val p = pendiente
            pendiente = null
            p
        } else {
            dia1
        }
        primera = false
        salida += SemanaCal(lunes, cabecera)
        lunes = lunes.plusDays(7)
    }
    return salida
}

fun diasLibresVentana(eventos: List<EventoUi>, hoy: LocalDate): Int {
    val con = eventos.map { it.fecha }.toSet()
    return (0 until DIAS_VENTANA).count { hoy.plusDays(it.toLong()) !in con }
}
