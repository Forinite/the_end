package com.example.remotepc.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun MainScreen(
    state: UiState,
    vm: MainViewModel,
    onOpenSettings: () -> Unit,
    onOpenViewer: () -> Unit,
) {
    Column(Modifier.statusBarsPadding().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Text("Remote PC Control", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            TextButton(onClick = onOpenSettings) { Text("Settings") }
        }

        // Connection + PC identity
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatusDot(state.connection.color())
                    Text("Server: ${state.connection.label}" + (state.connectionDetail?.let { " — $it" } ?: ""), fontWeight = FontWeight.Bold)
                }
                val pc = state.pairing
                when {
                    state.configError != null -> Text(state.configError, color = Red)
                    pc?.status == "active" -> Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        StatusDot(if (state.pcOnline) Green else Grey)
                        Text("${pc.pcName}: " + if (state.pcOnline) "online" else "offline / not seen recently")
                    }
                    pc?.status == "revoked" -> Text("Pairing was revoked. Open Settings to pair again.", color = Red)
                    else -> Text("Not paired. Open Settings and enter the code shown on the PC.", color = Amber)
                }
            }
        }

        // Screenshot area (prominent, mid-screen). Stage 1: honest empty state only.
        SectionTitle("PC screenshot")
        Card(Modifier.fillMaxWidth().aspectRatio(16f / 9f).clickable(onClick = onOpenViewer)) {
            Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("🖥", fontSize = 36.sp)
                    Text("No screenshot received yet", fontWeight = FontWeight.Bold)
                    Text("Screenshot capture is not active in Stage 1.\nTap to open the expanded viewer.", textAlign = TextAlign.Center, fontSize = 12.sp, color = Grey)
                }
            }
        }
        Button(onClick = { vm.sendQuick("screenshot") }, enabled = state.isPaired, modifier = Modifier.fillMaxWidth()) {
            Text("Capture screenshot (sends text “screenshot”)")
        }

        // Capabilities
        SectionTitle("PC capabilities")
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            CapabilityCard("📷", "Screenshot", "Capture the PC display", "screenshot", Modifier.weight(1f))
            CapabilityCard("🔊", "Volume", "Set PC volume", "volume:50", Modifier.weight(1f))
            CapabilityCard("🖥", "Display info", "Monitor details", "display:info", Modifier.weight(1f))
        }

        // Command testing
        SectionTitle("Command testing")
        OutlinedTextField(
            value = state.input, onValueChange = vm::setInput, modifier = Modifier.fillMaxWidth(), minLines = 3,
            label = { Text("Instruction (plain text)") }, isError = state.inputError != null,
            supportingText = { Text(state.inputError ?: "${state.input.length}/2000") },
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = vm::clearInput, enabled = state.input.isNotEmpty()) { Text("Clear") }
            Button(onClick = vm::sendInput, modifier = Modifier.weight(1f)) { Text("Send") }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            for (preset in listOf("screenshot", "volume:50", "display:info")) {
                FilledTonalButton(onClick = { vm.sendQuick(preset) }, enabled = state.isPaired, modifier = Modifier.weight(1f)) {
                    Text(preset, fontFamily = FontFamily.Monospace, fontSize = 11.sp, maxLines = 1)
                }
            }
        }
        Text("These buttons only send text. Stage 1 does not perform any action on the PC.", fontSize = 11.sp, color = Grey)

        SectionTitle("Sent instructions")
        if (state.messages.isEmpty()) Text("Nothing sent yet.", color = Grey)
        state.messages.take(20).forEach { MessageCard(it, vm::retry) }
    }
}
