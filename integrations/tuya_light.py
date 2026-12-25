"""Ttec / Tuya akıllı ampul yerel ağ kontrol istemcisi (`tinytuya`).

Google Home kısıtlarına takılmadan yerel LAN üzerinden aç/kapa, parlaklık,
renk ve durum sorgulaması yapar. `tinytuya` kurulu değilse veya cihaz
bilgileri eksikse açıklayıcı Türkçe JSON yanıtı döndürür.
"""

from __future__ import annotations

from typing import Any

try:
    import tinytuya
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    tinytuya = None  # type: ignore[assignment]


class TuyaLightClient:
    """Yerel ağda Tuya tabanlı akıllı ışık kontrolcüsü."""

    def __init__(
        self,
        device_id: str = "",
        ip: str = "",
        local_key: str = "",
        version: float = 3.3,
    ) -> None:
        self.device_id = (device_id or "").strip()
        self.ip = (ip or "").strip()
        self.local_key = (local_key or "").strip()
        self.version = float(version)
        self._device: Any = None

    def is_configured(self) -> bool:
        """Cihaz ID, yerel IP ve local key bilgisinin tamam olup olmadığını döner."""
        return bool(self.device_id and self.ip and self.local_key)

    def _missing_config_response(self) -> dict[str, Any]:
        missing: list[str] = []
        if not self.device_id:
            missing.append("TUYA_DEVICE_ID")
        if not self.ip:
            missing.append("TUYA_IP")
        if not self.local_key:
            missing.append("TUYA_LOCAL_KEY")
        return {
            "ok": False,
            "configured": False,
            "error": "tuya_not_configured",
            "missing": missing,
            "message": (
                f"Tuya ışık ayarları eksik: {', '.join(missing)}. "
                ".env dosyasında cihaz bilgilerini doldurun."
            ),
        }

    def _missing_dependency_response(self) -> dict[str, Any]:
        return {
            "ok": False,
            "configured": self.is_configured(),
            "error": "tinytuya_not_installed",
            "message": (
                "Tuya ışık kontrolü için 'tinytuya' paketi kurulu değil. "
                "Kurmak için: pip install tinytuya"
            ),
        }

    def _get_device(self) -> Any:
        if self._device is not None:
            return self._device
        device = tinytuya.BulbDevice(
            dev_id=self.device_id,
            address=self.ip,
            local_key=self.local_key,
            version=self.version,
        )
        device.set_socketPersistent(False)
        self._device = device
        return device

    def set_power(self, on: bool) -> dict[str, Any]:
        """Ampulü açar (True) veya kapatır (False)."""
        if not self.is_configured():
            return self._missing_config_response()
        if tinytuya is None:
            return self._missing_dependency_response()

        try:
            dev = self._get_device()
            result = dev.turn_on() if on else dev.turn_off()
            return {
                "ok": True,
                "power": bool(on),
                "result": result,
                "message": "Işık açıldı." if on else "Işık kapatıldı.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "tuya_error",
                "detail": str(exc),
                "message": f"Tuya güç komutu başarısız: {exc}",
            }

    def set_brightness(self, level: int) -> dict[str, Any]:
        """Parlaklık yüzdesini 1..100 aralığında ayarlar."""
        clamped = max(1, min(100, int(level)))
        if not self.is_configured():
            return self._missing_config_response()
        if tinytuya is None:
            return self._missing_dependency_response()

        try:
            dev = self._get_device()
            result = dev.set_brightness_percentage(clamped)
            return {
                "ok": True,
                "brightness": clamped,
                "result": result,
                "message": f"Parlaklık %{clamped} olarak ayarlandı.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "tuya_error",
                "detail": str(exc),
                "message": f"Tuya parlaklık komutu başarısız: {exc}",
            }

    def set_color(self, r: int, g: int, b: int) -> dict[str, Any]:
        """Ampul rengini RGB (0..255) değerleriyle ayarlar."""
        red = max(0, min(255, int(r)))
        green = max(0, min(255, int(g)))
        blue = max(0, min(255, int(b)))
        if not self.is_configured():
            return self._missing_config_response()
        if tinytuya is None:
            return self._missing_dependency_response()

        try:
            dev = self._get_device()
            result = dev.set_colour(red, green, blue)
            return {
                "ok": True,
                "rgb": [red, green, blue],
                "result": result,
                "message": f"Renk RGB({red}, {green}, {blue}) olarak ayarlandı.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "tuya_error",
                "detail": str(exc),
                "message": f"Tuya renk komutu başarısız: {exc}",
            }

    def status(self) -> dict[str, Any]:
        """Ampulün mevcut bağlantı ve DPS durumunu sorgular."""
        if not self.is_configured():
            return self._missing_config_response()
        if tinytuya is None:
            return self._missing_dependency_response()

        try:
            dev = self._get_device()
            data = dev.status()
            return {
                "ok": True,
                "ip": self.ip,
                "version": self.version,
                "status": data,
                "message": "Tuya cihaz durumu alındı.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "tuya_error",
                "detail": str(exc),
                "message": f"Tuya durum sorgusu başarısız: {exc}",
            }
