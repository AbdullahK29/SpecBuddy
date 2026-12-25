"""Live Steam lookup for games that are not in the offline catalog.
Both endpoints need no API key. They were tested from Colab on 09/11/2026 (Hogwarts Legacy)."""
import logging

import requests

from services.app_settings import STEAM_DETAILS_URL, STEAM_REQUEST_TIMEOUT_SECONDS, STEAM_SEARCH_URL

logger = logging.getLogger(__name__)


class SteamClient:
    def __init__(self, session: requests.Session | None = None):
        self.http = session or requests.Session()

    def search(self, term: str) -> list[dict]:
        r = self.http.get(STEAM_SEARCH_URL, params={"term": term, "l": "english", "cc": "us"}, timeout=STEAM_REQUEST_TIMEOUT_SECONDS)
        r.raise_for_status()
        return [{"appid": int(i["id"]), "name": i["name"]} for i in r.json().get("items", [])]

    def details(self, appid: int) -> dict | None:
        r = self.http.get(STEAM_DETAILS_URL, params={"appids": appid, "l": "english"}, timeout=STEAM_REQUEST_TIMEOUT_SECONDS)
        r.raise_for_status()
        entry = r.json().get(str(appid), {})
        if not entry.get("success"):
            return None
        data = entry["data"]
        year = None
        date = (data.get("release_date") or {}).get("date", "")
        for token in date.replace(",", " ").split():
            if token.isdigit() and len(token) == 4:
                year = int(token)
        return {
            "appid": int(appid),
            "name": data.get("name"),
            "type": data.get("type"),
            "genres": [g["description"] for g in data.get("genres", [])],
            "pc_requirements": data.get("pc_requirements"),
            "release_year": year,
        }
