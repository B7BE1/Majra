package com.majra.app

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build
import com.majra.app.data.HistoryRepository
import com.majra.app.data.SettingsRepository
import com.majra.app.engine.MajraEngine
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

class MajraApp : Application() {
    val appScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    lateinit var settingsRepo: SettingsRepository
        private set
    lateinit var historyRepo: HistoryRepository
        private set
    lateinit var engine: MajraEngine
        private set

    override fun onCreate() {
        super.onCreate()
        createNotificationChannels()

        settingsRepo = SettingsRepository(this)
        historyRepo = HistoryRepository(this)
        engine = MajraEngine(this, historyRepo)

        appScope.launch {
            historyRepo.load()
        }
        appScope.launch {
            settingsRepo.settingsFlow.collectLatest { settings ->
                engine.applySettings(settings)
            }
        }
        appScope.launch {
            engine.ensureInitialized()
        }
    }

    private fun createNotificationChannels() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        val dlChannel = NotificationChannel(
            CHANNEL_DOWNLOADS,
            getString(R.string.channel_downloads_name),
            NotificationManager.IMPORTANCE_LOW
        ).apply {
            description = getString(R.string.channel_downloads_desc)
            setShowBadge(false)
        }

        val doneChannel = NotificationChannel(
            CHANNEL_DONE,
            getString(R.string.channel_done_name),
            NotificationManager.IMPORTANCE_DEFAULT
        ).apply {
            description = getString(R.string.channel_done_desc)
        }

        nm.createNotificationChannel(dlChannel)
        nm.createNotificationChannel(doneChannel)
    }

    companion object {
        const val CHANNEL_DOWNLOADS = "majra_downloads"
        const val CHANNEL_DONE = "majra_done"
    }
}
