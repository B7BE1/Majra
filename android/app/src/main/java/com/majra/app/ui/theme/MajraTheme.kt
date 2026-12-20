package com.majra.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.sp
import com.majra.app.R

@Immutable
data class MajraPalette(
    val isDark: Boolean,
    val bg: Color,
    val bg2: Color,
    val surface: Color,
    val surface2: Color,
    val line: Color,
    val line2: Color,
    val text: Color,
    val text2: Color,
    val text3: Color,
    val accent: Color,
    val accentH: Color,
    val accentDim: Color,
    val ok: Color,
    val warn: Color
)

val MajraDarkPalette = MajraPalette(
    isDark = true,
    bg = Color(0xFF0F0E0D),
    bg2 = Color(0xFF151412),
    surface = Color(0xFF181715),
    surface2 = Color(0xFF201E1B),
    line = Color(0xFF2B2723),
    line2 = Color(0xFF3A3530),
    text = Color(0xFFECE8E1),
    text2 = Color(0xFFA59D92),
    text3 = Color(0xFF6E675E),
    accent = Color(0xFFFF3D4E),
    accentH = Color(0xFFFF5A68),
    accentDim = Color(0x1FFF3D4E),
    ok = Color(0xFF4CB782),
    warn = Color(0xFFE0A64C)
)

val MajraLightPalette = MajraPalette(
    isDark = false,
    bg = Color(0xFFF5F2EC),
    bg2 = Color(0xFFEDE9E0),
    surface = Color(0xFFFFFDF9),
    surface2 = Color(0xFFF2EEE5),
    line = Color(0xFFE3DCD0),
    line2 = Color(0xFFCFC6B6),
    text = Color(0xFF231F1A),
    text2 = Color(0xFF6D6558),
    text3 = Color(0xFFA29A88),
    accent = Color(0xFFE02F3E),
    accentH = Color(0xFFC72431),
    accentDim = Color(0x17E02F3E),
    ok = Color(0xFF2E9165),
    warn = Color(0xFFB07F24)
)

val MajraArabicFontFamily = FontFamily(
    Font(R.font.ibm_plex_sans_arabic_regular, FontWeight.Normal),
    Font(R.font.ibm_plex_sans_arabic_medium, FontWeight.Medium),
    Font(R.font.ibm_plex_sans_arabic_semibold, FontWeight.SemiBold),
    Font(R.font.ibm_plex_sans_arabic_bold, FontWeight.Bold),
    Font(R.font.ibm_plex_sans_arabic_bold, FontWeight.ExtraBold)
)

val MajraMonoFontFamily = FontFamily(
    Font(R.font.ibm_plex_mono_regular, FontWeight.Normal),
    Font(R.font.ibm_plex_mono_medium, FontWeight.Medium),
    Font(R.font.ibm_plex_mono_semibold, FontWeight.SemiBold),
    Font(R.font.ibm_plex_mono_semibold, FontWeight.Bold)
)

private val BaseTypography = Typography()

val MajraTypography = Typography(
    displayLarge = BaseTypography.displayLarge.copy(fontFamily = MajraArabicFontFamily),
    displayMedium = BaseTypography.displayMedium.copy(fontFamily = MajraArabicFontFamily),
    displaySmall = BaseTypography.displaySmall.copy(fontFamily = MajraArabicFontFamily),
    headlineLarge = BaseTypography.headlineLarge.copy(fontFamily = MajraArabicFontFamily),
    headlineMedium = BaseTypography.headlineMedium.copy(fontFamily = MajraArabicFontFamily),
    headlineSmall = BaseTypography.headlineSmall.copy(fontFamily = MajraArabicFontFamily),
    titleLarge = BaseTypography.titleLarge.copy(fontFamily = MajraArabicFontFamily),
    titleMedium = BaseTypography.titleMedium.copy(fontFamily = MajraArabicFontFamily),
    titleSmall = BaseTypography.titleSmall.copy(fontFamily = MajraArabicFontFamily),
    bodyLarge = BaseTypography.bodyLarge.copy(fontFamily = MajraArabicFontFamily),
    bodyMedium = BaseTypography.bodyMedium.copy(fontFamily = MajraArabicFontFamily),
    bodySmall = BaseTypography.bodySmall.copy(fontFamily = MajraArabicFontFamily),
    labelLarge = BaseTypography.labelLarge.copy(fontFamily = MajraArabicFontFamily),
    labelMedium = BaseTypography.labelMedium.copy(fontFamily = MajraArabicFontFamily),
    labelSmall = BaseTypography.labelSmall.copy(fontFamily = MajraArabicFontFamily)
)

val LocalMajraPalette = staticCompositionLocalOf { MajraDarkPalette }

object MajraTheme {
    val palette: MajraPalette
        @Composable get() = LocalMajraPalette.current

    val monoFamily: FontFamily = MajraMonoFontFamily
    val sansFamily: FontFamily = MajraArabicFontFamily

    val monoStyle: TextStyle
        get() = TextStyle(
            fontFamily = monoFamily,
            fontWeight = FontWeight.Medium,
            fontSize = 12.5.sp
        )
}

@Composable
fun MajraThemeRoot(
    darkTheme: Boolean = true,
    content: @Composable () -> Unit
) {
    val palette = if (darkTheme) MajraDarkPalette else MajraLightPalette
    val colorScheme = if (darkTheme) {
        darkColorScheme(
            primary = palette.accent,
            onPrimary = Color.White,
            background = palette.bg,
            onBackground = palette.text,
            surface = palette.surface,
            onSurface = palette.text,
            surfaceVariant = palette.surface2,
            onSurfaceVariant = palette.text2,
            outline = palette.line,
            outlineVariant = palette.line2,
            error = palette.accent
        )
    } else {
        lightColorScheme(
            primary = palette.accent,
            onPrimary = Color.White,
            background = palette.bg,
            onBackground = palette.text,
            surface = palette.surface,
            onSurface = palette.text,
            surfaceVariant = palette.surface2,
            onSurfaceVariant = palette.text2,
            outline = palette.line,
            outlineVariant = palette.line2,
            error = palette.accent
        )
    }

    CompositionLocalProvider(
        LocalMajraPalette provides palette,
        LocalLayoutDirection provides LayoutDirection.Rtl
    ) {
        MaterialTheme(
            colorScheme = colorScheme,
            typography = MajraTypography,
            content = content
        )
    }
}
