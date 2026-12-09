package es.gonzalo.agenda.datos

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Guarda el token de GitHub del usuario cifrado con una clave AES/GCM del AndroidKeyStore (la clave no sale del
 * dispositivo). El fichero `token_seguro.xml` está excluido de las copias de seguridad y nunca se escribe en el registro.
 */
class AlmacenToken(context: Context) {
    private val prefs = context.getSharedPreferences(FICHERO, Context.MODE_PRIVATE)
    private val _configurado = MutableStateFlow(prefs.contains(CLAVE))
    val configurado: StateFlow<Boolean> = _configurado

    private fun clave(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build(),
        )
        return gen.generateKey()
    }

    /** Devuelve false si no se ha podido cifrar (no se guarda nada). */
    fun guardar(token: String): Boolean {
        val limpio = token.trim()
        if (limpio.isEmpty()) return false
        return try {
            val c = Cipher.getInstance("AES/GCM/NoPadding")
            c.init(Cipher.ENCRYPT_MODE, clave())
            val cifrado = c.doFinal(limpio.toByteArray(Charsets.UTF_8))
            prefs.edit().putString(CLAVE, Base64.encodeToString(c.iv + cifrado, Base64.NO_WRAP)).apply()
            _configurado.value = true
            true
        } catch (e: Exception) {
            false
        }
    }

    fun leer(): String? {
        val b64 = prefs.getString(CLAVE, null) ?: return null
        return try {
            val datos = Base64.decode(b64, Base64.NO_WRAP)
            val c = Cipher.getInstance("AES/GCM/NoPadding")
            c.init(Cipher.DECRYPT_MODE, clave(), GCMParameterSpec(128, datos, 0, IV_BYTES))
            String(c.doFinal(datos, IV_BYTES, datos.size - IV_BYTES), Charsets.UTF_8)
        } catch (e: Exception) {
            borrar()   // ilegible (clave perdida): se descarta y se vuelve a pedir
            null
        }
    }

    fun borrar() {
        prefs.edit().remove(CLAVE).apply()
        _configurado.value = false
    }

    private companion object {
        const val FICHERO = "token_seguro"
        const val CLAVE = "t"
        const val ALIAS = "agenda_token_github"
        const val IV_BYTES = 12
    }
}
