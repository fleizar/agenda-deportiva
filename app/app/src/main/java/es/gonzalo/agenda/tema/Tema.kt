package es.gonzalo.agenda.tema

import android.graphics.Color as AColor
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.materialkolor.dynamicColorScheme

/** Semilla verde; el terciario turquesa sale de desplazar su tono unos 65°. */
val Semilla = Color(0xFF35721E)

/** Colores que Material 3 no tiene: superficies escalonadas, avisos y colores de entidad. */
@Immutable
class Extra(
    val s1: Color,
    val s2: Color,
    val s3: Color,
    val s4: Color,
    val outlineSuave: Color,
    val tenue: Color,
    val aviso: Color,
    val realMadrid: Color,
    val alaves: Color,
    val baskonia: Color,
    val alcaraz: Color,
)

private val ExtraOscuro = Extra(
    s1 = Color(0xFF1A1B1F), s2 = Color(0xFF212227), s3 = Color(0xFF2A2C31), s4 = Color(0xFF33353B),
    outlineSuave = Color(0xFF2E3036), tenue = Color(0xFF6F737B), aviso = Color(0xFFF2C25B),
    realMadrid = Color(0xFFFEBE10), alaves = Color(0xFF2FA4E7), baskonia = Color(0xFFE5484D), alcaraz = Color(0xFFD4F039),
)

private val ExtraClaro = Extra(
    s1 = Color(0xFFF3F4EE), s2 = Color(0xFFEAEBE4), s3 = Color(0xFFE0E2DA), s4 = Color(0xFFD6D8CF),
    outlineSuave = Color(0xFFD8DAD2), tenue = Color(0xFF7A7E76), aviso = Color(0xFF8A5F00),
    realMadrid = Color(0xFFC99700), alaves = Color(0xFF0B72B5), baskonia = Color(0xFFC62F36), alcaraz = Color(0xFF7C9A00),
)

val LocalExtra = staticCompositionLocalOf { ExtraOscuro }

val Extras: Extra
    @Composable @ReadOnlyComposable get() = LocalExtra.current

private val EsquemaOscuro: ColorScheme = darkColorScheme(
    primary = Color(0xFF9CD67E), onPrimary = Color(0xFF12380A),
    primaryContainer = Color(0xFF22501A), onPrimaryContainer = Color(0xFFBDF3A0),
    secondary = Color(0xFFB9CCAE), onSecondary = Color(0xFF253420),
    secondaryContainer = Color(0xFF3B4B35), onSecondaryContainer = Color(0xFFD5E8CA),
    tertiary = Color(0xFF7FD0E6), onTertiary = Color(0xFF003641),
    tertiaryContainer = Color(0xFF0F4C5B), onTertiaryContainer = Color(0xFFB6ECFF),
    background = Color(0xFF121316), onBackground = Color(0xFFE4E4E8),
    surface = Color(0xFF121316), onSurface = Color(0xFFE4E4E8),
    surfaceVariant = Color(0xFF2A2C31), onSurfaceVariant = Color(0xFFA6A9B1),
    outline = Color(0xFF45484F), outlineVariant = Color(0xFF2E3036),
    surfaceContainerLowest = Color(0xFF0C0D10), surfaceContainerLow = Color(0xFF1A1B1F),
    surfaceContainer = Color(0xFF212227), surfaceContainerHigh = Color(0xFF2A2C31),
    surfaceContainerHighest = Color(0xFF33353B),
    error = Color(0xFFFFB4AB), onError = Color(0xFF690005),
)

/** Esquema claro desde la semilla con MaterialKolor; el terciario viene de la misma semilla con el tono +65°. */
private fun esquemaClaro(): ColorScheme {
    val hsv = FloatArray(3)
    AColor.RGBToHSV((Semilla.red * 255).toInt(), (Semilla.green * 255).toInt(), (Semilla.blue * 255).toInt(), hsv)
    val desplazada = Color.hsv((hsv[0] + 65f) % 360f, hsv[1], hsv[2])
    val base = dynamicColorScheme(Semilla, false, false)
    val alt = dynamicColorScheme(desplazada, false, false)
    return base.copy(
        tertiary = alt.primary, onTertiary = alt.onPrimary,
        tertiaryContainer = alt.primaryContainer, onTertiaryContainer = alt.onPrimaryContainer,
    )
}

private val Formas = Shapes(
    extraSmall = RoundedCornerShape(10.dp),
    small = RoundedCornerShape(14.dp),
    medium = RoundedCornerShape(20.dp),
    large = RoundedCornerShape(24.dp),
    extraLarge = RoundedCornerShape(28.dp),
)

private val Tipografia = Typography(
    headlineLarge = TextStyle(fontSize = 30.sp, fontWeight = FontWeight.SemiBold, letterSpacing = (-0.6).sp),
    titleLarge = TextStyle(fontSize = 22.sp, fontWeight = FontWeight.SemiBold),
    titleMedium = TextStyle(fontSize = 16.sp, fontWeight = FontWeight.SemiBold),
    bodyLarge = TextStyle(fontSize = 16.sp),
    bodyMedium = TextStyle(fontSize = 14.sp),
    bodySmall = TextStyle(fontSize = 12.sp),
    labelLarge = TextStyle(fontSize = 14.sp, fontWeight = FontWeight.SemiBold),
    labelMedium = TextStyle(fontSize = 12.sp, fontWeight = FontWeight.SemiBold),
    labelSmall = TextStyle(fontSize = 11.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.4.sp),
)

@Composable
fun AgendaTema(oscuro: Boolean = isSystemInDarkTheme(), contenido: @Composable () -> Unit) {
    val claro = remember { esquemaClaro() }
    val esquema = if (oscuro) EsquemaOscuro else claro
    CompositionLocalProvider(LocalExtra provides (if (oscuro) ExtraOscuro else ExtraClaro)) {
        MaterialTheme(colorScheme = esquema, shapes = Formas, typography = Tipografia, content = contenido)
    }
}

/** Color de acento de una entidad (franja de la tarjeta, chip). */
@Composable
fun colorEntidad(id: String, respaldo: Color = MaterialTheme.colorScheme.primary): Color = when (id) {
    "real_madrid" -> Extras.realMadrid
    "alaves" -> Extras.alaves
    "baskonia" -> Extras.baskonia
    "alcaraz" -> Extras.alcaraz
    else -> respaldo
}
