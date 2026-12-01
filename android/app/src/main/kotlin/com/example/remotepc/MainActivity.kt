package com.example.remotepc

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.remotepc.ui.AppTheme
import com.example.remotepc.ui.MainScreen
import com.example.remotepc.ui.MainViewModel
import com.example.remotepc.ui.ScreenshotViewer
import com.example.remotepc.ui.SettingsScreen

private enum class Screen { MAIN, SETTINGS, VIEWER }

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            AppTheme {
                Surface(Modifier.fillMaxSize()) {
                    val vm: MainViewModel = viewModel()
                    val state by vm.state.collectAsStateWithLifecycle()
                    var screen by rememberSaveable { mutableStateOf(Screen.MAIN) }
                    BackHandler(enabled = screen != Screen.MAIN) { screen = Screen.MAIN }
                    when (screen) {
                        Screen.MAIN -> MainScreen(state, vm, onOpenSettings = { screen = Screen.SETTINGS }, onOpenViewer = { screen = Screen.VIEWER })
                        Screen.SETTINGS -> SettingsScreen(state, vm, onBack = { screen = Screen.MAIN })
                        Screen.VIEWER -> ScreenshotViewer(state.isPaired, onRequest = { vm.sendQuick("screenshot") }, onExit = { screen = Screen.MAIN })
                    }
                }
            }
        }
    }
}
