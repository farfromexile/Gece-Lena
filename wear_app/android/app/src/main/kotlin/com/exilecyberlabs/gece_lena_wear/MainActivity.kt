package com.exilecyberlabs.gece_lena_wear

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.InputDevice
import android.view.MotionEvent
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.time.Instant
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.roundToInt

/**
 * Galaxy Watch8 Classic (Wear OS) native nabız sensörü köprüsü.
 *
 * MethodChannel: "com.exilecyberlabs.gece_lena_wear/health"
 * Desteklenen metotlar:
 *  - getHeartRate: Anlık veya önbellekteki son nabız ölçümünü okur.
 *  - startHeartRateMonitor: 60 saniyede bir örnekleme akışını başlatır.
 *  - stopHeartRateMonitor: Nabız izleyicisini durdurur.
 *  - requestBodySensorsPermission: Çalışma zamanı BODY_SENSORS iznini ister.
 */
class MainActivity : FlutterActivity(), SensorEventListener {

    companion object {
        private const val CHANNEL_NAME = "com.exilecyberlabs.gece_lena_wear/health"
        private const val ROTARY_CHANNEL_NAME = "com.exilecyberlabs.gece_lena_wear/rotary"
        private const val PERM_READ_HEART_RATE = "android.permission.health.READ_HEART_RATE"
        private const val LOG_TAG = "GeceLenaHR"
        private const val REQUEST_CODE_BODY_SENSORS = 4108
        private const val SAMPLE_INTERVAL_MS = 60_000L
        private const val ONE_SHOT_TIMEOUT_MS = 15_000L
        private const val SOURCE_DEVICE = "watch8-classic"
    }

    private var healthChannel: MethodChannel? = null
    private var rotaryChannel: MethodChannel? = null
    private var sensorManager: SensorManager? = null
    private var heartRateSensor: Sensor? = null

    private val mainHandler = Handler(Looper.getMainLooper())
    private var isMonitoring = false
    private var isListenerRegistered = false
    private var monitorSampleEmitted = false
    private var monitorIntervalMs = SAMPLE_INTERVAL_MS

    private var lastBpm: Int? = null
    private var lastAccuracy: Int? = null
    private var lastRecordedAtIso: String? = null

    private var pendingOneShotResult: MethodChannel.Result? = null
    private var pendingOneShotDone: AtomicBoolean? = null
    private var pendingOneShotTimeout: Runnable? = null
    private var pendingPermissionResult: MethodChannel.Result? = null

