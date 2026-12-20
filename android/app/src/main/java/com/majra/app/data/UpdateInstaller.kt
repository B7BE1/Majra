package com.majra.app.data

import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

object UpdateInstaller {
    private fun updatesDir(context: Context): File =
        File(context.cacheDir, "updates").apply { mkdirs() }

    suspend fun downloadApk(
        context: Context,
        downloadUrl: String,
        assetName: String,
        onProgress: (Float) -> Unit
    ): Result<File> = withContext(Dispatchers.IO) {
        runCatching {
            val dir = updatesDir(context)
            dir.listFiles()?.forEach { it.delete() }
            val safeName = assetName.ifBlank { "Majra-update.apk" }
            val target = File(dir, safeName)

            val conn = (URL(downloadUrl).openConnection() as HttpURLConnection).apply {
                instanceFollowRedirects = true
                connectTimeout = 20_000
                readTimeout = 30_000
                setRequestProperty("User-Agent", "Majra-Android")
            }

            try {
                if (conn.responseCode !in 200..299) {
                    throw IllegalStateException("فشل تنزيل التحديث (${conn.responseCode})")
                }
                val totalBytes = conn.contentLengthLong
                var downloaded = 0L
                conn.inputStream.use { input ->
                    target.outputStream().use { out ->
                        val buffer = ByteArray(64 * 1024)
                        while (true) {
                            val read = input.read(buffer)
                            if (read == -1) break
                            out.write(buffer, 0, read)
                            downloaded += read
                            if (totalBytes > 0L) {
                                onProgress(((downloaded.toDouble() / totalBytes) * 100.0).toFloat().coerceIn(0f, 100f))
                            }
                        }
                    }
                }
                if (target.length() < 100_000L) {
                    throw IllegalStateException("ملف التحديث غير مكتمل")
                }
                onProgress(100f)
                target
            } finally {
                conn.disconnect()
            }
        }
    }

    fun launchInstaller(context: Context, apkFile: File): Boolean {
        return runCatching {
            val uri = FileProvider.getUriForFile(
                context,
                "${context.packageName}.fileprovider",
                apkFile
            )
            val intent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(intent)
            true
        }.getOrDefault(false)
    }
}
