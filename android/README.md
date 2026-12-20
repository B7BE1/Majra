# مَجْرَى (Majra) لنظام Android ⚡

بورت أصلي واحترافي لتطبيق **[Majra v2.5.0](https://github.com/B7BE1/Majra)** مبني بـ **Kotlin + Jetpack Compose** مع محرك **`youtubedl-android` (`yt-dlp` + `FFmpeg` + `aria2c`)** مدمج بالكامل داخل التطبيق — بدون أي خوادم محلية أو أدوات خارجية.

## ✨ المميزات
- **نفس هوية Majra وتصميمها العربي RTL** (الوضع الداكن `#0F0E0D` والفاتح `#F5F2EC` مع اللون القرمزي `#FF3D4E`).
- **توافق شامل مع جميع أجهزة وإصدارات Android**:
  - `minSdk 24` (**Android 7.0**) → `targetSdk 35` (**Android 15**).
  - حزم APK منفصلة لكل معمارية: `arm64-v8a`، `armeabi-v7a`، `x86_64`، `x86`، إضافة إلى **Universal APK**.
  - واجهة متجاوبة: عمود واحد للهواتف + تخطيط ثنائي الأعمدة للأجهزة اللوحية والشاشات القابلة للطي (`≥ 840dp`).
- **استقبال الروابط من قائمة المشاركة (`ACTION_SEND`)** مباشرة من YouTube وTikTok وInstagram.
- **تحميل في الخلفية عبر `ForegroundService` (`dataSync`)** مع إشعار تقدم حي وزر إلغاء.
- **حفظ تلقائي في `Downloads/Majra/`** عبر `MediaStore` (Android 10–15+) أو التخزين التقليدي مع `MediaScanner` (Android 7–9).
- **تحديث محرك `yt-dlp` داخليًا** من داخل الإعدادات + استيراد ملف `cookies.txt` عبر SAF + مسرّع `aria2c`.
- **فحص تحديثات GitHub Releases** مباشرة من التطبيق.

## 🛠 البناء
1. افتح المجلد `Majra-Android` في **Android Studio** (يتطلب **JDK 17** و**Android SDK 35**).
2. أو استخدم سير عمل **GitHub Actions** الجاهز في `.github/workflows/android-build.yml` لبناء جميع ملفات APK وتشغيل الاختبارات تلقائيًا.

```bash
gradle testDebugUnitTest
gradle assembleDebug
```

> **ملاحظة**: الملفات الناتجة ستكون في `app/build/outputs/apk/debug/` لكل من `arm64-v8a` و`armeabi-v7a` و`x86_64` و`x86` و`universal`.
