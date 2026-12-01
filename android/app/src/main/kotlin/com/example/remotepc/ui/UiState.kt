package com.example.remotepc.ui

import com.example.remotepc.data.Pairing
import com.example.remotepc.data.parseIsoMillis

enum class ConnectionStatus(val label: String) {
    CONNECTING("Connecting"), CONNECTED("Connected"), RECONNECTING("Reconnecting"),
    DISCONNECTED("Disconnected"), AUTH_FAILURE("Authentication failure"), NOT_CONFIGURED("Not configured"),
}

enum class DeliveryStatus { SENDING, SENT, DELIVERED, FAILED }

data class UiMessage(
    val id: String,
    val text: String,
    val createdAtMs: Long,
    val status: DeliveryStatus,
    val receivedAtMs: Long? = null,
    val error: String? = null,
)

data class UiState(
    val connection: ConnectionStatus = ConnectionStatus.CONNECTING,
    val connectionDetail: String? = null,
    val configError: String? = null,
    val pairing: Pairing? = null,
    val input: String = "",
    val inputError: String? = null,
    val messages: List<UiMessage> = emptyList(),
    val pairingBusy: Boolean = false,
    val pairingMessage: String? = null,
    val pairingMessageIsError: Boolean = false,
    val nowMs: Long = System.currentTimeMillis(),
) {
    val isPaired: Boolean get() = pairing?.status == "active"
    val pcLastSeenMs: Long? get() = parseIsoMillis(pairing?.pcLastSeen)
    /** The PC is "online" if its heartbeat is recent. */
    val pcOnline: Boolean get() = isPaired && pcLastSeenMs?.let { nowMs - it <= ONLINE_WINDOW_MS } == true

    companion object { const val ONLINE_WINDOW_MS = 90_000L }
}
