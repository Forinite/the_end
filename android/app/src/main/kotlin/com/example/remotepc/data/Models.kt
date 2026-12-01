package com.example.remotepc.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import java.time.OffsetDateTime

@Serializable
data class Pairing(
    val id: String,
    @SerialName("pc_name") val pcName: String,
    @SerialName("android_name") val androidName: String? = null,
    val status: String, // pending | active | revoked
    @SerialName("paired_at") val pairedAt: String? = null,
    @SerialName("pc_last_seen") val pcLastSeen: String? = null,
    @SerialName("android_last_seen") val androidLastSeen: String? = null,
)

/** A message row as stored on the server. */
@Serializable
data class MessageRow(
    val id: String,
    @SerialName("pairing_id") val pairingId: String,
    val instruction: String,
    val status: String, // sent | received
    @SerialName("created_at") val createdAt: String,
    @SerialName("received_at") val receivedAt: String? = null,
)

/** Insert payload. sender_uid, status and created_at are set by the database, not the client. */
@Serializable
data class MessageInsert(
    val id: String,
    @SerialName("pairing_id") val pairingId: String,
    @SerialName("sender_device_name") val senderDeviceName: String,
    val instruction: String,
)

fun parseIsoMillis(value: String?): Long? =
    if (value == null) null else try {
        OffsetDateTime.parse(value).toInstant().toEpochMilli()
    } catch (e: java.time.format.DateTimeParseException) {
        null // display-only timestamps: an unparseable value simply shows as unknown
    }
