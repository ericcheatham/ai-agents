"""Minimal client for Garmin's official Personal API (stdlib only).

Auth: POST the personal API key to the token endpoint, get a ~24h access token,
then send it as a Bearer token on GET requests.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Callable
from urllib.parse import urlencode

BASE_URL = "https://personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
TOKEN_TTL_S = 23 * 3600  # documented ~24h; refresh a bit early

Send = Callable[[str, str, dict], "tuple[int, str]"]


class GarminError(Exception):
    pass


def _urllib_send(method: str, url: str, headers: dict) -> tuple[int, str]:
    req = urllib.request.Request(url, method=method, headers=headers,
                                 data=b"" if method == "POST" else None)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


class GarminClient:
    def __init__(self, api_key: str, send: Send = _urllib_send):
        self._key = api_key
        self._send = send
        self._token: str | None = None
        self._expires = 0.0

    def _fetch_token(self) -> str:
        status, body = self._send("POST", BASE_URL + TOKEN_PATH,
                                  {"Authorization": f"ApiKey {self._key}", "Accept": "*/*"})
        if status in (401, 403):
            raise GarminError(f"Garmin refused the personal API key (HTTP {status}). "
                              "It may be wrong, expired or revoked; create a new one in Garmin Connect.")
        if status != 200 or not body.strip():
            snippet = " ".join(body.split())[:150].replace(self._key, "<key>")
            raise GarminError(f"Garmin token request failed (HTTP {status}): {snippet}")
        body = body.strip()
        if body.startswith("{"):
            data = json.loads(body)
            token = data.get("access_token") or data.get("accessToken") or data.get("token")
        else:
            token = body.strip('"')
        if not token:
            raise GarminError("Garmin token response had no token.")
        self._token, self._expires = token, time.time() + TOKEN_TTL_S
        return token

    def _token_now(self) -> str:
        if self._token and time.time() < self._expires:
            return self._token
        return self._fetch_token()

    def get_json(self, path: str, params: dict | None = None):
        query = {k: v for k, v in (params or {}).items() if v is not None}
        url = BASE_URL + path + (("?" + urlencode(query)) if query else "")
        for attempt in (1, 2):
            headers = {"Authorization": f"Bearer {self._token_now()}", "Accept": "application/json"}
            status, body = self._send("GET", url, headers)
            if status == 401 and attempt == 1:
                self._token = None  # token expired early; get a new one and retry once
                continue
            if status >= 400:
                raise GarminError(f"Garmin GET {path} failed (HTTP {status}): {' '.join(body.split())[:150]}")
            return json.loads(body) if body.strip() else None
