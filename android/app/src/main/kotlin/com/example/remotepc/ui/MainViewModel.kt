package com.example.remotepc.ui

import android.app.Application
import android.os.Build
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.example.remotepc.RemotePcApp
import com.example.remotepc.data.MessageRow
import com.example.remotepc.data.SessionUnavailableException
import com.example.remotepc.data.parseIsoMillis
import io.github.jan.supabase.exceptions.RestException
import io.github.jan.supabase.realtime.PostgresAction
import io.github.jan.supabase.realtime.Realtime
import io.github.jan.supabase.realtime.channel
import io.github.jan.supabase.realtime.postgresChangeFlow
import io.github.jan.supabase.realtime.realtime
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.util.UUID

/**
 * Stage 1 behaviour: sends plain-text instructions and tracks their delivery.
 * Realtime events act as wake-up signals; the source of truth is always re-queried from the server.
 * Message states: SENDING (in flight) -> SENT (stored on server) -> DELIVERED (PC acknowledged) | FAILED (retryable).
 */
class MainViewModel(app: Application) : AndroidViewModel(app) {
    private val backend = (app as RemotePcApp).backend
    private val _state = MutableStateFlow(
        UiState(
            configError = if (backend.configured) null else "This build has no Supabase URL/key. See the README.",
            connection = if (backend.configured) ConnectionStatus.CONNECTING else ConnectionStatus.NOT_CONFIGURED,
        )
    )
    val state: StateFlow<UiState> = _state.asStateFlow()

    private val refreshMutex = Mutex()
    private val localMessages = LinkedHashMap<String, UiMessage>() // not yet visible on the server
    private var serverRows: List<MessageRow> = emptyList()
    private var connectionJob: Job? = null
    private var backoffMs = 1_000L

    init {
        if (backend.configured) startConnectionLoop()
        viewModelScope.launch {
            while (true) {
                delay(10_000)
                _state.update { it.copy(nowMs = System.currentTimeMillis()) }
            }
        }
    }

    // ───────────── connection ─────────────
    private fun startConnectionLoop() {
        connectionJob = viewModelScope.launch {
            var first = true
            while (isActive) {
                setConnection(if (first) ConnectionStatus.CONNECTING else ConnectionStatus.RECONNECTING)
                first = false
                try {
                    backend.ensureSession()
                    monitor() // suspends until something fails
                } catch (e: CancellationException) {
                    throw e
                } catch (e: SessionUnavailableException) {
                    setConnection(ConnectionStatus.RECONNECTING, "Waiting for stored credentials")
                } catch (e: RestException) {
                    Log.w(TAG, "Server rejected a request", e)
                    val authProblem = e.statusCode == 401 || e.statusCode == 403
                    setConnection(if (authProblem) ConnectionStatus.AUTH_FAILURE else ConnectionStatus.DISCONNECTED, e.message)
                } catch (e: Exception) {
                    Log.w(TAG, "Connection cycle failed", e)
                    setConnection(ConnectionStatus.DISCONNECTED, "Network or server unreachable")
                }
                delay(backoffMs)
                backoffMs = (backoffMs * 2).coerceAtMost(30_000L)
            }
        }
    }

    private suspend fun monitor() = coroutineScope {
        val client = backend.client
        val channel = client.channel("phone-listener")
        val messageChanges = channel.postgresChangeFlow<PostgresAction>(schema = "public") { table = "messages" }
        val pairingChanges = channel.postgresChangeFlow<PostgresAction>(schema = "public") { table = "pairings" }
        try {
            channel.subscribe(blockUntilSubscribed = true)
            backoffMs = 1_000L
            setConnection(ConnectionStatus.CONNECTED)
            refresh()
            launch { messageChanges.collect { refresh() } }
            launch { pairingChanges.collect { refresh() } }
            launch {
                client.realtime.status.collect { status ->
                    when (status) {
                        Realtime.Status.CONNECTED -> { setConnection(ConnectionStatus.CONNECTED); refresh() } // catch up after a drop
                        Realtime.Status.CONNECTING -> setConnection(ConnectionStatus.RECONNECTING)
                        Realtime.Status.DISCONNECTED -> setConnection(ConnectionStatus.DISCONNECTED)
                        else -> Unit
                    }
                }
            }
            launch { while (true) { delay(POLL_MS); refresh() } } // safety net only
            launch { while (true) { if (_state.value.isPaired) backend.pairings.heartbeat(); delay(HEARTBEAT_MS) } }
        } finally {
            withContext(NonCancellable) {
                try { client.realtime.removeChannel(channel) } catch (e: Exception) { Log.w(TAG, "removeChannel failed", e) }
            }
        }
    }

    private fun setConnection(status: ConnectionStatus, detail: String? = null) =
        _state.update { it.copy(connection = status, connectionDetail = detail) }

    private suspend fun refresh() = refreshMutex.withLock {
        val pairing = backend.pairings.current()
        serverRows = if (pairing?.status == "active") backend.messages.fetchRecent(pairing.id) else emptyList()
        _state.update { it.copy(pairing = pairing) }
        rebuildMessages()
    }

