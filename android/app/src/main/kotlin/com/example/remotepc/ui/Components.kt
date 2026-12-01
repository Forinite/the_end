package com.example.remotepc.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private val timeFormat = DateTimeFormatter.ofPattern("HH:mm:ss").withZone(ZoneId.systemDefault())
fun formatTime(ms: Long): String = timeFormat.format(Instant.ofEpochMilli(ms))

val Green = Color(0xFF2E9E5B)
val Amber = Color(0xFFE0A800)
val Red = Color(0xFFD64545)
val Grey = Color(0xFF8A8F98)

@Composable
fun StatusDot(color: Color) {
    Box(Modifier.size(10.dp).background(color, CircleShape))
}

fun ConnectionStatus.color(): Color = when (this) {
    ConnectionStatus.CONNECTED -> Green
    ConnectionStatus.CONNECTING, ConnectionStatus.RECONNECTING -> Amber
    else -> Red
}

@Composable
fun CapabilityCard(icon: String, name: String, description: String, example: String, modifier: Modifier = Modifier) {
    Card(modifier) {
        Column(Modifier.padding(10.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(icon, fontSize = 26.sp)
            Text(name, fontWeight = FontWeight.Bold, fontSize = 13.sp)
            Text(description, fontSize = 11.sp, color = Grey)
            Text(example, fontFamily = FontFamily.Monospace, fontSize = 11.sp, modifier = Modifier.padding(top = 4.dp))
            Text("Planned — not active", fontSize = 10.sp, color = Amber, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
fun MessageCard(message: UiMessage, onRetry: (String) -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp)) {
            // Instruction text is shown verbatim as plain text.
            Text(message.text, fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                val (label, color) = when (message.status) {
                    DeliveryStatus.SENDING -> "Sending…" to Amber
                    DeliveryStatus.SENT -> "Sent — waiting for PC to acknowledge" to Amber
                    DeliveryStatus.DELIVERED -> "✔ Acknowledged by PC" + (message.receivedAtMs?.let { " at ${formatTime(it)}" } ?: "") to Green
                    DeliveryStatus.FAILED -> "Failed: ${message.error ?: "unknown error"}" to Red
                }
                Text("${formatTime(message.createdAtMs)} · $label", fontSize = 12.sp, color = color, modifier = Modifier.weight(1f))
                if (message.status == DeliveryStatus.FAILED) TextButton(onClick = { onRetry(message.id) }) { Text("Retry") }
            }
        }
    }
}

@Composable
fun SectionTitle(text: String) =
    Text(text, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 12.dp, bottom = 4.dp))
