plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "id.repostium.studio"
    compileSdk = 35

    defaultConfig {
        applicationId = "id.repostium.studio"
        minSdk = 24
        targetSdk = 35
        versionCode = 19
        versionName = "2.0.0"
    }

    signingConfigs {
        create("release") {
            val ksPath = System.getenv("REPOSTIUM_KEYSTORE_FILE")
            if (!ksPath.isNullOrBlank() && file(ksPath).exists()) {
                storeFile = file(ksPath)
                storePassword = System.getenv("REPOSTIUM_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("REPOSTIUM_KEY_ALIAS")
                keyPassword = System.getenv("REPOSTIUM_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            val relKs = System.getenv("REPOSTIUM_KEYSTORE_FILE")
            signingConfig = if (!relKs.isNullOrBlank() && file(relKs).exists()) {
                signingConfigs.getByName("release")
            } else {
                signingConfigs.getByName("debug")
            }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    sourceSets {
        getByName("main") {
            // Bundle Repostium Studio HTML + shared official assets (repostium_textbox.png, fonts/, sounds/)
            assets.srcDirs("src/main/assets", "../../assets")
        }
    }

    androidResources {
        // Keep sounds/*.m4a uncompressed for instant AssetFileDescriptor / WebView streaming
        noCompress += listOf("m4a")
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.webkit:webkit:1.11.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")

    // GPU Hardware Video Pipeline: MediaCodec + OpenGL ES Transformer + Effects
    val media3Version = "1.4.1"
    implementation("androidx.media3:media3-transformer:$media3Version")
    implementation("androidx.media3:media3-effect:$media3Version")
    implementation("androidx.media3:media3-common:$media3Version")
}
