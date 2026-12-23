# Repostium Studio — R8/ProGuard rules for release builds.
# Library consumer rules (Flutter, Media3, AndroidX) are applied automatically;
# this file only keeps entry points that are reached reflectively or by name.

# Flutter engine looks up the generated plugin registrant by name.
-keep class io.flutter.plugins.GeneratedPluginRegistrant { *; }
-keep class io.flutter.embedding.** { *; }

# App entry point declared in AndroidManifest.xml.
-keep class id.repostium.studio.MainActivity { *; }

# Keep generic signatures and annotations used by Kotlin/coroutines.
-keepattributes Signature, *Annotation*, EnclosingMethod, InnerClasses
