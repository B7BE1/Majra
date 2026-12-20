package com.majra.app.data

import com.majra.app.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

object UpdateChecker {
    private val REPO_REGEX = Regex("""^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$""")

    fun normalizeRepo(raw: String): String {
        val cleaned = raw.trim()
            .removePrefix("https://github.com/")
            .removePrefix("http://github.com/")
            .trim('/')
        if (!REPO_REGEX.matches(cleaned)) {
            throw IllegalArgumentException("صيغة المستودع غير صحيحة. يجب أن تكون username/repo")
        }
        return cleaned
    }

    fun parseSemver(version: String): List<Int> {
        val core = version.trim().trimStart('v', 'V').substringBefore('-')
        val nums = core.split('.').map { it.toIntOrNull() ?: 0 }.toMutableList()
        while (nums.size < 3) nums.add(0)
        return nums.take(3)
    }

    fun isNewer(latest: String, current: String): Boolean {
        val a = parseSemver(latest)
        val b = parseSemver(current)
        for (i in 0 until 3) {
            if (a[i] != b[i]) return a[i] > b[i]
        }
        return false
    }

    suspend fun checkLatestRelease(repoRaw: String): UpdateInfo = withContext(Dispatchers.IO) {
        val repo = normalizeRepo(repoRaw)
        val currentVer = "v${BuildConfig.VERSION_NAME.substringBefore('-').trimStart('v')}"
        val url = URL("https://api.github.com/repos/$repo/releases/latest")
        val conn = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 15_000
            readTimeout = 15_000
            setRequestProperty("User-Agent", "Majra-Android/${BuildConfig.VERSION_NAME}")
            setRequestProperty("Accept", "application/vnd.github.v3+json")
        }

        try {
            val code = conn.responseCode
            if (code == 404) {
                return@withContext UpdateInfo(
                    hasUpdate = false,
                    currentVersion = currentVer,
                    latestVersion = currentVer,
                    message = "لا توجد إصدارات منشورة؛ تعذر تحديد أحدث إصدار."
                )
            }
            if (code == 403) {
                throw IllegalStateException("تجاوزت حد طلبات GitHub المؤقت، يرجى المحاولة لاحقًا.")
            }
            if (code != 200) {
                throw IllegalStateException("خطأ من GitHub ($code)")
            }

            val body = conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            val json = JSONObject(body)
            val tag = json.optString("tag_name", "").trim()
            val hasUpdate = tag.isNotEmpty() && isNewer(tag, currentVer)

            var apkUrl: String? = null
            var apkName: String? = null
            var apkSize = 0L
            val assets = json.optJSONArray("assets")
            val abi = android.os.Build.SUPPORTED_ABIS?.firstOrNull()?.lowercase().orEmpty()
            var fallbackUniversalUrl: String? = null
            var fallbackUniversalName: String? = null
            var fallbackUniversalSize = 0L
            var firstApkUrl: String? = null
            var firstApkName: String? = null
            var firstApkSize = 0L

            if (assets != null) {
                for (i in 0 until assets.length()) {
                    val asset = assets.optJSONObject(i) ?: continue
                    val name = asset.optString("name", "")
                    if (!name.endsWith(".apk", ignoreCase = true)) continue
                    val dlUrl = asset.optString("browser_download_url", "")
                    if (dlUrl.isEmpty()) continue
                    val sz = asset.optLong("size", 0L)
                    if (firstApkUrl == null) {
                        firstApkUrl = dlUrl; firstApkName = name; firstApkSize = sz
                    }
                    if (abi.isNotEmpty() && name.contains(abi, ignoreCase = true)) {
                        apkUrl = dlUrl; apkName = name; apkSize = sz
                        break
                    }
                    if (name.contains("universal", ignoreCase = true)) {
                        fallbackUniversalUrl = dlUrl; fallbackUniversalName = name; fallbackUniversalSize = sz
                    }
                }
            }
            if (apkUrl == null) {
                apkUrl = fallbackUniversalUrl ?: firstApkUrl
                apkName = fallbackUniversalName ?: firstApkName
                apkSize = if (fallbackUniversalUrl != null) fallbackUniversalSize else firstApkSize
            }

            UpdateInfo(
                hasUpdate = hasUpdate,
                currentVersion = currentVer,
                latestVersion = tag.ifEmpty { currentVer },
                title = json.optString("name", tag),
                notes = json.optString("body", ""),
                htmlUrl = json.optString("html_url", "https://github.com/$repo/releases"),
                apkDownloadUrl = apkUrl,
                apkAssetName = apkName,
                apkAssetSize = apkSize
            )
        } finally {
            conn.disconnect()
        }
    }
}
