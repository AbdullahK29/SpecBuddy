"""Caches live Steam results in SQLite so a game is only fetched once (and the demo works offline after)."""
import json
from datetime import datetime, timedelta, timezone

from services.app_settings import STEAM_CACHE_MAX_AGE_DAYS
from services.database import Database, now_iso
from services.game_catalog import normalize


class SteamCacheRepository:
    def __init__(self, db: Database):
        self.db = db

    def get(self, query: str) -> tuple[bool, dict | None]:
        """Returns (found_in_cache, game). A cached None means 'Steam had nothing for this name'."""
        with self.db.connect() as con:
            row = con.execute("SELECT game_json, fetched_at FROM steam_cache WHERE query = ?", (normalize(query),)).fetchone()
        if not row:
            return False, None
        age = datetime.now(timezone.utc) - datetime.fromisoformat(row[1])
        if age > timedelta(days=STEAM_CACHE_MAX_AGE_DAYS):
            return False, None
        return True, (json.loads(row[0]) if row[0] else None)

    def put(self, query: str, game: dict | None) -> None:
        with self.db.connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO steam_cache (query, appid, game_json, fetched_at) VALUES (?, ?, ?, ?)",
                (normalize(query), game.get("appid") if game else None, json.dumps(game) if game else None, now_iso()),
            )