    private fun rebuildMessages() {
        val serverIds = serverRows.mapTo(HashSet()) { it.id }
        localMessages.keys.removeAll(serverIds) // confirmed by the server; the server row is authoritative
        val fromServer = serverRows.map {
            UiMessage(
                it.id, it.instruction, parseIsoMillis(it.createdAt) ?: 0L,
                if (it.status == "received") DeliveryStatus.DELIVERED else DeliveryStatus.SENT,
                parseIsoMillis(it.receivedAt),
            )
        }
        _state.update { s -> s.copy(messages = (localMessages.values + fromServer).sortedByDescending { it.createdAtMs }) }
    }

    // ───────────── sending ─────────────
    fun setInput(text: String) = _state.update { it.copy(input = text, inputError = null) }
    fun clearInput() = _state.update { it.copy(input = "", inputError = null) }
    fun sendInput() { if (send(_state.value.input)) clearInput() }
    fun sendQuick(text: String) { send(text) }

    private fun send(text: String): Boolean {
        val pairing = _state.value.pairing
        val error = when {
            text.isBlank() -> "Enter an instruction first."
            text.length > MAX_LENGTH -> "Instruction is too long (max $MAX_LENGTH characters)."
            pairing?.status != "active" -> "Not paired. Open Settings and enter the pairing code."
            else -> null
        }
        if (error != null || pairing == null) {
            _state.update { it.copy(inputError = error) }
            return false
        }
        val id = UUID.randomUUID().toString()
        localMessages[id] = UiMessage(id, text, System.currentTimeMillis(), DeliveryStatus.SENDING)
        rebuildMessages()
        transmit(id, pairing.id)
        return true
    }

    fun retry(id: String) {
        val message = localMessages[id] ?: return
        val pairing = _state.value.pairing ?: return
        if (message.status != DeliveryStatus.FAILED) return
        localMessages[id] = message.copy(status = DeliveryStatus.SENDING, error = null)
        rebuildMessages()
        transmit(id, pairing.id)
    }

    private fun transmit(id: String, pairingId: String) {
        viewModelScope.launch {
            val message = localMessages[id] ?: return@launch
            try {
                backend.ensureSession()
                backend.messages.send(pairingId, Build.MODEL, id, message.text)
                localMessages[id] = message.copy(status = DeliveryStatus.SENT, error = null)
                rebuildMessages()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w(TAG, "Send failed", e)
                localMessages[id] = message.copy(status = DeliveryStatus.FAILED, error = e.message ?: "Network error")
                rebuildMessages()
                return@launch
            }
            try { refresh() } catch (e: CancellationException) { throw e } catch (e: Exception) {
                Log.w(TAG, "Post-send refresh failed; the connection loop will recover", e)
            }
        }
    }

    // ───────────── pairing ─────────────
    fun pair(rawCode: String) {
        val code = rawCode.trim()
        if (!Regex("\\d{10}").matches(code)) {
            setPairingMessage("Enter the 10-digit code shown on the PC.", true)
            return
        }
        viewModelScope.launch {
            _state.update { it.copy(pairingBusy = true, pairingMessage = null) }
            try {
                backend.ensureSession()
                val pairing = backend.pairings.claim(code, Build.MODEL)
                if (pairing == null) {
                    setPairingMessage("That code is invalid or has expired.", true)
                } else {
                    refresh()
                    setPairingMessage("Paired with ${pairing.pcName}.", false)
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: RestException) {
                Log.w(TAG, "Pairing rejected", e)
                val tooMany = e.message?.contains("too_many_attempts") == true
                setPairingMessage(if (tooMany) "Too many attempts. Wait a while and try again." else "Pairing failed: ${e.message}", true)
            } catch (e: Exception) {
                Log.w(TAG, "Pairing failed", e)
                setPairingMessage("Could not reach the server. Check your connection and try again.", true)
            } finally {
                _state.update { it.copy(pairingBusy = false) }
            }
        }
    }

    fun revokePairing() {
        viewModelScope.launch {
            _state.update { it.copy(pairingBusy = true, pairingMessage = null) }
            try {
                backend.ensureSession()
                backend.pairings.revoke()            // server-side first: if offline, nothing is wiped
                connectionJob?.cancelAndJoin()
                backend.discardIdentity()
                localMessages.clear()
                serverRows = emptyList()
                _state.update { it.copy(pairing = null, messages = emptyList()) }
                setPairingMessage("Pairing revoked. Enter a new code to pair again.", false)
                startConnectionLoop()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w(TAG, "Revoke failed", e)
                setPairingMessage("Could not revoke: ${e.message ?: "network error"}", true)
                if (connectionJob?.isActive != true) startConnectionLoop()
            } finally {
                _state.update { it.copy(pairingBusy = false) }
            }
        }
    }

    private fun setPairingMessage(text: String, isError: Boolean) =
        _state.update { it.copy(pairingMessage = text, pairingMessageIsError = isError) }

    private companion object {
        const val TAG = "MainViewModel"
        const val MAX_LENGTH = 2000
        const val POLL_MS = 20_000L
        const val HEARTBEAT_MS = 30_000L
    }
}
