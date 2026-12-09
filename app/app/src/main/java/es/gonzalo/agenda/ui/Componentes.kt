package es.gonzalo.agenda.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.SportsBasketball
import androidx.compose.material.icons.rounded.SportsSoccer
import androidx.compose.material.icons.rounded.SportsTennis
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil3.SingletonImageLoader
import coil3.compose.AsyncImage
import coil3.request.ImageRequest
import coil3.request.SuccessResult
import coil3.request.allowHardware
import coil3.toBitmap
import es.gonzalo.agenda.AgendaApp
import es.gonzalo.agenda.R
import es.gonzalo.agenda.datos.Canal
import es.gonzalo.agenda.datos.Entidad
import es.gonzalo.agenda.tema.Extras
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

// ---------- Utilidades de dibujo ----------

/** Borde discontinuo (huecos «libres», etiquetas de hora estimada…). */
fun Modifier.bordeDiscontinuo(color: Color, radio: Dp, grosor: Dp = 1.5.dp): Modifier = drawBehind {
    drawRoundRect(
        color = color,
        cornerRadius = CornerRadius(radio.toPx()),
        style = Stroke(width = grosor.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(14f, 10f))),
    )
}

/** Franja vertical de color a la izquierda de una tarjeta (la de la entidad). */
fun Modifier.franja(color: Color): Modifier = drawBehind {
    drawRoundRect(
        color = color,
        topLeft = androidx.compose.ui.geometry.Offset(0f, 12.dp.toPx()),
        size = androidx.compose.ui.geometry.Size(5.dp.toPx(), (size.height - 24.dp.toPx()).coerceAtLeast(0f)),
        cornerRadius = CornerRadius(3.dp.toPx()),
    )
}

fun iconoDeporte(deporte: String): ImageVector = when (deporte) {
    "basketball" -> Icons.Rounded.SportsBasketball
    "tennis" -> Icons.Rounded.SportsTennis
    else -> Icons.Rounded.SportsSoccer
}

// ---------- Escudos ----------

fun drawableEntidad(id: String): Int? = when (id) {
    "real_madrid" -> R.drawable.ic_entidad_real_madrid
    "alaves" -> R.drawable.ic_entidad_alaves
    "baskonia" -> R.drawable.ic_entidad_baskonia
    "alcaraz" -> R.drawable.ic_entidad_alcaraz
    else -> null
}

/** Insignia propia de la entidad (VectorDrawable de recursos/marca/svg) con su abreviatura encima. */
@Composable
fun InsigniaEntidad(entidad: Entidad, tamano: Dp, modifier: Modifier = Modifier) {
    val recurso = drawableEntidad(entidad.id)
    if (recurso == null) {
        InsigniaIniciales(entidad.name, tamano, modifier)
        return
    }
    Box(modifier.size(tamano), contentAlignment = Alignment.Center) {
        Image(painter = painterResource(recurso), contentDescription = entidad.name, modifier = Modifier.size(tamano))
        Text(
            text = entidad.abbreviation ?: entidad.name.take(3).uppercase(),
            color = Color.White,
            fontWeight = FontWeight.ExtraBold,
            fontSize = (tamano.value * 0.26f).sp,
            letterSpacing = 0.3.sp,
            modifier = Modifier.offset(y = tamano * 0.06f),
        )
    }
}

private val PalabrasVacias = setOf("fc", "cf", "cd", "ud", "bc", "kk", "sd", "ca", "real", "club", "bk", "de", "la", "el")

private fun iniciales(nombre: String): String {
    val palabras = nombre.split(" ", "-").filter { it.isNotBlank() }
    val elegida = palabras.firstOrNull { it.length > 2 && it.lowercase() !in PalabrasVacias } ?: palabras.firstOrNull() ?: "?"
    return elegida.take(3).uppercase()
}

/** Insignia circular con iniciales para rivales sin logo. El color sale del nombre. */
@Composable
fun InsigniaIniciales(nombre: String, tamano: Dp, modifier: Modifier = Modifier) {
    val tono = ((nombre.lowercase().hashCode() and 0x7fffffff) % 360).toFloat()
    val fondo = Color.hsv(tono, 0.55f, 0.62f)
    Box(modifier.size(tamano).clip(CircleShape).background(fondo), contentAlignment = Alignment.Center) {
        Text(
            iniciales(nombre), color = Color.White, fontWeight = FontWeight.ExtraBold,
            fontSize = (tamano.value * 0.30f).sp, maxLines = 1,
        )
    }
}

/**
 * Escudo de un equipo: prueba las URLs en orden (caché en disco de Coil); si ninguna carga,
 * la insignia de la entidad o, para rivales, el círculo con iniciales.
 */
