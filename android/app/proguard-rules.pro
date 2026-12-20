# Majra Android ProGuard / R8 Rules
-keep class com.yausername.youtubedl_android.** { *; }
-keep class com.yausername.ffmpeg.** { *; }
-keep class com.yausername.aria2c.** { *; }
-keepattributes *Annotation*
-keepclassmembers class * {
    @kotlinx.serialization.Serializable <fields>;
}
-keep,includedescriptorclasses class com.majra.app.data.**$$serializer { *; }
-keepclassmembers class com.majra.app.data.** {
    *** Companion;
}
