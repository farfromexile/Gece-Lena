package com.exilecyberlabs.gece_lena

import android.Manifest
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.speech.RecognizerIntent
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    companion object {
        private const val SPEECH_CHANNEL = "com.exilecyberlabs.gece_lena/speech"
        private const val REQ_AUDIO_PERMISSION = 4101
        private const val REQ_SPEECH_RECOGNITION = 4102
    }

    private var pendingSpeechResult: MethodChannel.Result? = null
    private var pendingStartAfterPerm: Boolean = false

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, SPEECH_CHANNEL)
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "startListening" -> handleStartListening(result)
                    else -> result.notImplemented()
                }
            }
    }

    private fun handleStartListening(result: MethodChannel.Result) {
        if (pendingSpeechResult != null) {
            result.error("BUSY", "Ses tanıma zaten açık.", null)
            return
        }
        val granted = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.RECORD_AUDIO
        ) == PackageManager.PERMISSION_GRANTED

        if (!granted) {
            pendingSpeechResult = result
            pendingStartAfterPerm = true
            ActivityCompat.requestPermissions(
                this,
                arrayOf(Manifest.permission.RECORD_AUDIO),
                REQ_AUDIO_PERMISSION
            )
            return
        }

        launchSpeechIntent(result)
    }

    private fun launchSpeechIntent(result: MethodChannel.Result) {
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM
            )
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "tr-TR")
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "tr-TR")
            putExtra(RecognizerIntent.EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE, true)
            putExtra(RecognizerIntent.EXTRA_PROMPT, "Gece Lena dinliyor...")
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
        }
        try {
            pendingSpeechResult = result
            @Suppress("DEPRECATION")
            startActivityForResult(intent, REQ_SPEECH_RECOGNITION)
        } catch (_: ActivityNotFoundException) {
            pendingSpeechResult = null
            result.success(
                mapOf(
                    "ok" to false,
                    "error" to "Cihazda Türkçe ses tanıma servisi bulunamadı."
                )
            )
        } catch (e: Exception) {
            pendingSpeechResult = null
            result.success(
                mapOf(
                    "ok" to false,
                    "error" to "Ses tanıma başlatılamadı: ${e.message}"
                )
            )
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQ_AUDIO_PERMISSION && pendingStartAfterPerm) {
            pendingStartAfterPerm = false
            val res = pendingSpeechResult
            pendingSpeechResult = null
            if (res == null) return
            val granted = grantResults.isNotEmpty() &&
                grantResults[0] == PackageManager.PERMISSION_GRANTED
            if (granted) {
                launchSpeechIntent(res)
            } else {
                res.success(
                    mapOf(
                        "ok" to false,
                        "error" to "Mikrofon izni verilmedi."
                    )
                )
            }
        }
    }

    @Suppress("DEPRECATION")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQ_SPEECH_RECOGNITION) {
            val res = pendingSpeechResult
            pendingSpeechResult = null
            if (res == null) return
            if (resultCode == Activity.RESULT_OK && data != null) {
                val matches = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                val text = matches?.firstOrNull()?.trim().orEmpty()
                if (text.isNotEmpty()) {
                    res.success(mapOf("ok" to true, "text" to text))
                } else {
                    res.success(mapOf("ok" to false, "error" to "Konuşma algılanamadı."))
                }
            } else {
                res.success(mapOf("ok" to false, "cancelled" to true, "error" to "Dinleme iptal edildi."))
            }
        }
    }
}
