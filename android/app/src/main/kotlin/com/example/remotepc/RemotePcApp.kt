package com.example.remotepc

import android.app.Application
import com.example.remotepc.data.Backend

class RemotePcApp : Application() {
    lateinit var backend: Backend
        private set

    override fun onCreate() {
        super.onCreate()
        backend = Backend(this)
    }
}
