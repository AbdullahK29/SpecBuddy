"""Finds a game by name: offline catalog first, then the SQLite cache, then the live Steam API."""
import logging

from rapidfuzz import fuzz

from services.app_settings import STEAM_LIVE_LOOKUP
from services.game_catalog import normalize

logger = logging.getLogger(__name__)


class GameLookup:
    def __init__(self, catalog, steam_client=None, cache=None, parser=None, live=STEAM_LIVE_LOOKUP):
        self.catalog = catalog
        self.steam = steam_client
        self.cache = cache
        self.parser = parser
        self.live = live and steam_client is not None

    def find(self, query: str) -> dict:
        result = self.catalog.find(query)
        if result["status"] == "match" or not self.live:
            return result
        live = self._from_steam(query)
        if live:
            return {"status": "match", "game": live}
        return result

    def _from_steam(self, query: str) -> dict | None:
        if self.cache:
            hit, game = self.cache.get(query)
            if hit:
                return game
        try:
            items = self.steam.search(query)
            best = None
            for item in items[:5]:
                score = fuzz.WRatio(normalize(query), normalize(item["name"]))
                if score >= 85 and (best is None or score > best[0]):
                    best = (score, item)
            game = None
            if best:
                known = self.catalog.by_appid(best[1]["appid"])
                if known:
                    game = known
                else:
                    details = self.steam.details(best[1]["appid"])
                    if details and details.get("type") in (None, "game"):
                        game = {
                            "appid": details["appid"], "name": details["name"], "release_year": details["release_year"],
                            "genres": details["genres"], "popularity": 0, "known_key": None, "source": "steam_live",
                        }
                        game.update(self.parser.parse(details["pc_requirements"]))
            if self.cache:
                self.cache.put(query, game)
            return game
        except Exception as exc:  # network down, Steam changed, etc.: fall back to the catalog answer
            logger.warning("Steam lookup failed for %r: %s", query, exc)
            return None
