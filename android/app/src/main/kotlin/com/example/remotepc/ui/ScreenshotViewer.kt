package com.example.remotepc.ui

import android.app.Activity
import android.content.pm.ActivityInfo
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/** Expanded, landscape viewer. Stage 1 shows only the honest empty state; no image is simulated. */
@Composable
fun ScreenshotViewer(canRequest: Boolean, onRequest: () -> Unit, onExit: () -> Unit) {
    val activity = LocalContext.current as? Activity
    DisposableEffect(Unit) {
        activity?.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
        onDispose { activity?.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED }
    }
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        Column(Modifier.align(Alignment.Center), horizontalAlignment = Alignment.CenterHorizontally) {
            Text("No screenshot received yet", color = Color.White, fontWeight = FontWeight.Bold)
            Text("Screenshot capture is not active in Stage 1.", color = Color.LightGray)
        }
        OutlinedButton(onClick = onExit, modifier = Modifier.align(Alignment.TopEnd).padding(16.dp)) { Text("Exit", color = Color.White) }
        Button(onClick = onRequest, enabled = canRequest, modifier = Modifier.align(Alignment.BottomCenter).padding(16.dp)) {
            Text("Request another screenshot")
        }
    }
}