@Composable
fun Escudo(nombre: String, urls: List<String>, entidad: Entidad?, tamano: Dp, modifier: Modifier = Modifier) {
    if (entidad != null && entidad.id == "alcaraz") {
        InsigniaEntidad(entidad, tamano, modifier)
        return
    }
    val lista = remember(urls) { urls.filter { it.isNotBlank() }.distinct() }
    var indice by remember(lista) { mutableIntStateOf(0) }
    if (indice < lista.size) {
        AsyncImage(
            model = lista[indice],
            contentDescription = nombre,
            contentScale = ContentScale.Fit,
            onError = { indice += 1 },
            modifier = modifier.size(tamano).padding(tamano * 0.04f),
        )
    } else if (entidad != null) {
        InsigniaEntidad(entidad, tamano, modifier)
    } else {
        InsigniaIniciales(nombre, tamano, modifier)
    }
}

// ---------- Logos de canal ----------

private suspend fun calcularBaldosaClara(contexto: android.content.Context, url: String): Boolean? = withContext(Dispatchers.IO) {
    try {
        val peticion = ImageRequest.Builder(contexto).data(url).size(96, 96).allowHardware(false).build()
        val resultado = SingletonImageLoader.get(contexto).execute(peticion)
        if (resultado !is SuccessResult) return@withContext null
        val mapa = resultado.image.toBitmap()
        val ancho = mapa.width
        val alto = mapa.height
        val pixeles = IntArray(ancho * alto)
        mapa.getPixels(pixeles, 0, ancho, 0, 0, ancho, alto)
        var suma = 0.0
        var n = 0
        for (p in pixeles) {
            val alfa = (p ushr 24) and 0xFF
            if (alfa < 128) continue
            val r = (p shr 16) and 0xFF
            val g = (p shr 8) and 0xFF
            val b = p and 0xFF
            suma += (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
            n++
        }
        if (n == 0) null else (suma / n) < 0.35   // logo oscuro -> baldosa clara
    } catch (e: Exception) {
        null
    }
}

/** Pastilla de texto cuando un canal no tiene logo (o no carga). */
@Composable
fun PastillaCanal(nombre: String, alto: Dp = 34.dp, modifier: Modifier = Modifier) {
    Box(
        modifier.height(alto).widthIn(min = alto * 1.4f).clip(RoundedCornerShape(alto * 0.28f)).background(Extras.s3).padding(horizontal = 10.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(nombre, color = MaterialTheme.colorScheme.onSurface, fontSize = (alto.value * 0.32f).coerceAtLeast(10f).sp,
            fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center)
    }
}

/**
 * Logo de canal sobre una baldosa redondeada. El fondo (claro u oscuro) se elige por la luminancia media de los
 * píxeles opacos del logo, que se calcula una vez y se guarda.
 */
@Composable
fun LogoCanal(canal: Canal?, nombre: String, alto: Dp = 34.dp, modifier: Modifier = Modifier) {
    val url = canal?.logoUrl
    if (url == null) {
        PastillaCanal(nombre, alto, modifier)
        return
    }
    val contexto = LocalContext.current
    val mosaicos = (contexto.applicationContext as AgendaApp).contenedor.mosaicos
    var claro by remember(url) { mutableStateOf(mosaicos.esClaro(url)) }
    var fallo by remember(url) { mutableStateOf(false) }
    LaunchedEffect(url) {
        if (claro == null) {
            val calculado = calcularBaldosaClara(contexto, url)
            if (calculado != null) {
                mosaicos.guardar(url, calculado)
                claro = calculado
            }
        }
    }
    if (fallo) {
        PastillaCanal(nombre, alto, modifier)
        return
    }
    val fondo = if (claro == true) Color(0xFFF3F4F6) else Color(0xFF0C0D10)
    val temaClaro = MaterialTheme.colorScheme.background.luminance() > 0.5f
    // En tema claro la baldosa clara se funde con la tarjeta: se le da un borde para que se distinga
    val borde = if (claro == true) (if (temaClaro) Color(0xFFC2C6BC) else Color(0xFFF3F4F6)) else Extras.outlineSuave
    Box(
        modifier.height(alto).widthIn(min = alto * 1.55f).clip(RoundedCornerShape(alto * 0.28f)).background(fondo)
            .border(1.dp, borde, RoundedCornerShape(alto * 0.28f)),
        contentAlignment = Alignment.Center,
    ) {
        AsyncImage(
            model = url,
            contentDescription = nombre,
            contentScale = ContentScale.Fit,
            onError = { fallo = true },
            modifier = Modifier.padding(horizontal = alto * 0.18f, vertical = alto * 0.16f)
                .heightIn(max = alto * 0.7f).widthIn(max = alto * 1.9f),
        )
    }
}

// ---------- Etiquetas ----------

@Composable
fun Etiqueta(texto: String, fondo: Color, contenido: Color, modifier: Modifier = Modifier) {
    Box(modifier.height(24.dp).clip(CircleShape).background(fondo).padding(horizontal = 10.dp), contentAlignment = Alignment.Center) {
        Text(texto, color = contenido, style = MaterialTheme.typography.labelSmall)
    }
}

@Composable
fun EtiquetaDiscontinua(texto: String, color: Color, modifier: Modifier = Modifier) {
    Box(modifier.height(24.dp).bordeDiscontinuo(color, 12.dp).padding(horizontal = 10.dp), contentAlignment = Alignment.Center) {
        Text(texto, color = color, style = MaterialTheme.typography.labelSmall)
    }
}