    private val periodicSampleRunnable = object : Runnable {
        override fun run() {
            if (!isMonitoring) return
            val bpm = lastBpm
            if (bpm != null && bpm > 0) {
                healthChannel?.invokeMethod("onHeartRateSample", buildStatusMap(
                    ok = true,
                    status = "ok",
                    message = "60 sn periyodik nabız örneği alındı."
                ))
            }
            mainHandler.postDelayed(this, monitorIntervalMs)
        }
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        sensorManager = getSystemService(Context.SENSOR_SERVICE) as? SensorManager
        heartRateSensor = sensorManager?.getDefaultSensor(Sensor.TYPE_HEART_RATE)
        Log.i(
            LOG_TAG,
            "configureFlutterEngine sdk=${Build.VERSION.SDK_INT} sensor=${heartRateSensor?.name} vendor=${heartRateSensor?.vendor} perm=${hasBodySensorsPermission()}"
        )

        val channel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL_NAME)
        healthChannel = channel
        rotaryChannel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, ROTARY_CHANNEL_NAME)

        channel.setMethodCallHandler { call, result ->
            when (call.method) {
                "getHeartRate" -> handleGetHeartRate(result)
                "startHeartRateMonitor" -> {
                    val intervalMs = call.argument<Int>("intervalMs")?.toLong() ?: SAMPLE_INTERVAL_MS
                    handleStartMonitor(intervalMs.coerceAtLeast(10_000L), result)
                }
                "stopHeartRateMonitor" -> handleStopMonitor(result)
                "requestBodySensorsPermission" -> handleRequestPermission(result)
                else -> result.notImplemented()
            }
        }
    }

    private fun isPermissionDefined(permission: String): Boolean {
        return try {
            packageManager.getPermissionInfo(permission, 0)
            true
        } catch (_: Exception) {
            false
        }
    }

    private fun hasBodySensorsPermission(): Boolean {
        val hasReadHr = checkSelfPermission(PERM_READ_HEART_RATE) == PackageManager.PERMISSION_GRANTED
        val hasBodySensors = checkSelfPermission(Manifest.permission.BODY_SENSORS) == PackageManager.PERMISSION_GRANTED
        return if (Build.VERSION.SDK_INT >= 36) {
            hasReadHr
        } else if (isPermissionDefined(PERM_READ_HEART_RATE)) {
            hasReadHr || hasBodySensors
        } else {
            hasBodySensors
        }
    }

    private fun isSensorAvailable(): Boolean {
        return heartRateSensor != null
    }

    private fun buildStatusMap(
        ok: Boolean,
        status: String,
        message: String,
    ): Map<String, Any?> {
        return mapOf(
            "ok" to ok,
            "bpm" to lastBpm,
            "accuracy" to lastAccuracy,
            "recordedAt" to lastRecordedAtIso,
            "sourceDevice" to SOURCE_DEVICE,
            "sensorAvailable" to isSensorAvailable(),
            "permissionGranted" to hasBodySensorsPermission(),
            "monitoring" to isMonitoring,
            "status" to status,
            "message" to message,
        )
    }

    private fun registerSensorListener(): Boolean {
        val manager = sensorManager
        val sensor = heartRateSensor
        if (manager == null || sensor == null) {
            Log.w(LOG_TAG, "registerSensorListener: sensor veya manager null")
            return false
        }
        val readHrOk = checkSelfPermission(PERM_READ_HEART_RATE) == PackageManager.PERMISSION_GRANTED
        val bodyOk = checkSelfPermission(Manifest.permission.BODY_SENSORS) == PackageManager.PERMISSION_GRANTED
        if (!hasBodySensorsPermission()) {
            Log.w(LOG_TAG, "registerSensorListener: izin eksik (READ_HEART_RATE=$readHrOk, BODY_SENSORS=$bodyOk)")
            return false
        }
        if (isListenerRegistered) return true

        val registered = manager.registerListener(
            this,
            sensor,
            SensorManager.SENSOR_DELAY_FASTEST
        )
        isListenerRegistered = registered
        Log.i(
            LOG_TAG,
            "registerSensorListener registered=$registered delay=FASTEST sensor=${sensor.name} READ_HEART_RATE=$readHrOk BODY_SENSORS=$bodyOk"
        )
        return registered
    }

    private fun unregisterSensorListenerIfIdle() {
        if (!isMonitoring && pendingOneShotResult == null && isListenerRegistered) {
            sensorManager?.unregisterListener(this)
            isListenerRegistered = false
            Log.i(LOG_TAG, "unregisterSensorListenerIfIdle: dinleyici durduruldu")
        }
    }

    private fun handleGetHeartRate(result: MethodChannel.Result) {
        if (!isSensorAvailable()) {
            result.success(
                buildStatusMap(
                    ok = false,
                    status = "unsupported",
                    message = "Bu cihazda veya emülatörde nabız sensörü bulunamadı."
                )
            )
            return
        }

        if (!hasBodySensorsPermission()) {
            Log.w(LOG_TAG, "handleGetHeartRate: permission_denied")
            result.success(
                buildStatusMap(
                    ok = false,
                    status = "permission_denied",
                    message = "Nabız sensörü için READ_HEART_RATE izni gerekli."
                )
            )
            return
        }

        // İzleyici zaten çalışıyorsa ve geçerli son değer varsa hemen döndür.
        val cachedBpm = lastBpm
        if (isMonitoring && cachedBpm != null && cachedBpm in 25..260) {
            result.success(
                buildStatusMap(
                    ok = true,
                    status = "ok",
                    message = "Canlı nabız değeri okundu."
                )
            )
            return
        }

        // Önceki bekleyen tek-atımlık okuma varsa güvenle sonlandır.
        cancelPendingOneShot(
            buildStatusMap(
                ok = false,
                status = "cancelled",
                message = "Yeni nabız ölçüm isteğiyle iptal edildi."
            )
        )

        val doneFlag = AtomicBoolean(false)
        pendingOneShotResult = result
        pendingOneShotDone = doneFlag

        val started = registerSensorListener()
        if (!started) {
            cancelPendingOneShot(
                buildStatusMap(
                    ok = false,
                    status = "sensor_error",
                    message = "Nabız sensörü başlatılamadı."
                )
            )
            return
        }

        val timeoutTask = Runnable {
            if (doneFlag.compareAndSet(false, true)) {
                val res = pendingOneShotResult
                pendingOneShotResult = null
                pendingOneShotDone = null
                pendingOneShotTimeout = null
                unregisterSensorListenerIfIdle()

                val fallbackBpm = lastBpm
                if (fallbackBpm != null && fallbackBpm in 25..260) {
                    res?.success(
                        buildStatusMap(
                            ok = true,
                            status = "cached",
                            message = "Son kaydedilen nabız ölçümü kullanıldı."
                        )
                    )
                } else {
                    res?.success(
                        buildStatusMap(
                            ok = false,
                            status = "waiting",
                            message = "Sensörden ölçüm bekleniyor; saatin bileğe temas ettiğini kontrol edin."
                        )
                    )
                }
            }
        }
        pendingOneShotTimeout = timeoutTask
        mainHandler.postDelayed(timeoutTask, ONE_SHOT_TIMEOUT_MS)
    }

    private fun handleStartMonitor(intervalMs: Long, result: MethodChannel.Result) {
        if (!isSensorAvailable()) {
            result.success(
                buildStatusMap(
                    ok = false,
                    status = "unsupported",
                    message = "Bu cihazda veya emülatörde nabız sensörü bulunamadı."
                )
            )
            return
        }

        if (!hasBodySensorsPermission()) {
            Log.w(LOG_TAG, "handleStartMonitor: permission_denied")
            result.success(
                buildStatusMap(
                    ok = false,
                    status = "permission_denied",
                    message = "Sürekli izleme için READ_HEART_RATE izni gerekli."
                )
            )
            return
        }

        isMonitoring = true
        monitorSampleEmitted = false
        val registered = registerSensorListener()
        if (!registered) {
            isMonitoring = false
            result.success(
                buildStatusMap(
                    ok = false,
                    status = "sensor_error",
                    message = "Nabız izleyicisi başlatılamadı."
                )
            )
            return
        }

        monitorIntervalMs = intervalMs
        mainHandler.removeCallbacks(periodicSampleRunnable)
        mainHandler.postDelayed(periodicSampleRunnable, monitorIntervalMs)

        result.success(
            buildStatusMap(
                ok = true,
                status = "monitoring",
                message = "60 sn periyodik nabız izleyici başlatıldı."
            )
        )
    }

    private fun handleStopMonitor(result: MethodChannel.Result) {
        isMonitoring = false
        monitorSampleEmitted = false
        mainHandler.removeCallbacks(periodicSampleRunnable)
        unregisterSensorListenerIfIdle()
        Log.i(LOG_TAG, "handleStopMonitor: durduruldu")
        result.success(
            buildStatusMap(
                ok = true,
                status = "stopped",
                message = "Nabız izleyici durduruldu."
            )
        )
    }

    private fun handleRequestPermission(result: MethodChannel.Result) {
        if (hasBodySensorsPermission()) {
            result.success(
                buildStatusMap(
                    ok = true,
                    status = "granted",
                    message = "Nabız sensörü izni zaten verilmiş."
                )
            )
            return
        }

        pendingPermissionResult?.success(
            buildStatusMap(
                ok = false,
                status = "cancelled",
                message = "Önceki izin isteği yenilendi."
            )
        )
        pendingPermissionResult = result
        val permsToRequest = if (Build.VERSION.SDK_INT >= 36 || isPermissionDefined(PERM_READ_HEART_RATE)) {
            arrayOf(PERM_READ_HEART_RATE, Manifest.permission.BODY_SENSORS)
        } else {
            arrayOf(Manifest.permission.BODY_SENSORS)
        }
        Log.i(LOG_TAG, "handleRequestPermission: ${permsToRequest.joinToString(",")}")
        requestPermissions(permsToRequest, REQUEST_CODE_BODY_SENSORS)
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray,
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != REQUEST_CODE_BODY_SENSORS) return

        val granted = hasBodySensorsPermission()
        Log.i(
            LOG_TAG,
            "onRequestPermissionsResult granted=$granted perms=${permissions.joinToString(",")} results=${grantResults.joinToString(",")}"
        )
        val callback = pendingPermissionResult
        pendingPermissionResult = null
        callback?.success(
            buildStatusMap(
                ok = granted,
                status = if (granted) "granted" else "permission_denied",
                message = if (granted) {
                    "Nabız sensörü izni onaylandı."
                } else {
                    "READ_HEART_RATE izni reddedildi."
                }
            )
        )
    }

    override fun onSensorChanged(event: SensorEvent?) {
        if (event?.sensor?.type != Sensor.TYPE_HEART_RATE) return
        val raw = event.values.firstOrNull() ?: return
        val bpm = raw.roundToInt()
        Log.i(LOG_TAG, "onSensorChanged raw=$raw bpm=$bpm acc=${event.accuracy}")
        if (bpm !in 25..260) return

        lastBpm = bpm
        lastAccuracy = event.accuracy
        lastRecordedAtIso = Instant.now().toString()

        val doneFlag = pendingOneShotDone
        if (doneFlag != null && doneFlag.compareAndSet(false, true)) {
            pendingOneShotTimeout?.let { mainHandler.removeCallbacks(it) }
            val res = pendingOneShotResult
            pendingOneShotResult = null
            pendingOneShotDone = null
            pendingOneShotTimeout = null
            unregisterSensorListenerIfIdle()
            res?.success(
                buildStatusMap(
                    ok = true,
                    status = "ok",
                    message = "Anlık nabız ölçümü alındı."
                )
            )
        }

        // İzleyici aktifken ilk geçerli ölçümü 60 sn beklemeden Flutter'a anında ilet.
        if (isMonitoring && !monitorSampleEmitted) {
            monitorSampleEmitted = true
            Log.i(LOG_TAG, "onSensorChanged -> immediate onHeartRateSample bpm=$bpm")
            healthChannel?.invokeMethod(
                "onHeartRateSample",
                buildStatusMap(
                    ok = true,
                    status = "ok",
                    message = "Canlı nabız ölçümü alındı."
                )
            )
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {
        if (sensor?.type == Sensor.TYPE_HEART_RATE) {
            lastAccuracy = accuracy
            Log.i(LOG_TAG, "onAccuracyChanged accuracy=$accuracy")
        }
    }

    private fun cancelPendingOneShot(payload: Map<String, Any?>) {
        pendingOneShotTimeout?.let { mainHandler.removeCallbacks(it) }
        val doneFlag = pendingOneShotDone
        if (doneFlag != null && doneFlag.compareAndSet(false, true)) {
            pendingOneShotResult?.success(payload)
        }
        pendingOneShotResult = null
        pendingOneShotDone = null
        pendingOneShotTimeout = null
        unregisterSensorListenerIfIdle()
    }

    private fun handleRotaryEvent(event: MotionEvent): Boolean {
        if (event.action == MotionEvent.ACTION_SCROLL &&
            event.isFromSource(InputDevice.SOURCE_ROTARY_ENCODER)
        ) {
            // Saat yönü pozitif, tersi negatif olacak şekilde standart Wear OS yönü.
            val delta = -event.getAxisValue(MotionEvent.AXIS_SCROLL)
            if (delta != 0f) {
                rotaryChannel?.invokeMethod("onRotary", delta.toDouble())
            }
            return true
        }
        return false
    }

    override fun dispatchGenericMotionEvent(ev: MotionEvent?): Boolean {
        if (ev != null && handleRotaryEvent(ev)) {
            return true
        }
        return super.dispatchGenericMotionEvent(ev)
    }

    override fun onGenericMotionEvent(event: MotionEvent?): Boolean {
        if (event != null && handleRotaryEvent(event)) {
            return true
        }
        return super.onGenericMotionEvent(event)
    }

    override fun onResume() {
        super.onResume()
        window?.decorView?.post {
            window?.decorView?.requestFocus()
        }
    }

    override fun onDestroy() {
        isMonitoring = false
        mainHandler.removeCallbacksAndMessages(null)
        if (isListenerRegistered) {
            sensorManager?.unregisterListener(this)
            isListenerRegistered = false
        }
        pendingOneShotResult = null
        pendingOneShotDone = null
        pendingOneShotTimeout = null
        pendingPermissionResult = null
        super.onDestroy()
    }
}
