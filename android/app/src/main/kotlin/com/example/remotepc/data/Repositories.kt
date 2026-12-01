package com.example.remotepc.data

import io.github.jan.supabase.SupabaseClient
import io.github.jan.supabase.exceptions.RestException
import io.github.jan.supabase.postgrest.from
import io.github.jan.supabase.postgrest.postgrest
import io.github.jan.supabase.postgrest.query.Order
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

class PairingRepository(private val client: SupabaseClient) {
    /** Returns the pairing on success, or null if the code is invalid/expired. Throws if rate-limited. */
    suspend fun claim(code: String, deviceName: String): Pairing? =
        client.postgrest.rpc("claim_pairing", buildJsonObject {
            put("p_code", code)
            put("p_device_name", deviceName)
        }).decodeList<Pairing>().firstOrNull()

    suspend fun current(): Pairing? =
        client.from("pairings").select {
            order("created_at", Order.DESCENDING)
            limit(1)
        }.decodeList<Pairing>().firstOrNull()

    suspend fun revoke() { client.postgrest.rpc("revoke_pairing") }

    suspend fun heartbeat() { client.postgrest.rpc("heartbeat") }
}

class MessageRepository(private val client: SupabaseClient) {
    /**
     * Inserts the message with a client-generated id. If a previous attempt actually reached the
     * server (response lost), the retry hits a duplicate key (HTTP 409) and is treated as success,
     * so a retried message is never stored twice.
     */
    suspend fun send(pairingId: String, deviceName: String, id: String, text: String) {
        try {
            client.from("messages").insert(MessageInsert(id, pairingId, deviceName, text))
        } catch (e: RestException) {
            if (e.statusCode != 409) throw e
        }
    }

    suspend fun fetchRecent(pairingId: String, count: Long = 50): List<MessageRow> =
        client.from("messages").select {
            filter { eq("pairing_id", pairingId) }
            order("created_at", Order.DESCENDING)
            limit(count)
        }.decodeList<MessageRow>()
}
