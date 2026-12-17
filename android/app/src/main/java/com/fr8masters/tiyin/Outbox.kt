package com.fr8masters.tiyin

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/**
 * Очередь пушей банков. Пуш сначала сохраняется на телефоне и удаляется только после ответа сервера,
 * поэтому без сети траты не теряются: они уйдут при следующем пуше или при открытии приложения.
 */
object Outbox {
    private const val PREFS = "tiyin_outbox"
    private const val MAX = 50

    private fun p(c: Context) = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    private fun load(c: Context): JSONArray =
        try { JSONArray(p(c).getString("q", null) ?: "[]") } catch (_: Exception) { JSONArray() }
    private fun save(c: Context, q: JSONArray) = p(c).edit().putString("q", q.toString()).apply()

    fun send(c: Context, body: JSONObject) {
        val app = c.applicationContext
        Net.async {
            val q = load(app)
            q.put(body)
            while (q.length() > MAX) q.remove(0)
            save(app, q)
            drain(app)
        }
    }

    fun flush(c: Context) {
        val app = c.applicationContext
        Net.async { drain(app) }
    }

    // Вызывается только из единственного потока Net, поэтому блокировки не нужны
    private fun drain(c: Context) {
        val key = Store.key(c) ?: return
        val q = load(c)
        if (q.length() == 0) return
        while (q.length() > 0) {
            val code = Net.postCode("/api/ingest", q.getJSONObject(0), key)
            val delivered = code in 200..299
            val rejected = code in 400..499 && code != 429 && code != 408
            if (!delivered && !rejected) break   // нет сети или сервер занят: попробуем позже
            q.remove(0)
        }
        save(c, q)
    }
}
