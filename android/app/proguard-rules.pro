# Repostium Studio GPU — ProGuard rules (minify disabled by default)
-keepclassmembers class id.repostium.studio.MainActivity$RepostiumBridge {
    @android.webkit.JavascriptInterface <methods>;
}
