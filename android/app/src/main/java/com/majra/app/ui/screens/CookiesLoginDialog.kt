package com.majra.app.ui.screens

import android.annotation.SuppressLint
import android.webkit.CookieManager
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Cookie
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.majra.app.ui.components.MajraChip
import com.majra.app.ui.components.MajraIconButton
import com.majra.app.ui.theme.MajraTheme

enum class LoginPlatform(val label: String, val loginUrl: String, val domain: String) {
    INSTAGRAM("Instagram", "https://www.instagram.com/accounts/login/", ".instagram.com"),
    YOUTUBE("YouTube", "https://accounts.google.com/ServiceLogin?service=youtube", ".youtube.com"),
    TIKTOK("TikTok", "https://www.tiktok.com/login", ".tiktok.com")
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
fun CookiesLoginDialog(
    initialPlatform: LoginPlatform = LoginPlatform.INSTAGRAM,
    onSaveCookies: (domain: String, cookieHeader: String) -> Unit,
    onDismiss: () -> Unit
) {
    val p = MajraTheme.palette
    var platform by remember { mutableStateOf(initialPlatform) }
    var webViewRef by remember { mutableStateOf<WebView?>(null) }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .background(p.bg)
        ) {
            // Header
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(p.surface)
                    .padding(horizontal = 14.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Icon(
                        Icons.Rounded.Cookie,
                        contentDescription = null,
                        tint = p.accent,
                        modifier = Modifier.size(19.dp)
                    )
                    Text(
                        text = "تسجيل الدخول وحفظ الكوكيز",
                        color = p.text,
                        fontSize = 14.5.sp,
                        fontWeight = FontWeight.Bold
                    )
                }
                MajraIconButton(
                    icon = Icons.Rounded.Close,
                    contentDescription = "إغلاق",
                    onClick = onDismiss,
                    size = 32.dp
                )
            }

            // Platform switcher
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(p.surface)
                    .padding(start = 14.dp, end = 14.dp, bottom = 10.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                LoginPlatform.entries.forEach { target ->
                    MajraChip(
                        text = target.label,
                        selected = platform == target,
                        onClick = {
                            platform = target
                            webViewRef?.loadUrl(target.loginUrl)
                        }
                    )
                }
            }

            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(p.line))

            // Embedded browser
            AndroidView(
                factory = { ctx ->
                    WebView(ctx).apply {
                        settings.javaScriptEnabled = true
                        settings.domStorageEnabled = true
                        settings.userAgentString =
                            "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
                        CookieManager.getInstance().setAcceptCookie(true)
                        CookieManager.getInstance().setAcceptThirdPartyCookies(this, true)
                        webViewClient = WebViewClient()
                        loadUrl(platform.loginUrl)
                        webViewRef = this
                    }
                },
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
            )

            // Bottom save bar
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(p.surface)
                    .border(1.dp, p.line)
                    .padding(horizontal = 14.dp, vertical = 12.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "سجّل دخولك ثم اضغط حفظ الجلسة",
                    color = p.text2,
                    fontSize = 12.sp,
                    modifier = Modifier.weight(1f)
                )
                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(9.dp))
                        .background(p.accent)
                        .clickable {
                            val cm = CookieManager.getInstance()
                            cm.flush()
                            val urlForCookies = when (platform) {
                                LoginPlatform.INSTAGRAM -> "https://www.instagram.com"
                                LoginPlatform.YOUTUBE -> "https://www.youtube.com"
                                LoginPlatform.TIKTOK -> "https://www.tiktok.com"
                            }
                            val cookies = cm.getCookie(urlForCookies).orEmpty()
                            onSaveCookies(platform.domain, cookies)
                        }
                        .padding(horizontal = 16.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.Center
                ) {
                    Icon(
                        Icons.Rounded.Check,
                        contentDescription = null,
                        tint = Color.White,
                        modifier = Modifier.size(16.dp)
                    )
                    Spacer(Modifier.width(6.dp))
                    Text(
                        text = "حفظ الجلسة",
                        color = Color.White,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                }
            }
        }
    }
}
