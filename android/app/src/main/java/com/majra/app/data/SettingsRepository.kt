package com.majra.app.data

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.majraDataStore: DataStore<Preferences> by preferencesDataStore(name = "majra_settings")

class SettingsRepository(private val context: Context) {
    private object Keys {
        val DARK_THEME = booleanPreferencesKey("dark_theme")
        val MAX_CONCURRENT = intPreferencesKey("max_concurrent")
        val SPEED_LIMIT_MB = intPreferencesKey("speed_limit_mb")
        val NOTIFY_MODE = stringPreferencesKey("notify_mode")
        val SYSTEM_NOTIFICATIONS = booleanPreferencesKey("system_notifications")
        val GITHUB_REPO = stringPreferencesKey("github_repo")
        val AUTO_CHECK_UPDATE = booleanPreferencesKey("auto_check_update")
        val USE_ARIA2C = booleanPreferencesKey("use_aria2c")
    }

    val settingsFlow: Flow<AppSettings> = context.majraDataStore.data.map { prefs ->
        AppSettings(
            darkTheme = prefs[Keys.DARK_THEME] ?: true,
            maxConcurrent = (prefs[Keys.MAX_CONCURRENT] ?: 3).coerceIn(1, 6),
            speedLimitMb = (prefs[Keys.SPEED_LIMIT_MB] ?: 0).coerceAtLeast(0),
            notifyMode = NotifyMode.entries.firstOrNull { it.id == prefs[Keys.NOTIFY_MODE] }
                ?: NotifyMode.SOUND,
            systemNotifications = prefs[Keys.SYSTEM_NOTIFICATIONS] ?: true,
            githubRepo = prefs[Keys.GITHUB_REPO] ?: "m7kor/Majra",
            autoCheckUpdate = prefs[Keys.AUTO_CHECK_UPDATE] ?: true,
            useAria2c = prefs[Keys.USE_ARIA2C] ?: false
        )
    }

    suspend fun update(transform: (AppSettings) -> AppSettings) {
        context.majraDataStore.edit { prefs ->
            val current = AppSettings(
                darkTheme = prefs[Keys.DARK_THEME] ?: true,
                maxConcurrent = (prefs[Keys.MAX_CONCURRENT] ?: 3).coerceIn(1, 6),
                speedLimitMb = (prefs[Keys.SPEED_LIMIT_MB] ?: 0).coerceAtLeast(0),
                notifyMode = NotifyMode.entries.firstOrNull { it.id == prefs[Keys.NOTIFY_MODE] }
                    ?: NotifyMode.SOUND,
                systemNotifications = prefs[Keys.SYSTEM_NOTIFICATIONS] ?: true,
                githubRepo = prefs[Keys.GITHUB_REPO] ?: "m7kor/Majra",
                autoCheckUpdate = prefs[Keys.AUTO_CHECK_UPDATE] ?: true,
                useAria2c = prefs[Keys.USE_ARIA2C] ?: false
            )
            val next = transform(current)
            prefs[Keys.DARK_THEME] = next.darkTheme
            prefs[Keys.MAX_CONCURRENT] = next.maxConcurrent.coerceIn(1, 6)
            prefs[Keys.SPEED_LIMIT_MB] = next.speedLimitMb.coerceAtLeast(0)
            prefs[Keys.NOTIFY_MODE] = next.notifyMode.id
            prefs[Keys.SYSTEM_NOTIFICATIONS] = next.systemNotifications
            prefs[Keys.GITHUB_REPO] = next.githubRepo.trim().ifEmpty { "m7kor/Majra" }
            prefs[Keys.AUTO_CHECK_UPDATE] = next.autoCheckUpdate
            prefs[Keys.USE_ARIA2C] = next.useAria2c
        }
    }

    suspend fun reset() {
        update { AppSettings() }
    }
}
