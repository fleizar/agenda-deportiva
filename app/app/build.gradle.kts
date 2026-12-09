plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

// Firma: el flujo deja el keystore fijo en KEYSTORE_FILE y la contraseña en KEYSTORE_PASS (secrets del repositorio).
// Sin ellos se firma con la clave debug del ejecutor (el APK se instala igual, pero con otra firma).
val keystoreFile: String? = System.getenv("KEYSTORE_FILE")?.takeIf { it.isNotBlank() && File(it).exists() }
val keystorePass: String? = System.getenv("KEYSTORE_PASS")?.takeIf { it.isNotBlank() }
val firmaFija = keystoreFile != null && keystorePass != null

android {
    namespace = "es.gonzalo.agenda"
    compileSdk = 35

    defaultConfig {
        applicationId = "es.gonzalo.agenda"
        minSdk = 26
        targetSdk = 35
        versionCode = (System.getenv("VERSION_CODE")?.toIntOrNull() ?: 1)
        versionName = "1.0.0"
    }

    signingConfigs {
        if (firmaFija) {
            create("fija") {
                storeFile = File(keystoreFile!!)
                storePassword = keystorePass
                keyAlias = "agenda"
                keyPassword = keystorePass
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = if (firmaFija) signingConfigs.getByName("fija") else signingConfigs.getByName("debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
    }
    packaging {
        resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"
    }
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.compose.foundation)
    implementation(libs.compose.material3)
    implementation(libs.compose.material.icons.extended)
    implementation(libs.activity.compose)
    implementation(libs.core.ktx)
    implementation(libs.lifecycle.viewmodel.compose)
    implementation(libs.lifecycle.runtime.compose)
    implementation(libs.datastore.preferences)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.okhttp)
    implementation(libs.material.kolor)
    implementation(libs.coil.compose)
    implementation(libs.coil.network.okhttp)
    implementation(libs.work.runtime)
    implementation(libs.glance.appwidget)
}
