package com.majra.app.data

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.File

class HistoryRepository(context: Context) {
    private val file = File(context.filesDir, "history.json")
    private val mutex = Mutex()
    private val json = Json {
        ignoreUnknownKeys = true
        encodeDefaults = true
    }

    private val _history = MutableStateFlow<List<HistoryItem>>(emptyList())
    val history: StateFlow<List<HistoryItem>> = _history.asStateFlow()

    suspend fun load() = withContext(Dispatchers.IO) {
        mutex.withLock {
            if (!file.exists()) {
                _history.value = emptyList()
                return@withLock
            }
            val parsed = runCatching {
                json.decodeFromString<List<HistoryItem>>(file.readText(Charsets.UTF_8))
            }.getOrDefault(emptyList())
            _history.value = parsed.take(MAX_ITEMS)
        }
    }

    suspend fun record(item: HistoryItem) = withContext(Dispatchers.IO) {
        mutex.withLock {
            val next = buildList {
                add(item)
                _history.value.forEach { if (it.id != item.id) add(it) }
            }.take(MAX_ITEMS)
            _history.value = next
            saveLocked(next)
        }
    }

    suspend fun clear() = withContext(Dispatchers.IO) {
        mutex.withLock {
            _history.value = emptyList()
            saveLocked(emptyList())
        }
    }

    private fun saveLocked(items: List<HistoryItem>) {
        val tmp = File(file.parentFile, "${file.name}.tmp")
        tmp.writeText(json.encodeToString(items), Charsets.UTF_8)
        if (!tmp.renameTo(file)) {
            file.writeText(json.encodeToString(items), Charsets.UTF_8)
            tmp.delete()
        }
    }

    companion object {
        private const val MAX_ITEMS = 500
    }
}
