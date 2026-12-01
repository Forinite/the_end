package com.example.remotepc.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.example.remotepc.BuildConfig
import com.example.remotepc.RemotePcApp
import androidx.compose.ui.platform.LocalContext

@Composable
fun SettingsScreen(state: UiState, vm: MainViewModel, onBack: () -> Unit) {
    var code by rememberSaveable { mutableStateOf("") }
    var confirmRevoke by rememberSaveable { mutableStateOf(false) }
    val host = (LocalContext.current.applicationContext as RemotePcApp).backend.serverHost

    Column(Modifier.statusBarsPadding().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = onBack) { Text("← Back") }
            Text("Settings", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        }

        SectionTitle("Pairing")
        val pairing = state.pairing
        Text(when (pairing?.status) {
            "active" -> "Paired with ${pairing.pcName}"
            "revoked" -> "Pairing was revoked"
            else -> "Not paired"
        })
        if (!state.isPaired) {
            OutlinedTextField(
                value = code, onValueChange = { code = it.filter(Char::isDigit).take(10) }, singleLine = true,
                label = { Text("10-digit pairing code") }, modifier = Modifier.fillMaxWidth(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
            )
            Button(onClick = { vm.pair(code) }, enabled = code.length == 10 && !state.pairingBusy, modifier = Modifier.fillMaxWidth()) {
                Text(if (state.pairingBusy) "Pairing…" else "Pair")
            }
        } else {
            Button(
                onClick = { confirmRevoke = true }, enabled = !state.pairingBusy, modifier = Modifier.fillMaxWidth(),
                colors = ButtonDefaults.buttonColors(containerColor = Red),
            ) { Text("Revoke pairing") }
        }
        state.pairingMessage?.let { Text(it, color = if (state.pairingMessageIsError) Red else Green) }

        SectionTitle("Connection")
        Text("Server: $host")
        Text("Status: ${state.connection.label}" + (state.connectionDetail?.let { " — $it" } ?: ""))
        if (state.isPaired) {
            Text("PC: ${pairing?.pcName} (${if (state.pcOnline) "online" else "offline"})")
            state.pcLastSeenMs?.let { Text("PC last seen: ${formatTime(it)}") }
        }
        Text("Credentials are kept in Android Keystore-backed encrypted storage and survive app restarts.", style = MaterialTheme.typography.bodySmall)

        SectionTitle("About")
        Text("Remote PC Control ${BuildConfig.VERSION_NAME}")
        Text("Stage 1: instructions are sent as plain text and acknowledged by the PC. Nothing is executed.", style = MaterialTheme.typography.bodySmall)
    }

    if (confirmRevoke) {
        AlertDialog(
            onDismissRequest = { confirmRevoke = false },
            title = { Text("Revoke pairing?") },
            text = { Text("This phone will stop being able to talk to the PC until you pair again with a new code.") },
            confirmButton = { TextButton(onClick = { confirmRevoke = false; vm.revokePairing() }) { Text("Revoke") } },
            dismissButton = { TextButton(onClick = { confirmRevoke = false }) { Text("Cancel") } },
        )
    }
}
