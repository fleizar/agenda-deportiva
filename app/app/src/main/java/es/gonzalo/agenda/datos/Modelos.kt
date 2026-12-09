package es.gonzalo.agenda.datos

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** Contrato `agenda.json` (versión 1.x). La app ignora los campos que no conoce. */
@Serializable
data class Agenda(
    @SerialName("schema_version") val schemaVersion: String = "1.0",
    @SerialName("generated_utc") val generatedUtc: String,
    val timezone: String = "Europe/Madrid",
    val sources: Map<String, EstadoFuente> = emptyMap(),
    val channels: List<Canal> = emptyList(),
    val entities: List<Entidad> = emptyList(),
    val events: List<Evento> = emptyList(),
)

@Serializable
data class EstadoFuente(
    val ok: Boolean = true,
    @SerialName("last_ok_utc") val lastOkUtc: String? = null,
    val events: Int = 0,
    val error: String? = null,
    val aviso: String? = null,
)

@Serializable
data class Dial(val movistar: Int? = null, val orange: Int? = null)

@Serializable
data class Canal(
    val id: String,
    val name: String,
    val platform: String = "",
    @SerialName("is_free_to_air") val isFreeToAir: Boolean = false,
    val scope: String = "national",
    @SerialName("venue_only") val venueOnly: Boolean = false,
    val dial: Dial? = null,
    @SerialName("logo_url") val logoUrl: String? = null,
)

@Serializable
data class Entidad(
    val id: String,
    val name: String,
    val abbreviation: String? = null,
    val sport: String = "football",
    val shape: String? = null,
    val colors: Map<String, String> = emptyMap(),
    @SerialName("crest_urls") val crestUrls: List<String> = emptyList(),
    @SerialName("fallback_svg") val fallbackSvg: String? = null,
)

@Serializable
data class Emision(
    @SerialName("channel_id") val channelId: String,
    @SerialName("channel_name") val channelName: String,
    val platform: String = "",
    @SerialName("is_free_to_air") val isFreeToAir: Boolean = false,
    val scope: String = "national",
    val dial: Dial? = null,
    val confidence: String = "confirmed",
    val sources: List<String> = emptyList(),
    val note: String? = null,
    @SerialName("venue_only") val venueOnly: Boolean = false,
    val order: Int? = null,
)

@Serializable
data class Evento(
    val id: String,
    @SerialName("entity_id") val entityId: String,
    @SerialName("entity_ids") val entityIds: List<String> = emptyList(),
    val sport: String,
    val competition: String,
    val stage: String? = null,
    @SerialName("home_team") val homeTeam: String,
    @SerialName("away_team") val awayTeam: String,
    @SerialName("is_home") val isHome: Boolean? = null,
    val venue: String? = null,
    @SerialName("start_time_utc") val startTimeUtc: String,
    @SerialName("time_status") val timeStatus: String = "confirmed",
    @SerialName("time_note") val timeNote: String? = null,
    @SerialName("home_logo_url") val homeLogoUrl: String? = null,
    @SerialName("away_logo_url") val awayLogoUrl: String? = null,
    val broadcasts: List<Emision> = emptyList(),
    val sources: List<String> = emptyList(),
    @SerialName("last_updated_utc") val lastUpdatedUtc: String? = null,
)

val JsonAgenda = Json {
    ignoreUnknownKeys = true
    coerceInputValues = true
    isLenient = true
}
