"""Amadeus API client: OAuth2 auth and Airport/City Search (name -> IATA)."""
from __future__ import annotations

import time
from typing import Any

import requests

from app.config import (
    AMADEUS_API_KEY,
    AMADEUS_API_SECRET,
    AMADEUS_BASE_URL,
)


class AmadeusClientError(Exception):
    """Amadeus API request or auth error."""
    pass


class AmadeusClient:
    """Amadeus API client with OAuth2 and Airport/City Search."""

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self.api_key = api_key or AMADEUS_API_KEY
        self.api_secret = api_secret or AMADEUS_API_SECRET
        self.base_url = (base_url or AMADEUS_BASE_URL).rstrip("/")
        self._token: str | None = None
        self._token_expires_at: float = 0

    def _ensure_token(self) -> str:
        if self._token and time.time() < self._token_expires_at - 60:
            return self._token
        if not self.api_key or not self.api_secret:
            raise AmadeusClientError(
                "AMADEUS_API_KEY and AMADEUS_API_SECRET must be set (e.g. in .env)"
            )
        resp = requests.post(
            f"{self.base_url}/v1/security/oauth2/token",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": "client_credentials",
                "client_id": self.api_key,
                "client_secret": self.api_secret,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data["access_token"]
        self._token_expires_at = time.time() + int(data.get("expires_in", 1799))
        return self._token

    def _get(self, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        token = self._ensure_token()
        url = f"{self.base_url}{path}"
        resp = requests.get(
            url,
            params=params,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
            timeout=30,
        )
        if resp.status_code == 401:
            self._token = None
            return self._get(path, params)
        resp.raise_for_status()
        return resp.json()

    def _post(self, path: str, json_body: dict[str, Any]) -> dict[str, Any]:
        token = self._ensure_token()
        url = f"{self.base_url}{path}"
        resp = requests.post(
            url,
            json=json_body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/vnd.amadeus+json",
                "Accept": "application/json",
            },
            timeout=30,
        )
        if resp.status_code == 401:
            self._token = None
            return self._post(path, json_body)
        resp.raise_for_status()
        return resp.json()

    def airport_search(self, keyword: str) -> list[dict[str, Any]]:
        """Search airports/cities by keyword; returns list of matches with iataCode."""
        data = self._get(
            "/v1/reference-data/locations",
            params={
                "keyword": keyword,
                "subType": "AIRPORT,CITY",
                "page[limit]": "10",
            },
        )
        return data.get("data", [])

    def airport_name_to_iata(self, airport_name: str) -> str:
        """
        Resolve airport name (or city name) to IATA code.
        Returns the best match's IATA code; prefers AIRPORT over CITY.
        When input is exactly 3 letters (IATA-shaped), use it as-is so e.g. MEL stays MEL.
        Raises AmadeusClientError if no match or no IATA code.
        """
        raw = (airport_name or "").strip()
        if len(raw) == 3 and raw.isalpha():
            return raw.upper()
        matches = self.airport_search(airport_name)
        if not matches:
            raise AmadeusClientError(f"No airport or city found for: {airport_name}")
        # When user input looks like an IATA code (3 letters), prefer exact match
        query = (airport_name or "").strip().upper()
        is_likely_iata = len(query) == 3 and query.isalpha()
        def _get_iata(m: dict) -> str | None:
            iata = m.get("iataCode")
            if not iata and isinstance(m.get("address"), dict):
                iata = m["address"].get("cityCode")
            return iata
        if is_likely_iata:
            for m in matches:
                iata = _get_iata(m)
                if iata and iata.upper() == query:
                    return iata
            # 3-letter input but no exact match in API results: trust user's IATA (e.g. MEL)
            return query
        # Known city/airport names that should map to a specific IATA (API sometimes returns wrong order)
        _prefer_iata = {"melbourne": "MEL", "melbourne airport": "MEL", "melbourne tullamarine": "MEL"}
        if _prefer_iata.get((airport_name or "").strip().lower()):
            want = _prefer_iata[(airport_name or "").strip().lower()]
            for m in matches:
                iata = _get_iata(m)
                if iata and iata.upper() == want:
                    return iata
        # Else: first result with any iataCode (airports have it); fallback to address.cityCode
        for m in matches:
            iata = _get_iata(m)
            if iata:
                return iata
        raise AmadeusClientError(
            f"No IATA code in results for: {airport_name}. Try a more specific name."
        )
