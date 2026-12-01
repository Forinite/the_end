package com.example.remotepc.data

import android.content.Context
import com.example.remotepc.BuildConfig
import io.github.jan.supabase.SupabaseClient
import io.github.jan.supabase.auth.Auth
import io.github.jan.supabase.auth.auth
import io.github.jan.supabase.createSupabaseClient
import io.github.jan.supabase.postgrest.Postgrest
import io.github.jan.supabase.realtime.Realtime
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class SessionUnavailableException : IllegalStateException("Stored device credentials are not available yet; will retry.")

/** Owns the Supabase client and device identity. */
class Backend(context: Context) {
    val configured: Boolean = BuildConfig.SUPABASE_URL.startsWith("https://") && BuildConfig.SUPABASE_ANON_KEY.isNotBlank()
    val serverHost: String = BuildConfig.SUPABASE_URL.removePrefix("https://")

    private val secureSessions = SecureSessionManager(context)
    private val sessionMutex = Mutex()

    val client: SupabaseClient by lazy {
        createSupabaseClient(BuildConfig.SUPABASE_URL, BuildConfig.SUPABASE_ANON_KEY) {
            install(Auth) { sessionManager = secureSessions }
            install(Postgrest)
            install(Realtime)
        }
    }

    val pairings by lazy { PairingRepository(client) }
    val messages by lazy { MessageRepository(client) }

    /**
     * Make sure this device has a session. A new anonymous identity is created ONLY on first run;
     * if stored credentials exist but cannot be used right now (e.g. offline) we wait rather than
     * silently replacing the identity and orphaning the pairing.
     */
    suspend fun ensureSession() = sessionMutex.withLock {
        client.auth.awaitInitialization()
        if (client.auth.currentSessionOrNull() != null) return@withLock
        if (secureSessions.loadSession() != null) throw SessionUnavailableException()
        client.auth.signInAnonymously()
    }

    /** Discard this device's identity (used when revoking), so the next pairing uses fresh credentials. */
    suspend fun discardIdentity() = sessionMutex.withLock {
        client.auth.signOut()
        secureSessions.deleteSession()
    }
}
