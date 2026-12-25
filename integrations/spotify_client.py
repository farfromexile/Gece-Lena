"""Spotify Premium Web API istemcisi.

`spotipy` kuruluysa resmi istemciyi kullanır; yoksa `httpx` ile hafif REST
çağrısı dener. Eksik paket veya kimlik bilgisi durumunda uygulama çökmez,
açıklayıcı Türkçe JSON sözlüğü döndürür.
"""

from __future__ import annotations

import base64
from typing import Any

try:
    import spotipy
    from spotipy.oauth2 import SpotifyOAuth
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    spotipy = None  # type: ignore[assignment]
    SpotifyOAuth = None  # type: ignore[assignment]

try:
    import httpx
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    httpx = None  # type: ignore[assignment]

SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_API_BASE = "https://api.spotify.com/v1"


class SpotifyClient:
    """Spotify oynatma ve arama kontrolü için sarmalayıcı."""

    def __init__(
        self,
        client_id: str = "",
        client_secret: str = "",
        redirect_uri: str = "http://127.0.0.1:8888/callback",
        refresh_token: str = "",
    ) -> None:
        self.client_id = (client_id or "").strip()
        self.client_secret = (client_secret or "").strip()
        self.redirect_uri = (redirect_uri or "http://127.0.0.1:8888/callback").strip()
        self.refresh_token = (refresh_token or "").strip()
        self._sp: Any = None
        self._access_token: str | None = None

    def is_configured(self) -> bool:
        """Gerekli Spotify kimlik bilgilerinin tanımlı olup olmadığını döndürür."""
        return bool(self.client_id and self.client_secret and self.refresh_token)

    def _missing_config_response(self) -> dict[str, Any]:
        missing: list[str] = []
        if not self.client_id:
            missing.append("SPOTIFY_CLIENT_ID")
        if not self.client_secret:
            missing.append("SPOTIFY_CLIENT_SECRET")
        if not self.refresh_token:
            missing.append("SPOTIFY_REFRESH_TOKEN")
        return {
            "ok": False,
            "configured": False,
            "error": "spotify_not_configured",
            "missing": missing,
            "message": (
                "Spotify kimlik bilgileri eksik: "
                f"{', '.join(missing)}. .env dosyasını doldurun."
            ),
        }

    def _missing_dependency_response(self) -> dict[str, Any]:
        return {
            "ok": False,
            "configured": self.is_configured(),
            "error": "spotify_dependency_missing",
            "message": (
                "Spotify kontrolü için 'spotipy' veya 'httpx' paketi kurulu değil. "
                "Kurmak için: pip install spotipy httpx"
            ),
        }

    def _get_spotipy(self) -> Any:
        if self._sp is not None:
            return self._sp
        if spotipy is None or SpotifyOAuth is None:
            return None
        auth_manager = SpotifyOAuth(
            client_id=self.client_id,
            client_secret=self.client_secret,
            redirect_uri=self.redirect_uri,
            scope="user-modify-playback-state user-read-playback-state",
            open_browser=False,
        )
        token_info = auth_manager.refresh_access_token(self.refresh_token)
        access_token = token_info.get("access_token") if isinstance(token_info, dict) else None
        if not access_token:
            raise RuntimeError("Spotify access token yenilenemedi.")
        self._access_token = access_token
        self._sp = spotipy.Spotify(auth=access_token)
        return self._sp

    def _refresh_token_httpx(self) -> str:
        if httpx is None:
            raise RuntimeError("httpx kurulu değil.")
        basic = base64.b64encode(
            f"{self.client_id}:{self.client_secret}".encode("utf-8")
        ).decode("ascii")
        resp = httpx.post(
            SPOTIFY_TOKEN_URL,
            headers={"Authorization": f"Basic {basic}"},
            data={
                "grant_type": "refresh_token",
                "refresh_token": self.refresh_token,
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        data = resp.json()
        token = data.get("access_token")
        if not token:
            raise RuntimeError("Spotify token yanıtında access_token bulunamadı.")
        self._access_token = token
        return token

    def _httpx_request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        token = self._access_token or self._refresh_token_httpx()
        url = f"{SPOTIFY_API_BASE}{path}"
        resp = httpx.request(
            method,
            url,
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            json=json_body,
            timeout=15.0,
        )
        if resp.status_code == 401:
            token = self._refresh_token_httpx()
            resp = httpx.request(
                method,
                url,
                headers={"Authorization": f"Bearer {token}"},
                params=params,
                json=json_body,
                timeout=15.0,
            )
        return resp

    def play_track(self, query: str) -> dict[str, Any]:
        """Şarkı/sanatçı arayıp aktif Spotify cihazında oynatır."""
        cleaned = (query or "").strip()
        if not cleaned:
            return {
                "ok": False,
                "error": "empty_query",
                "message": "Çalınacak şarkı veya sanatçı adı boş olamaz.",
            }
        if not self.is_configured():
            return self._missing_config_response()
        if spotipy is None and httpx is None:
            return self._missing_dependency_response()

        try:
            if spotipy is not None:
                sp = self._get_spotipy()
                results = sp.search(q=cleaned, type="track", limit=1)
                items = results.get("tracks", {}).get("items", [])
                if not items:
                    return {
                        "ok": False,
                        "error": "track_not_found",
                        "query": cleaned,
                        "message": f"'{cleaned}' için Spotify üzerinde parça bulunamadı.",
                    }
                track = items[0]
                sp.start_playback(uris=[track["uri"]])
                artists = ", ".join(a["name"] for a in track.get("artists", []))
                return {
                    "ok": True,
                    "backend": "spotipy",
                    "track": track.get("name"),
                    "artists": artists,
                    "uri": track.get("uri"),
                    "message": f"Oynatılıyor: {track.get('name')} — {artists}",
                }

            search_resp = self._httpx_request(
                "GET", "/search", params={"q": cleaned, "type": "track", "limit": 1}
            )
            search_resp.raise_for_status()
            items = search_resp.json().get("tracks", {}).get("items", [])
            if not items:
                return {
                    "ok": False,
                    "error": "track_not_found",
                    "query": cleaned,
                    "message": f"'{cleaned}' için Spotify üzerinde parça bulunamadı.",
                }
            track = items[0]
            play_resp = self._httpx_request(
                "PUT", "/me/player/play", json_body={"uris": [track["uri"]]}
            )
            play_resp.raise_for_status()
            artists = ", ".join(a["name"] for a in track.get("artists", []))
            return {
                "ok": True,
                "backend": "httpx",
                "track": track.get("name"),
                "artists": artists,
                "uri": track.get("uri"),
                "message": f"Oynatılıyor: {track.get('name')} — {artists}",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "spotify_api_error",
                "detail": str(exc),
                "message": f"Spotify oynatma sırasında hata oluştu: {exc}",
            }

    def control(self, action: str, value: int | None = None) -> dict[str, Any]:
        """Oynatma kontrolü yapar: play / pause / next / prev / volume."""
        act = (action or "").strip().lower()
        aliases = {"previous": "prev", "resume": "play", "stop": "pause"}
        act = aliases.get(act, act)

        valid_actions = {"play", "pause", "next", "prev", "volume"}
        if act not in valid_actions:
            return {
                "ok": False,
                "error": "invalid_action",
                "action": action,
                "message": (
                    f"Geçersiz Spotify komutu: '{action}'. "
                    "Desteklenenler: play, pause, next, prev, volume."
                ),
            }

        volume_level: int | None = None
        if act == "volume":
            raw_vol = 50 if value is None else int(value)
            volume_level = max(0, min(100, raw_vol))

        if not self.is_configured():
            return self._missing_config_response()
        if spotipy is None and httpx is None:
            return self._missing_dependency_response()

        try:
            if spotipy is not None:
                sp = self._get_spotipy()
                if act == "play":
                    sp.start_playback()
                elif act == "pause":
                    sp.pause_playback()
                elif act == "next":
                    sp.next_track()
                elif act == "prev":
                    sp.previous_track()
                elif act == "volume" and volume_level is not None:
                    sp.volume(volume_level)
                return {
                    "ok": True,
                    "backend": "spotipy",
                    "action": act,
                    "value": volume_level,
                    "message": f"Spotify komutu uygulandı: {act}",
                }

            if act == "play":
                resp = self._httpx_request("PUT", "/me/player/play")
            elif act == "pause":
                resp = self._httpx_request("PUT", "/me/player/pause")
            elif act == "next":
                resp = self._httpx_request("POST", "/me/player/next")
            elif act == "prev":
                resp = self._httpx_request("POST", "/me/player/previous")
            else:
                resp = self._httpx_request(
                    "PUT",
                    "/me/player/volume",
                    params={"volume_percent": volume_level},
                )
            resp.raise_for_status()
            return {
                "ok": True,
                "backend": "httpx",
                "action": act,
                "value": volume_level,
                "message": f"Spotify komutu uygulandı: {act}",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error": "spotify_api_error",
                "action": act,
                "detail": str(exc),
                "message": f"Spotify kontrol komutu başarısız ({act}): {exc}",
            }
